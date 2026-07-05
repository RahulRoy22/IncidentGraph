"""
models.py – Strict Pydantic v2 schemas for the IncidentGraph topology.

Every field carries a rich `description` so that Cognee's entity-extraction
pipeline can automatically infer node types, edge labels, and relationship
weights when the payload is ingested into the knowledge graph.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional, Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class SeverityLevel(str, Enum):
    """Standardised severity labels aligned with PagerDuty / OpsGenie tiers."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class DeploymentStatus(str, Enum):
    """Deployment lifecycle states tracked in the memory graph."""

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    ROLLING_BACK = "ROLLING_BACK"
    CANARY = "CANARY"
    IN_PROGRESS = "IN_PROGRESS"


class ResolutionStrategy(str, Enum):
    """High-level remediation category stored as an edge attribute."""

    ROLLBACK = "ROLLBACK"
    HOTFIX = "HOTFIX"
    SCALE_OUT = "SCALE_OUT"
    CACHE_FLUSH = "CACHE_FLUSH"
    CONFIG_CHANGE = "CONFIG_CHANGE"
    MANUAL = "MANUAL"


# ---------------------------------------------------------------------------
# Core graph-node schemas
# ---------------------------------------------------------------------------


class EngineeringTeam(BaseModel):
    """
    Represents an engineering squad that owns one or more microservices.
    Cognee uses this node to establish 'owned_by' edges between services
    and their responsible team, enabling blast-radius analysis during incidents.
    """

    team_id: str = Field(
        ...,
        description=(
            "Globally unique identifier for the team, e.g. 'team-platform-infra'. "
            "Used as the primary node key in the knowledge graph."
        ),
    )
    name: str = Field(
        ...,
        description="Human-readable team name, e.g. 'Platform Infrastructure'.",
    )
    slack_channel: str = Field(
        ...,
        description=(
            "Primary Slack channel for incident escalation, e.g. '#infra-alerts'. "
            "Cognee surfaces this during recall queries so on-call engineers have "
            "immediate contact information."
        ),
    )
    on_call_engineer: str = Field(
        ...,
        description="Full name of the current on-call engineer for PagerDuty routing.",
    )
    services_owned: List[str] = Field(
        default_factory=list,
        description=(
            "List of service_id values owned by this team. "
            "Cognee materialises these as 'owns' directed edges in the graph."
        ),
    )


class Microservice(BaseModel):
    """
    Represents a single deployable unit in the distributed system.
    Cognee extracts upstream/downstream dependency edges automatically from
    the `depends_on` list, enabling multi-hop graph traversal during recall.
    """

    service_id: str = Field(
        ...,
        description=(
            "Unique service identifier, e.g. 'payment-api'. "
            "Acts as the primary node key in the topology graph."
        ),
    )
    name: str = Field(
        ...,
        description="Display name, e.g. 'Payment API Gateway'.",
    )
    version: str = Field(
        ...,
        description="Semantic version currently deployed in production, e.g. '2.4.1'.",
    )
    language: str = Field(
        ...,
        description="Primary runtime language, e.g. 'Python', 'Go', 'Rust'.",
    )
    team_id: str = Field(
        ...,
        description="Foreign key to the owning EngineeringTeam node.",
    )
    depends_on: List[str] = Field(
        default_factory=list,
        description=(
            "List of service_ids this service calls at runtime. "
            "Cognee models these as weighted 'calls' edges for dependency analysis."
        ),
    )
    slo_uptime_pct: float = Field(
        default=99.9,
        ge=0.0,
        le=100.0,
        description="Target SLO uptime percentage, e.g. 99.9 for three-nines.",
    )
    p99_latency_ms: float = Field(
        default=200.0,
        gt=0.0,
        description="P99 latency SLO in milliseconds. Alerts trigger above this threshold.",
    )
    tags: List[str] = Field(
        default_factory=list,
        description="Free-form tags for filtering, e.g. ['payment', 'pci-scope', 'critical-path'].",
    )


class DeploymentEvent(BaseModel):
    """
    Immutable audit record of a production deployment.
    Cognee attaches these as time-stamped 'deployed_in' edges on the service
    node, letting the graph answer questions like 'what changed before this
    incident?' without re-querying CI/CD systems.
    """

    event_id: str = Field(
        ...,
        description="UUID of this deployment event for idempotent ingestion.",
    )
    service_id: str = Field(
        ...,
        description="service_id of the microservice that was deployed.",
    )
    version: str = Field(
        ...,
        description="The version that was deployed in this event.",
    )
    deployed_by: str = Field(
        ...,
        description="GitHub username or CI bot name that triggered the deployment.",
    )
    timestamp: datetime = Field(
        ...,
        description="RFC-3339 UTC timestamp of when the deployment completed.",
    )
    status: DeploymentStatus = Field(
        ...,
        description="Final status of the deployment pipeline run.",
    )
    commit_sha: str = Field(
        ...,
        description="Full 40-character Git commit SHA that was deployed.",
    )
    rollback_of: Optional[str] = Field(
        default=None,
        description=(
            "event_id of the deployment this event rolls back, if applicable. "
            "Cognee models this as a 'rolls_back' edge for root-cause chaining."
        ),
    )
    changelog: Optional[str] = Field(
        default=None,
        description="Free-text summary of changes included in this deployment.",
    )


class FailureSignature(BaseModel):
    """
    Encodes the observable symptoms of a failure mode.
    Cognee indexes FailureSignature nodes and connects them to the services and
    deployment events that correlate with them, forming the basis of
    autonomous root-cause analysis via graph traversal.
    """

    signature_id: str = Field(
        ...,
        description="Unique hash or UUID for this failure pattern.",
    )
    service_id: str = Field(
        ...,
        description="service_id of the primary failing component.",
    )
    severity: SeverityLevel = Field(
        ...,
        description="Severity tier of this failure signature.",
    )
    error_code: str = Field(
        ...,
        description=(
            "Machine-readable error code, e.g. 'HTTP_504', 'REDIS_CONN_TIMEOUT'. "
            "Cognee uses this for exact-match graph lookups."
        ),
    )
    symptom_description: str = Field(
        ...,
        description=(
            "Natural-language description of the observable symptoms. "
            "This field is the primary input for Cognee's semantic search index."
        ),
    )
    upstream_culprit_id: Optional[str] = Field(
        default=None,
        description=(
            "service_id of the upstream dependency identified as the root cause. "
            "When present, Cognee adds a 'caused_by' edge enabling multi-hop RCA."
        ),
    )
    detected_at: datetime = Field(
        ...,
        description="UTC timestamp when monitoring first detected this failure.",
    )
    affected_endpoints: List[str] = Field(
        default_factory=list,
        description="List of API paths impacted, e.g. ['/v1/charge', '/v1/refund'].",
    )
    metric_snapshot: dict = Field(
        default_factory=dict,
        description=(
            "Key-value map of metric values at detection time, "
            "e.g. {'error_rate': 0.42, 'p99_ms': 8200, 'cache_hit_ratio': 0.02}."
        ),
    )


class IncidentResolution(BaseModel):
    """
    Documents the resolution of a production incident, forming the 'memory'
    that Cognee preserves to prevent the team from suffering the same
    'Hangover' amnesia in the next on-call rotation.
    """

    resolution_id: str = Field(
        ...,
        description="Unique identifier for this resolution record.",
    )
    signature_id: str = Field(
        ...,
        description="Foreign key to the FailureSignature this resolution addresses.",
    )
    resolved_by: str = Field(
        ...,
        description="GitHub username or team_id of the engineer who resolved the incident.",
    )
    strategy: ResolutionStrategy = Field(
        ...,
        description="High-level remediation category applied.",
    )
    root_cause_summary: str = Field(
        ...,
        description=(
            "Plain-English root-cause analysis written by the resolving engineer. "
            "This is the highest-value field for Cognee's semantic recall — future "
            "on-call engineers query against this text to surface similar past incidents."
        ),
    )
    steps_taken: List[str] = Field(
        default_factory=list,
        description=(
            "Ordered list of remediation steps executed. "
            "Cognee preserves the sequence as an ordered 'resolution_step' subgraph."
        ),
    )
    time_to_detect_min: float = Field(
        ...,
        gt=0.0,
        description="Minutes elapsed between incident start and detection (TTD).",
    )
    time_to_resolve_min: float = Field(
        ...,
        gt=0.0,
        description="Minutes elapsed between detection and full service restoration (TTR).",
    )
    resolved_at: datetime = Field(
        ...,
        description="UTC timestamp when the service was confirmed healthy.",
    )
    postmortem_url: Optional[str] = Field(
        default=None,
        description="Link to the full postmortem document in Confluence / Notion.",
    )
    prevention_actions: List[str] = Field(
        default_factory=list,
        description=(
            "Follow-up action items to prevent recurrence. "
            "Cognee attaches these as 'prevents' edges to the FailureSignature node."
        ),
    )


# ---------------------------------------------------------------------------
# API request / response wrappers
# ---------------------------------------------------------------------------


class MemoryPayload(BaseModel):
    """Generic wrapper for the /memory/remember ingestion endpoint."""

    dataset_name: str = Field(
        default="incident_graph",
        description="Cognee dataset namespace for multi-tenant isolation.",
    )
    teams: List[EngineeringTeam] = Field(default_factory=list)
    services: List[Microservice] = Field(default_factory=list)
    deployments: List[DeploymentEvent] = Field(default_factory=list)
    failures: List[FailureSignature] = Field(default_factory=list)
    resolutions: List[IncidentResolution] = Field(default_factory=list)


class RecallQuery(BaseModel):
    """Query parameters for the /memory/recall endpoint."""

    query: str = Field(
        ...,
        description=(
            "Natural-language question or keyword phrase. "
            "Cognee performs a hybrid semantic + graph search against this string."
        ),
    )
    dataset_name: str = Field(
        default="incident_graph",
        description="Dataset namespace to scope the recall query.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=50,
        description="Maximum number of graph nodes/chunks to return.",
    )


class RecallResult(BaseModel):
    """Structured response from the /memory/recall endpoint."""

    query: str = ""
    results: List[Any] = Field(default_factory=list)
    dataset_name: str = ""
    result_count: int = 0
    nodes: List[dict] = Field(default_factory=list)
    edges: List[dict] = Field(default_factory=list)
    incidents: List[dict] = Field(default_factory=list)
    analysis: Optional[str] = None


class OperationResponse(BaseModel):
    """Standard success/failure response envelope."""

    status: str
    message: str
    detail: Optional[dict] = None
