<div align="center">

# IncidentGraph: Curing DevOps 'Hangover Amnesia' with a Persistent Memory Mesh

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Angular](https://img.shields.io/badge/Angular-DD0031?style=for-the-badge&logo=angular&logoColor=white)](https://angular.io/)
[![Cognee Cloud](https://img.shields.io/badge/Cognee_Cloud-6366F1?style=for-the-badge&logo=brain&logoColor=white)](https://cognee.ai/)

</div>

---

## The Problem: Flat-RAG vs. Graph-RAG

In modern distributed systems, resolving an incident is rarely as simple as reading a single log file. Traditional vector databases and "Flat-RAG" systems treat historical incident data as isolated, semantic islands. If you ask a standard RAG system why `PaymentAPI` is returning HTTP 504 timeouts, it will likely just pull up generic network troubleshooting docs because it lacks structural context.

**DevOps teams suffer from "Hangover Amnesia"** — the inability to remember the cascading architectural dependencies from past outages once the immediate fire is put out. To effectively perform cascading root-cause analysis, you need **structural memory**. You need to know that `PaymentAPI` calls `FraudScorer`, which relies on `RedisCache`, which recently had its eviction policy changed.

## The Solution

**IncidentGraph** solves DevOps amnesia by transforming static incident reports and microservice topologies into a living, queryable Knowledge Graph.

We map a complex microservice topology and trace multi-hop blast radiuses instantly. By leveraging a structural memory mesh, IncidentGraph visually demonstrates how a seemingly isolated change (like a Redis config update) ripples through the dependency chain, causing a cache-miss storm in a downstream service, and ultimately resulting in gateway timeouts. 

Instead of searching for keywords, you traverse causality.

---

## Deep Cognee Integration

IncidentGraph is built on the **Cognee 1.0 Memory Lifecycle**, fully utilizing its native graph-vector hybrid architecture through 4 core verbs:

1. **`remember()`**: Asynchronous ingestion of topological dependencies. We feed static system architectures into Cognee to automatically generate nodes (services) and edges (dependencies).
2. **`improve()`**: Background vector graphification and node alignment. As new incident postmortems arrive, Cognee enriches the existing graph, merging delta knowledge and linking historical resolutions to specific structural nodes.
3. **`recall()`**: Hybrid graph-vector multi-hop incident tracing. We use Cognee's `GRAPH_COMPLETION` search to traverse causal links, instantly surfacing the true upstream root cause of an outage rather than just semantically similar text.
4. **`forget()`**: Surgical pruning of decommissioned service subgraphs. When a legacy microservice is deprecated, we prune its specific subgraph to keep the memory mesh clean and hallucination-free.

---

## Setup & Demo Instructions

Follow these exact steps to spin up the entire IncidentGraph ecosystem.

### 1. Start the FastAPI Backend (Cognee Engine)
Open a terminal, activate your virtual environment, and launch the backend:
```bash
# Navigate to project root
cd c:\Work\cognee-hackathon\cognee-project

# Activate environment and start server
.\.venv\Scripts\activate
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 2. Start the Angular Cytoscape Dashboard (Frontend)
Open a second terminal to serve the interactive visual graph:
```bash
# Navigate to the frontend directory
cd c:\Work\cognee-hackathon\cognee-project\frontend

# Start the Angular dev server
npx ng serve --host 127.0.0.1 --port 4200
```
Navigate to `http://127.0.0.1:4200` to view the Live Incident View.

### 3. Start the FastMCP Server (Optional IDE Integration)
Open a third terminal to expose the memory mesh to your AI agents:
```bash
# Navigate to project root
cd c:\Work\cognee-hackathon\cognee-project

# Activate environment and start MCP server
.\.venv\Scripts\activate
python mcp_server.py
```

### 4. Run the End-to-End Validation Pipeline
To programmatically test the full Cognee memory lifecycle (Remember, Recall, Improve, Forget):
```bash
python validate_submission.py --base-url http://127.0.0.1:8000
```

---

## AI Disclosure

Autonomous architecture design, UI scaffolding, and API generation were accelerated using AI assistants (Gemini 2.5 Flash / Claude Code) per hackathon guidelines.
