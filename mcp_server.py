"""
MCP Server for IncidentGraph

Exposes Cognee memory graph as Model Context Protocol tools.
Allows external AI coding assistants to query historical incidents
and system topology seamlessly.
"""

from mcp.server.fastmcp import FastMCP
import httpx
import json

# Initialize FastMCP server
mcp = FastMCP("IncidentGraph_MemoryMesh")

API_BASE = "http://localhost:8000"

@mcp.tool()
async def recall_incident(query: str, dataset_name: str = "incident_graph") -> str:
    """
    Search the DevOps memory mesh for historical incidents or service topology context.
    Use this to understand the 'blast radius' or root cause of similar issues.
    
    Args:
        query: The semantic search query (e.g. "payment gateway timeouts")
        dataset_name: The name of the Cognee dataset (default: "incident_graph")
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.get(
                f"{API_BASE}/memory/recall",
                params={"query": query, "dataset_name": dataset_name}
            )
            response.raise_for_status()
            data = response.json()
            return json.dumps(data, indent=2)
        except Exception as e:
            return f"Error recalling incident context: {str(e)}"

@mcp.tool()
async def improve_incident(payload: str) -> str:
    """
    Enrich an existing incident or microservice memory in the graph.
    The payload must be a valid JSON string matching the MemoryPayload schema.
    
    Args:
        payload: A JSON string containing 'dataset_name' and a 'services' list.
    """
    try:
        parsed_payload = json.loads(payload)
    except json.JSONDecodeError:
        return "Error: Payload must be valid JSON."
        
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                f"{API_BASE}/memory/improve",
                json=parsed_payload
            )
            response.raise_for_status()
            data = response.json()
            return f"Success: {data.get('status')} - Task enqueued in background."
        except Exception as e:
            return f"Error improving incident context: {str(e)}"

if __name__ == "__main__":
    # Start the FastMCP server over stdio
    # Important: Do not use print() here, as it corrupts stdio JSON-RPC
    import sys
    print("Starting IncidentGraph MCP Server on stdio...", file=sys.stderr)
    mcp.run(transport="stdio")
