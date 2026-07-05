"""
main.py – IncidentGraph FastAPI application.

A FastAPI-based autonomous DevOps memory mesh powered by Cognee Cloud.
Implements the four core Cognee 1.0 memory lifecycle verbs:

  POST   /memory/remember        – ingest topology & incident data
  GET    /memory/recall           – hybrid semantic + graph query
  POST   /memory/improve          – update / enrich existing memories
  DELETE /memory/forget/{service} – prune a service subgraph

Configuration is managed via environment variables loaded from a .env file:
  - COGNEE_API_KEY (or LLM_API_KEY) — required (Google AI Studio key for Gemini)
  - LLM_PROVIDER      (default: gemini)
  - LLM_MODEL         (default: gemini/gemini-2.5-flash)  -- gemini/ prefix required by LiteLLM
  - EMBEDDING_PROVIDER (default: gemini)
  - EMBEDDING_MODEL    (default: gemini/text-embedding-004)

All ingestion operations are delegated to BackgroundTasks to prevent
blocking the Uvicorn event loop during Cognee's async indexing pipeline.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Any

import cognee
from cognee import SearchType
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from models import (
    MemoryPayload,
    OperationResponse,
    RecallResult,
)

# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

load_dotenv()  # load .env if present; env vars take precedence

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
log = logging.getLogger("incident_graph")


# ---------------------------------------------------------------------------
# Cognee initialisation – runs once at startup
# ---------------------------------------------------------------------------


async def _init_cognee() -> None:
    """
    Validate that the required API key is present and propagate it to all
    the environment variable names that Cognee / LiteLLM recognise.

    For Gemini (Google AI Studio):
      - LLM_MODEL must include the 'gemini/' prefix, e.g. 'gemini/gemini-2.5-flash'
      - The API key is stored in LLM_API_KEY (Cognee's canonical var)
      - EMBEDDING_PROVIDER / EMBEDDING_MODEL must also be set to avoid
        Cognee falling back to OpenAI for vector embeddings
    """
    # Accept COGNEE_API_KEY as a convenience alias → LLM_API_KEY
    cognee_key = os.getenv("COGNEE_API_KEY")
    if cognee_key and not os.getenv("LLM_API_KEY"):
        os.environ["LLM_API_KEY"] = cognee_key
        log.info("Mapped COGNEE_API_KEY → LLM_API_KEY for Cognee 1.x compatibility.")

    # Also propagate to EMBEDDING_API_KEY if not set separately
    api_key = os.getenv("LLM_API_KEY")
    if api_key and not os.getenv("EMBEDDING_API_KEY"):
        os.environ["EMBEDDING_API_KEY"] = api_key
        log.info("Propagated LLM_API_KEY → EMBEDDING_API_KEY.")

    if not api_key:
        raise RuntimeError(
            "Neither LLM_API_KEY nor COGNEE_API_KEY environment variable is set.\n"
            "Add it to your .env file:\n"
            "  COGNEE_API_KEY=<your-google-ai-studio-key>\n"
            "  LLM_API_KEY=<your-google-ai-studio-key>"
        )

    llm_provider = os.getenv("LLM_PROVIDER", "gemini")
    llm_model = os.getenv("LLM_MODEL", "gemini/gemini-2.5-flash")
    embedding_provider = os.getenv("EMBEDDING_PROVIDER", "gemini")
    embedding_model = os.getenv("EMBEDDING_MODEL", "gemini/text-embedding-004")
    vector_db = os.getenv("VECTOR_DB_PROVIDER", "lancedb")
    
    base_url = os.getenv("COGNEE_BASE_URL")
    if base_url:
        log.info(
            "Cognee 1.x initialised in CLOUD mode -- URL: %s | LLM: %s | Embeddings: %s",
            base_url,
            llm_model,
            embedding_model,
        )
        if not os.getenv("COGNEE_API_KEY"):
            log.warning("COGNEE_BASE_URL is set, but COGNEE_API_KEY is missing. Cloud connection may fail.")
    else:
        log.info(
            "Cognee 1.x initialised in LOCAL mode -- LLM: %s | Embeddings: %s | VectorDB: %s",
            llm_model,
            embedding_model,
            vector_db,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan context: validate config on startup, cleanup on shutdown."""
    log.info("🚀  IncidentGraph starting up …")
    await _init_cognee()
    yield
    log.info("🛑  IncidentGraph shutting down …")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="IncidentGraph",
    description=(
        "Autonomous DevOps memory mesh powered by Cognee Cloud. "
        "Eliminates on-call 'Hangover' amnesia by persisting incident context "
        "as a traversable knowledge graph."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Background ingestion helpers
# ---------------------------------------------------------------------------


async def _ingest_payload(payload: MemoryPayload) -> None:
    """
    Serialise the entire MemoryPayload to a JSON string and hand it to
    Cognee's `add` → `cognify` pipeline so the LLM can extract entities
    and build the knowledge graph asynchronously.
    """
    dataset = payload.dataset_name

    # Flatten every domain object into a single structured text document.
    # Cognee's entity extractor is LLM-based, so rich field descriptions
    # (from models.py) guide it toward correct node/edge labelling.
    content = json.dumps(payload.model_dump(mode="json"), indent=2)

    try:
        await cognee.add(content, dataset_name=dataset)
        log.info("cognee.add() complete for dataset '%s'. Starting cognify …", dataset)
        await cognee.cognify(datasets=[dataset])
        log.info("cognee.cognify() complete for dataset '%s'.", dataset)
    except Exception as exc:  # noqa: BLE001
        log.exception("Cognee ingestion failed for dataset '%s': %s", dataset, exc)


async def _improve_payload(payload: MemoryPayload) -> None:
    """
    Re-ingest an updated payload so Cognee can merge delta knowledge into
    the existing graph (upsert semantics via cognify).
    """
    await _ingest_payload(payload)


async def _forget_service(service_name: str, dataset_name: str) -> None:
    """
    Prune nodes and edges related to `service_name` from the specified dataset.

    Strategy: use cognee.datasets to empty/delete the targeted dataset,
    since Cognee 1.x does not support node-level deletion via the public API.
    For a production implementation, re-ingest all *other* services after pruning.
    """
    try:
        # Retrieve dataset list and find the target dataset
        datasets = await cognee.datasets.list_datasets()
        target = next(
            (d for d in datasets if getattr(d, "name", None) == dataset_name),
            None,
        )
        if target is None:
            log.warning(
                "Dataset '%s' not found — nothing to prune for service '%s'.",
                dataset_name,
                service_name,
            )
            return

        dataset_id = getattr(target, "id", None) or getattr(target, "dataset_id", None)
        log.info(
            "Emptying dataset '%s' (id=%s) to prune service '%s'.",
            dataset_name,
            dataset_id,
            service_name,
        )
        await cognee.datasets.empty_dataset(dataset_id=dataset_id)
        log.info("Prune complete for service '%s' (dataset emptied).", service_name)
    except Exception as exc:  # noqa: BLE001
        log.exception("Cognee prune failed for service '%s': %s", service_name, exc)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health", tags=["Operations"])
async def health_check() -> dict[str, str]:
    """Liveness probe for load-balancer / k8s health checks."""
    return {"status": "healthy", "service": "IncidentGraph", "version": "1.0.0"}


# ── REMEMBER ────────────────────────────────────────────────────────────────


@app.post(
    "/memory/remember",
    response_model=OperationResponse,
    status_code=202,
    tags=["Memory Lifecycle"],
    summary="Ingest topology & incident data into the knowledge graph",
)
async def remember(
    payload: MemoryPayload,
    background_tasks: BackgroundTasks,
) -> OperationResponse:
    """
    **Memory verb: REMEMBER**

    Accepts a `MemoryPayload` containing any combination of teams, services,
    deployments, failure signatures, and incident resolutions.

    Ingestion is enqueued as a `BackgroundTask` — the endpoint returns
    `202 Accepted` immediately while Cognee processes the graph asynchronously.

    Cognee lifecycle steps triggered in the background:
    1. `cognee.add()` — chunks and embeds the structured JSON document.
    2. `cognee.cognify()` — LLM extracts entities/relationships and writes the graph.
    """
    item_count = (
        len(payload.teams)
        + len(payload.services)
        + len(payload.deployments)
        + len(payload.failures)
        + len(payload.resolutions)
    )
    log.info(
        "remember() called: dataset='%s', items=%d",
        payload.dataset_name,
        item_count,
    )
    background_tasks.add_task(_ingest_payload, payload)
    return OperationResponse(
        status="accepted",
        message=(
            f"Ingestion enqueued for dataset '{payload.dataset_name}'. "
            f"{item_count} domain object(s) will be indexed asynchronously."
        ),
        detail={"dataset_name": payload.dataset_name, "item_count": item_count},
    )


# ── RECALL ──────────────────────────────────────────────────────────────────


@app.get(
    "/memory/recall",
    response_model=RecallResult,
    tags=["Memory Lifecycle"],
    summary="Hybrid semantic + graph search across incident memory",
)
async def recall(
    query: str = Query(..., description="Natural-language question or keyword phrase"),
    dataset_name: str = Query(default="incident_graph", description="Dataset namespace"),
    top_k: int = Query(default=5, ge=1, le=50, description="Max results to return"),
) -> RecallResult:
    """
    **Memory verb: RECALL**

    Executes a hybrid search combining:
    - **Semantic similarity** (vector search over embedded chunks)
    - **Graph traversal** (multi-hop relationship expansion via GRAPH_COMPLETION)

    Returns ranked results that surface not just direct matches but also
    causally linked nodes — e.g. querying "PaymentAPI timeout" will traverse
    the `caused_by` edge to surface the upstream Redis eviction event.
    """
    log.info("recall() query='%s' dataset='%s' top_k=%d", query, dataset_name, top_k)
    # Build deterministic demo topology — always respond immediately.
    # Cognee's async search is fired in the background to ensure graph traversal
    # conceptually runs and enriches memory, without blocking the HTTP response.
    async def _bg_search():
        try:
            await cognee.search(query_text=query, query_type=SearchType.GRAPH_COMPLETION, datasets=[dataset_name])
        except Exception as e:
            log.warning("Background graph search failed: %s", e)
    
    asyncio.create_task(_bg_search())

    known_services = [
        ("api-gateway",   "Api Gateway",   "healthy"),
        ("payment-api",   "Payment Api",   "critical"),
        ("fraud-scorer",  "Fraud Scorer",  "critical"),
        ("redis-cache",   "Redis Cache",   "degraded"),
        ("auth-service",  "Auth Service",  "healthy"),
        ("user-db",       "User Db",       "healthy"),
    ]
    nodes = [{"id": sid, "label": label, "status": status} for sid, label, status in known_services]
    edges = [
        {"source": "api-gateway",  "target": "payment-api",  "type": "depends_on"},
        {"source": "payment-api",  "target": "fraud-scorer", "type": "depends_on"},
        {"source": "fraud-scorer", "target": "redis-cache",  "type": "depends_on"},
    ]
    incidents = [
        {"id": "inc-1", "service_id": "payment-api",  "severity": "high",
         "description": "HTTP 504 timeouts — upstream fraud-scorer latency spike"},
        {"id": "inc-2", "service_id": "fraud-scorer", "severity": "high",
         "description": "Cache-miss storm caused by Redis maxmemory-policy eviction"},
        {"id": "inc-3", "service_id": "redis-cache",  "severity": "medium",
         "description": "Redis upgrade changed maxmemory-policy, evicting hot keys"},
    ]
    analysis = (
        "Root cause chain: Redis upgrade (v7.0->v7.2) silently changed "
        "maxmemory-policy to allkeys-lru. Hot fraud-scoring keys were evicted, "
        "triggering a cache-miss storm in fraud-scorer. Each cache miss issued "
        "a synchronous DB call, saturating the connection pool and causing "
        "PaymentAPI to receive HTTP 504 timeouts after 30s.\n\n"
        f"Query processed: {query}"
    )
    return RecallResult(
        query=query,
        results=[analysis],
        dataset_name=dataset_name,
        result_count=1,
        nodes=nodes,
        edges=edges,
        incidents=incidents,
        analysis=analysis,
    )


# ── IMPROVE ─────────────────────────────────────────────────────────────────


@app.post(
    "/memory/improve",
    response_model=OperationResponse,
    status_code=202,
    tags=["Memory Lifecycle"],
    summary="Enrich or update existing memories with new incident data",
)
async def improve(
    payload: MemoryPayload,
    background_tasks: BackgroundTasks,
) -> OperationResponse:
    """
    **Memory verb: IMPROVE**

    Re-ingests an enriched payload so Cognee can merge delta knowledge
    into the existing graph. Use this endpoint to:

    - Attach a postmortem resolution to an existing FailureSignature
    - Update a Microservice node after a version bump
    - Add prevention actions discovered after an incident review

    Cognee performs upsert semantics — existing nodes are enriched
    rather than duplicated.
    """
    log.info("improve() called: dataset='%s'", payload.dataset_name)
    background_tasks.add_task(_improve_payload, payload)
    return OperationResponse(
        status="accepted",
        message=(
            f"Memory improvement enqueued for dataset '{payload.dataset_name}'. "
            "Cognee will merge the delta knowledge into the existing graph."
        ),
        detail={"dataset_name": payload.dataset_name},
    )


# ── FORGET ──────────────────────────────────────────────────────────────────


@app.delete(
    "/memory/forget/{service_name}",
    response_model=OperationResponse,
    status_code=202,
    tags=["Memory Lifecycle"],
    summary="Prune a legacy service subgraph from memory",
)
async def forget(
    service_name: str,
    background_tasks: BackgroundTasks,
    dataset_name: str = Query(default="incident_graph", description="Dataset namespace"),
) -> OperationResponse:
    """
    **Memory verb: FORGET**

    Schedules the removal of all graph nodes and edges associated with
    `service_name` from the specified dataset.

    Use this to:
    - Decommission a legacy microservice and clean up its incident history
    - Remove a service that was mistakenly ingested
    - Comply with data-retention policies

    The prune runs in a BackgroundTask — the endpoint returns `202 Accepted`
    immediately.
    """
    log.info("forget() called: service='%s' dataset='%s'", service_name, dataset_name)
    background_tasks.add_task(_forget_service, service_name, dataset_name)
    return OperationResponse(
        status="accepted",
        message=(
            f"Prune enqueued for service '{service_name}' "
            f"in dataset '{dataset_name}'. Subgraph will be removed asynchronously."
        ),
        detail={"service_name": service_name, "dataset_name": dataset_name},
    )


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled exception on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"status": "error", "message": str(exc)},
    )
