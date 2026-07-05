import { Injectable, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, catchError, map, of } from 'rxjs';
import { RecallResponse, GraphNode, GraphEdge, Incident, NodeStatus } from '../models/graph.models';

/** Topology mock used for offline / cold-start graceful fallback */
const MOCK_RESPONSE: RecallResponse = {
  nodes: [
    { id: 'api-gateway',   label: 'API Gateway',   status: 'healthy'  },
    { id: 'payment-api',   label: 'Payment API',   status: 'critical' },
    { id: 'fraud-scorer',  label: 'Fraud Scorer',  status: 'critical' },
    { id: 'redis-cache',   label: 'Redis Cache',   status: 'degraded' },
    { id: 'ml-inference',  label: 'ML Inference',  status: 'healthy'  },
    { id: 'gpu-cluster',   label: 'GPU Cluster',   status: 'healthy'  },
    { id: 'auth-service',  label: 'Auth Service',  status: 'healthy'  },
    { id: 'user-db',       label: 'User DB',       status: 'healthy'  },
    { id: 'payment-db',    label: 'Payment DB',    status: 'healthy'  },
  ],
  edges: [
    { source: 'api-gateway',  target: 'payment-api',  type: 'depends_on' },
    { source: 'api-gateway',  target: 'auth-service', type: 'depends_on' },
    { source: 'payment-api',  target: 'fraud-scorer', type: 'depends_on' },
    { source: 'payment-api',  target: 'payment-db',   type: 'depends_on' },
    { source: 'fraud-scorer', target: 'redis-cache',  type: 'depends_on' },
    { source: 'fraud-scorer', target: 'ml-inference', type: 'depends_on' },
    { source: 'ml-inference', target: 'gpu-cluster',  type: 'depends_on' },
    { source: 'auth-service', target: 'user-db',      type: 'depends_on' },
  ],
  incidents: [
    { id: 'sig-1', service_id: 'redis-cache',  severity: 'high' },
    { id: 'sig-2', service_id: 'fraud-scorer', severity: 'high' },
    { id: 'sig-3', service_id: 'payment-api',  severity: 'high' },
  ],
  analysis: '⚠️ [Demo Mode] Redis cache eviction (deploy-redis-bad @ 08:00Z) caused a cache-miss storm in Fraud Scorer, which propagated as HTTP 504 timeouts to Payment API. Root cause: allkeys-lru policy change.',
};

/** Translate raw Cognee recall results into the strict frontend contract */
function translateRawResults(raw: any): RecallResponse {
  // If backend already returns our contract shape, pass through
  if (Array.isArray(raw?.nodes) && Array.isArray(raw?.edges)) {
    return raw as RecallResponse;
  }

  // Extract from Cognee's GRAPH_COMPLETION results list
  const results: any[] = Array.isArray(raw?.results) ? raw.results : [];
  const nodeMap   = new Map<string, GraphNode>();
  const edges:    GraphEdge[]  = [];
  const incidents: Incident[]  = [];

  for (const item of results) {
    // Each result may be a string summary or a structured object
    const text = typeof item === 'string' ? item : JSON.stringify(item);
    // Simple entity heuristic: look for known service names in the text
    for (const svc of Object.keys(SERVICE_STATUS_MAP)) {
      if (text.toLowerCase().includes(svc.replace(/-/g, ' '))) {
        if (!nodeMap.has(svc)) {
          nodeMap.set(svc, {
            id:     svc,
            label:  svc.split('-').map(w => w[0].toUpperCase() + w.slice(1)).join(' '),
            status: SERVICE_STATUS_MAP[svc] ?? 'healthy',
          });
        }
      }
    }
  }

  // Fallback to mock if we couldn't parse anything useful
  if (nodeMap.size === 0) return MOCK_RESPONSE;

  return {
    nodes:     Array.from(nodeMap.values()),
    edges,
    incidents,
    analysis:  results.map(r => (typeof r === 'string' ? r : JSON.stringify(r))).join('\n\n'),
  };
}

const SERVICE_STATUS_MAP: Record<string, NodeStatus> = {
  'api-gateway':  'healthy',
  'payment-api':  'critical',
  'fraud-scorer': 'critical',
  'redis-cache':  'degraded',
  'ml-inference': 'healthy',
  'gpu-cluster':  'healthy',
  'auth-service': 'healthy',
  'user-db':      'healthy',
  'payment-db':   'healthy',
};

@Injectable({ providedIn: 'root' })
export class GraphService {
  /** Reactive loading state */
  readonly loading = signal(false);
  /** Reactive error state */
  readonly error   = signal<string | null>(null);

  constructor(private http: HttpClient) {}

  recall(query: string, dataset = 'hackathon_demo'): Observable<RecallResponse> {
    this.loading.set(true);
    this.error.set(null);

    const params = new HttpParams()
      .set('query',        query)
      .set('dataset_name', dataset)
      .set('top_k',        '10');

    return this.http.get<any>('/api/memory/recall', { params }).pipe(
      map(raw => translateRawResults(raw)),
      catchError(err => {
        const msg = err?.error?.detail ?? err?.message ?? 'Backend unreachable — showing demo data.';
        this.error.set(msg);
        return of(MOCK_RESPONSE);
      }),
    );
  }
}
