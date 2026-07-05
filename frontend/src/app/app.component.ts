import {
  Component, OnInit, OnDestroy, AfterViewInit,
  ElementRef, ViewChild, ChangeDetectionStrategy,
  signal, computed, inject,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule }  from '@angular/forms';
import cytoscape        from 'cytoscape';
// @ts-ignore
import fcose            from 'cytoscape-fcose';

import { GraphService }                          from './services/graph.service';
import { GraphNode, GraphEdge, RecallResponse }  from './models/graph.models';

cytoscape.use(fcose);

// ── Status colour palette ───────────────────────────────────────────────────
const STATUS_COLORS: Record<string, string> = {
  healthy:  '#22d3ee',
  degraded: '#f59e0b',
  critical: '#ef4444',
};

// ── Cytoscape stylesheet ────────────────────────────────────────────────────
const CY_STYLE: any[] = [
  {
    selector: 'node',
    style: {
      'background-color':    '#22d3ee',
      'border-color':        '#0e7490',
      'border-width':        2,
      label:                 'data(label)',
      color:                 '#ffffff',
      'text-outline-color':  '#000000',
      'text-outline-width':  3,
      'text-valign':         'center',
      'text-halign':         'center',
      'font-size':           '11px',
      'font-weight':         'bold',
      width:                 70,
      height:                70,
      'transition-property': 'background-color border-color opacity',
      'transition-duration': '0.3s',
    } as any,
  },
  {
    selector: 'node[status="degraded"]',
    style: { 'background-color': '#f59e0b', 'border-color': '#b45309', 'border-width': 3 },
  },
  {
    selector: 'node[status="critical"]',
    style: { 'background-color': '#ef4444', 'border-color': '#991b1b', 'border-width': 4 },
  },
  {
    selector: 'node.highlighted',
    style: { 'border-color': '#a78bfa', 'border-width': 5, 'background-color': '#7c3aed' },
  },
  {
    selector: 'node.dimmed',
    style: { opacity: 0.15 },
  },
  {
    selector: 'edge',
    style: {
      width:                  2,
      'line-color':           '#475569',
      'target-arrow-color':   '#475569',
      'target-arrow-shape':   'triangle',
      'curve-style':          'bezier',
      'line-style':           'solid',
      'transition-property':  'line-color opacity',
      'transition-duration':  '0.3s',
    } as any,
  },
  {
    selector: 'edge.blast',
    style: { 'line-color': '#ef4444', 'target-arrow-color': '#ef4444', width: 3 },
  },
  {
    selector: 'edge.dimmed',
    style: { opacity: 0.08 },
  },
];

@Component({
  selector:        'app-root',
  standalone:      true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports:         [CommonModule, FormsModule],
  template: `
<div class="shell">
  <!-- ── Sidebar ─────────────────────────────────────── -->
  <aside class="sidebar">
    <div class="brand">
      <span class="brand-icon">⚡</span>
      <span class="brand-name">IncidentGraph</span>
    </div>

    <div class="query-box text-gray-100">
      <label class="label text-white font-bold tracking-widest uppercase">Query</label>
      <textarea class="input" rows="3" [(ngModel)]="searchQuery">
      </textarea>
      <button class="btn-primary" (click)="runRecall()" [disabled]="svc.loading()">
        <span *ngIf="!svc.loading()">Analyse Incident ⚡</span>
        <span *ngIf="svc.loading()" class="spinner-row">
          <span class="spinner"></span> Querying graph…
        </span>
      </button>
    </div>

    <!-- Error Banner -->
    <div class="error-banner" *ngIf="svc.error()">
      <span class="error-icon">⚠️</span>
      <span class="error-msg">{{ svc.error() }}</span>
    </div>

    <!-- Analysis -->
    <div class="analysis-box" *ngIf="analysis()">
      <div class="label">AI Root-Cause Analysis</div>
      <p class="analysis-text">{{ analysis() }}</p>
    </div>

    <!-- Incident List -->
    <div class="incidents text-gray-100" *ngIf="incidents().length">
      <div class="label text-white font-bold tracking-widest uppercase">Active Incidents</div>
      <div
        class="incident-card"
        *ngFor="let inc of incidents()"
        [class.sev-high]="inc.severity === 'high'"
        [class.sev-medium]="inc.severity === 'medium'"
        [class.sev-low]="inc.severity === 'low'"
        (click)="highlightNode(inc.service_id)">
        <span class="sev-dot"></span>
        <div>
          <div class="inc-service">{{ inc.service_id }}</div>
          <div class="inc-sev">{{ inc.severity | uppercase }}</div>
        </div>
      </div>
    </div>

    <!-- Legend -->
    <div class="legend text-gray-100">
      <div class="label text-white font-bold tracking-widest uppercase">Legend</div>
      <div class="legend-row"><span class="dot healthy"></span> Healthy</div>
      <div class="legend-row"><span class="dot degraded"></span> Degraded</div>
      <div class="legend-row"><span class="dot critical"></span> Critical</div>
    </div>

    <div class="sidebar-hint" *ngIf="selectedNode()">
      <strong>Blast radius:</strong> {{ selectedNode() }}<br>
      Click background to reset.
    </div>
  </aside>

  <!-- ── Graph canvas ─────────────────────────────────── -->
  <main class="graph-area">
    <div class="graph-header">
      <span class="graph-title">Microservice Topology — Live Incident View</span>
      <span class="node-count">{{ nodeCount() }} services · {{ edgeCount() }} dependencies</span>
    </div>

    <div class="cy-container" #cyElement (click)="onCanvasClick($event)"></div>

    <!-- Loading overlay -->
    <div class="loading-overlay" *ngIf="svc.loading()">
      <div class="loading-card">
        <div class="ring"></div>
        <p>Traversing knowledge graph…</p>
        <small>Qwen 2.5 is reasoning over the topology</small>
      </div>
    </div>
  </main>
</div>
  `,
  styleUrls: ['./app.component.css'],
})
export class AppComponent implements AfterViewInit, OnDestroy {
  @ViewChild('cyElement', { static: false }) cyRef!: ElementRef<HTMLElement>;

  readonly svc = inject(GraphService);

  searchQuery = 'Why did PaymentAPI return HTTP 504 timeouts? What is the upstream root cause?';

  // ── Signals (immutable updates only) ─────────────────
  private graphData   = signal<RecallResponse | null>(null);
  readonly incidents  = computed(() => this.graphData()?.incidents  ?? []);
  readonly analysis   = computed(() => this.graphData()?.analysis   ?? '');
  readonly nodeCount  = computed(() => this.graphData()?.nodes.length ?? 0);
  readonly edgeCount  = computed(() => this.graphData()?.edges.length ?? 0);
  readonly selectedNode = signal<string | null>(null);

  private cy: cytoscape.Core | null = null;
  private animFrames: number[] = [];

  ngAfterViewInit(): void {
    this.cy = cytoscape({
      container: this.cyRef.nativeElement,
      elements:  [],
      style:     CY_STYLE,
      layout:    { name: 'fcose' } as any,
    });

    // Node click → blast-radius highlight
    this.cy.on('tap', 'node', evt => {
      const id = (evt.target as cytoscape.NodeSingular).id();
      this.selectedNode.set(id);
      this.applyBlastRadius(id);
    });

    // Seed with mock data for immediate visual impact
    this.svc.recall(this.searchQuery).subscribe(data => {
      this.graphData.set({ ...data });   // new reference → OnPush safe
      this.renderGraph(data);
      this.svc.loading.set(false);
    });
  }

  ngOnDestroy(): void {
    this.animFrames.forEach(id => cancelAnimationFrame(id));
    this.cy?.destroy();
    this.cy = null;
  }

  runRecall(): void {
    this.svc.loading.set(true);
    this.selectedNode.set(null);
    this.svc.recall(this.searchQuery).subscribe(data => {
      this.graphData.set({ ...data });
      this.renderGraph(data);
      this.svc.loading.set(false);
    });
  }

  highlightNode(id: string): void {
    this.selectedNode.set(id);
    this.applyBlastRadius(id);
    this.cy?.center(this.cy.$(`#${CSS.escape(id)}`));
  }

  onCanvasClick(evt: MouseEvent): void {
    const target = evt.target as HTMLElement;
    if (target === this.cyRef.nativeElement) {
      this.selectedNode.set(null);
      this.cy?.elements().removeClass('dimmed highlighted blast');
    }
  }

  // ── Private helpers ───────────────────────────────────

  private renderGraph(data: RecallResponse): void {
    if (!this.cy) return;
    this.cy.elements().remove();

    const nodes = data.nodes.map((n: GraphNode) => ({
      data: { id: n.id, label: n.label, status: n.status },
    }));

    const edges = data.edges.map((e: GraphEdge, i: number) => ({
      data: { id: `e${i}`, source: e.source, target: e.target, label: e.type },
    }));

    // Mark incident nodes
    const incidentIds = new Set(data.incidents.map(i => i.service_id));

    this.cy.add([...nodes, ...edges]);

    // Apply status style overrides
    data.nodes.forEach((n: GraphNode) => {
      const node = this.cy!.$(`#${CSS.escape(n.id)}`);
      node.style({
        'background-color': STATUS_COLORS[n.status] ?? STATUS_COLORS['healthy'],
      });
      if (incidentIds.has(n.id)) node.addClass('critical-node');
    });

    this.cy.layout({
      name:             'fcose',
      quality:          'proof',
      randomize:        false,
      animate:          true,
      animationDuration: 800,
      nodeSeparation:   120,
      packComponents:   true,
    } as any).run();

    this.cy.fit(undefined, 40);
    this.startEdgeAnimation();
  }

  /** Blast-radius analysis: dim everything outside the dependency cone */
  private applyBlastRadius(nodeId: string): void {
    if (!this.cy) return;
    const all   = this.cy.elements();
    const focal = this.cy.$(`#${CSS.escape(nodeId)}`);
    const blast = focal.successors().union(focal.predecessors()).union(focal);

    all.addClass('dimmed');
    all.edges().filter(e => blast.has(e.source()) && blast.has(e.target())).addClass('blast');
    blast.removeClass('dimmed');
    blast.edges().removeClass('dimmed');
    focal.addClass('highlighted');
  }

  /** Animated dash-offset traffic flow on edges */
  private startEdgeAnimation(): void {
    if (!this.cy) return;
    this.animFrames.forEach(id => cancelAnimationFrame(id));
    this.animFrames = [];

    let offset = 0;
    const tick = () => {
      offset = (offset + 0.5) % 32;
      this.cy?.edges().style({ 'line-dash-offset': -offset } as any);
      this.animFrames = [requestAnimationFrame(tick)];
    };
    this.cy.edges().style({ 'line-style': 'dashed', 'line-dash-pattern': [8, 4] } as any);
    this.animFrames = [requestAnimationFrame(tick)];
  }
}
