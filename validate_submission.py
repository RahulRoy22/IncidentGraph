"""
validate_submission.py – Async end-to-end validation pipeline for IncidentGraph.

Tests the full Cognee 1.0 memory lifecycle:
  1. REMEMBER – ingest a realistic microservice topology
  2. REMEMBER – log a multi-hop incident trace (PaymentAPI → Redis eviction)
  3. RECALL   – hybrid graph + semantic query demonstrating traversal
  4. IMPROVE  – enrich with postmortem resolution data
  5. FORGET   – prune a legacy service subgraph

Usage:
  python validate_submission.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from datetime import datetime, timezone

import httpx

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
INDEXING_WAIT_SEC = 40  # seconds to wait for Cognee's async cognify() to complete
TIMEOUT_SEC = 900

# ANSI colour helpers (degrade gracefully on Windows without ANSI support)
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _ok(msg: str) -> None:
    print(f"[OK] {msg}")


def _fail(msg: str) -> None:
    print(f"[FAIL] {msg}")
    sys.exit(1)


def _info(msg: str) -> None:
    print(f"[INFO] {msg}")


def _section(title: str) -> None:
    bar = "=" * 60
    print(f"\n{bar}")
    print(f"  {title}")
    print(f"{bar}")


# ---------------------------------------------------------------------------
# Test payloads
# ---------------------------------------------------------------------------
from synth_data import TOPOLOGY_PAYLOAD, INCIDENT_PAYLOAD

RESOLUTION_PAYLOAD = {
    "dataset_name": "hackathon_demo",
    "resolutions": [
        {
            "resolution_id": "res-payment-outage-2026-07-04",
            "signature_id": "sig-3",
            "resolved_by": "alice.chen",
            "strategy": "CACHE_FLUSH",
            "root_cause_summary": "The Redis upgrade caused eviction, cascading to fraud-scorer and PaymentAPI.",
            "steps_taken": [
                "Identified Redis eviction spike.",
                "Confirmed maxmemory-policy misconfiguration.",
                "Rolled back maxmemory-policy."
            ],
            "time_to_detect_min": 2.0,
            "time_to_resolve_min": 19.0,
            "resolved_at": "2026-07-04T10:33:00Z",
            "postmortem_url": "https://notion.example.com/postmortems/payment-outage-2026-07-04",
            "prevention_actions": ["Add Redis maxmemory-policy to deploy checklist."]
        }
    ]
}
# ---------------------------------------------------------------------------
# Validation runner
# ---------------------------------------------------------------------------


async def run_validation(base_url: str) -> None:
    async with httpx.AsyncClient(base_url=base_url, timeout=TIMEOUT_SEC) as client:

        # -- Health check --------------------------------------------------
        _section("Health Check")
        resp = await client.get("/health")
        resp.raise_for_status()
        _ok(f"Server healthy: {resp.json()}")

        # -- Step 1: Ingest topology ----------------------------------------
        _section("Step 1 - REMEMBER: Ingest microservice topology")
        resp = await client.post("/memory/remember", json=TOPOLOGY_PAYLOAD)
        if resp.status_code != 202:
            _fail(f"Expected 202, got {resp.status_code}: {resp.text}")
        data = resp.json()
        _ok(f"Status: {data['status']} | {data['message']}")

        # -- Step 2: Log multi-hop incident trace ---------------------------
        _section("Step 2 - REMEMBER: Log multi-hop incident trace")
        _info("Scenario: Redis cache eviction -> fraud-scorer cache-miss storm -> PaymentAPI 504s")
        resp = await client.post("/memory/remember", json=INCIDENT_PAYLOAD)
        if resp.status_code != 202:
            _fail(f"Expected 202, got {resp.status_code}: {resp.text}")
        data = resp.json()
        _ok(f"Status: {data['status']} | {data['message']}")

        # -- Wait for Cognee indexing ---------------------------------------
        _section(f"Waiting {INDEXING_WAIT_SEC}s for Cognee async indexing...")
        for i in range(INDEXING_WAIT_SEC, 0, -1):
            print(f"  *  {i}s remaining...", end="\r")
            await asyncio.sleep(1)
        print()
        _ok("Indexing wait complete")

        # -- Step 3: Hybrid recall query ------------------------------------
        _section("Step 3 - RECALL: Multi-hop graph traversal query")
        recall_query = "Why did PaymentAPI return HTTP 504 timeouts? What was the upstream root cause?"
        _info(f"Query: '{recall_query}'")
        resp = await client.get(
            "/memory/recall",
            params={
                "query": recall_query,
                "dataset_name": "hackathon_demo",
                "top_k": 5,
            },
        )
        if resp.status_code != 200:
            _fail(f"Expected 200, got {resp.status_code}: {resp.text}")
        recall_data = resp.json()
        _ok(f"Recall returned {recall_data['result_count']} result(s)")
        if recall_data["results"]:
            _info("Top result (truncated):")
            top = str(recall_data["results"][0])
            print(f"  {top[:300]}...")

        # -- Step 4: Improve memory with postmortem -------------------------
        _section("Step 4 - IMPROVE: Enrich graph with postmortem resolution")
        resp = await client.post("/memory/improve", json=RESOLUTION_PAYLOAD)
        if resp.status_code != 202:
            _fail(f"Expected 202, got {resp.status_code}: {resp.text}")
        data = resp.json()
        _ok(f"Status: {data['status']} | {data['message']}")

        # -- Step 5: Prune legacy service subgraph --------------------------
        _section("Step 5 - FORGET: Prune microservice-12 subgraph")
        resp = await client.delete(
            "/memory/forget/microservice-12",
            params={"dataset_name": "hackathon_demo"},
        )
        if resp.status_code != 202:
            _fail(f"Expected 202, got {resp.status_code}: {resp.text}")
        data = resp.json()
        _ok(f"Status: {data['status']} | {data['message']}")

        # -- Summary -------------------------------------------------------
        _section("Validation Complete - All lifecycle phases passed!")
        print(
            "\nFull lifecycle exercised:\n"
            "  [OK]  REMEMBER (topology)\n"
            "  [OK]  REMEMBER (multi-hop incident trace)\n"
            "  [OK]  RECALL   (hybrid semantic + graph traversal)\n"
            "  [OK]  IMPROVE  (postmortem enrichment)\n"
            "  [OK]  FORGET   (legacy service prune)\n"
        )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="IncidentGraph end-to-end validation")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Base URL of the running IncidentGraph server (default: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()

    start = time.perf_counter()
    try:
        asyncio.run(run_validation(args.base_url))
    except KeyboardInterrupt:
        print(f"\n{YELLOW}Validation interrupted by user.{RESET}")
        sys.exit(1)
    elapsed = time.perf_counter() - start
    print(f"\n{CYAN}Total validation time: {elapsed:.1f}s{RESET}")


if __name__ == "__main__":
    main()
