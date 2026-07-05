/** Strict API contract between FastAPI backend and Angular frontend. */

export type NodeStatus = 'healthy' | 'degraded' | 'critical';
export type Severity   = 'low' | 'medium' | 'high';
export type EdgeType   = string;

export interface GraphNode {
  id:     string;
  label:  string;
  status: NodeStatus;
}

export interface GraphEdge {
  source: string;
  target: string;
  type:   EdgeType;
}

export interface Incident {
  id:         string;
  service_id: string;
  severity:   Severity;
}

/** Shape returned by GET /api/memory/recall */
export interface RecallResponse {
  nodes:     GraphNode[];
  edges:     GraphEdge[];
  incidents: Incident[];
  /** Raw text analysis from the LLM */
  analysis?: string;
}
