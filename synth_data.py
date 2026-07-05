TOPOLOGY_PAYLOAD = {
  "dataset_name": "hackathon_demo",
  "teams": [
    {
      "team_id": "team-1",
      "name": "Team 1",
      "slack_channel": "#alerts-1",
      "on_call_engineer": "Eng 1",
      "services_owned": [
        "api-gateway",
        "redis-cache",
        "gpu-cluster",
        "auth-service",
        "user-db",
        "microservice-12"
      ]
    },
    {
      "team_id": "team-2",
      "name": "Team 2",
      "slack_channel": "#alerts-2",
      "on_call_engineer": "Eng 2",
      "services_owned": [
        "payment-api",
        "payment-db",
        "microservice-11"
      ]
    },
    {
      "team_id": "team-3",
      "name": "Team 3",
      "slack_channel": "#alerts-3",
      "on_call_engineer": "Eng 3",
      "services_owned": [
        "fraud-scorer",
        "ml-inference",
        "microservice-10"
      ]
    }
  ],
  "services": [
    {
      "service_id": "api-gateway",
      "name": "API Gateway",
      "team_id": "team-1",
      "depends_on": [
        "payment-api",
        "auth-service"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "payment-api",
      "name": "Payment API",
      "team_id": "team-2",
      "depends_on": [
        "fraud-scorer",
        "payment-db"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "fraud-scorer",
      "name": "Fraud Scorer",
      "team_id": "team-3",
      "depends_on": [
        "redis-cache",
        "ml-inference"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "redis-cache",
      "name": "Redis Cache",
      "team_id": "team-1",
      "depends_on": [],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "ml-inference",
      "name": "ML Inference",
      "team_id": "team-3",
      "depends_on": [
        "gpu-cluster"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "gpu-cluster",
      "name": "GPU Cluster",
      "team_id": "team-1",
      "depends_on": [],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "payment-db",
      "name": "Payment DB",
      "team_id": "team-2",
      "depends_on": [],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "auth-service",
      "name": "Auth Service",
      "team_id": "team-1",
      "depends_on": [
        "user-db"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "user-db",
      "name": "User DB",
      "team_id": "team-1",
      "depends_on": [],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 100.0,
      "tags": [
        "core"
      ]
    },
    {
      "service_id": "microservice-10",
      "name": "Generic Service 10",
      "team_id": "team-3",
      "depends_on": [
        "payment-api"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 50.0,
      "tags": [
        "generic"
      ]
    },
    {
      "service_id": "microservice-11",
      "name": "Generic Service 11",
      "team_id": "team-2",
      "depends_on": [
        "payment-api"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 50.0,
      "tags": [
        "generic"
      ]
    },
    {
      "service_id": "microservice-12",
      "name": "Generic Service 12",
      "team_id": "team-1",
      "depends_on": [
        "payment-api"
      ],
      "version": "1.0.0",
      "language": "Python",
      "slo_uptime_pct": 99.9,
      "p99_latency_ms": 50.0,
      "tags": [
        "generic"
      ]
    }
  ]
}

INCIDENT_PAYLOAD = {
  "dataset_name": "hackathon_demo",
  "deployments": [
    {
      "event_id": "deploy-user-db-1",
      "service_id": "user-db",
      "version": "1.1.0",
      "deployed_by": "ci-cd",
      "timestamp": "2026-07-04T08:01:00Z",
      "status": "SUCCESS",
      "commit_sha": "abcd",
      "rollback_of": None,
      "changelog": "Routine upgrade."
    },
    {
      "event_id": "deploy-ml-inference-2",
      "service_id": "ml-inference",
      "version": "1.2.0",
      "deployed_by": "ci-cd",
      "timestamp": "2026-07-04T08:02:00Z",
      "status": "SUCCESS",
      "commit_sha": "abcd",
      "rollback_of": None,
      "changelog": "Routine upgrade."
    },
    {
      "event_id": "deploy-api-gateway-3",
      "service_id": "api-gateway",
      "version": "1.3.0",
      "deployed_by": "ci-cd",
      "timestamp": "2026-07-04T08:03:00Z",
      "status": "SUCCESS",
      "commit_sha": "abcd",
      "rollback_of": None,
      "changelog": "Routine upgrade."
    },
    {
      "event_id": "deploy-api-gateway-4",
      "service_id": "api-gateway",
      "version": "1.4.0",
      "deployed_by": "ci-cd",
      "timestamp": "2026-07-04T08:04:00Z",
      "status": "SUCCESS",
      "commit_sha": "abcd",
      "rollback_of": None,
      "changelog": "Routine upgrade."
    },
    {
      "event_id": "deploy-payment-api-5",
      "service_id": "payment-api",
      "version": "1.5.0",
      "deployed_by": "ci-cd",
      "timestamp": "2026-07-04T08:05:00Z",
      "status": "SUCCESS",
      "commit_sha": "abcd",
      "rollback_of": None,
      "changelog": "Routine upgrade."
    },
    {
      "event_id": "deploy-redis-bad",
      "service_id": "redis-cache",
      "version": "7.2.3",
      "deployed_by": "infra-bot",
      "timestamp": "2026-07-04T08:00:00Z",
      "status": "SUCCESS",
      "commit_sha": "evil123",
      "rollback_of": None,
      "changelog": "Upgraded Redis; changed maxmemory-policy to allkeys-lru."
    }
  ],
  "failures": [
    {
      "signature_id": "sig-1",
      "service_id": "redis-cache",
      "severity": "HIGH",
      "error_code": "REDIS_EVICTION",
      "symptom_description": "Redis eviction spike",
      "upstream_culprit_id": None,
      "detected_at": "2026-07-04T10:14:00Z",
      "affected_endpoints": [],
      "metric_snapshot": {}
    },
    {
      "signature_id": "sig-2",
      "service_id": "fraud-scorer",
      "severity": "HIGH",
      "error_code": "CACHE_MISS",
      "symptom_description": "Cache miss storm due to redis",
      "upstream_culprit_id": "redis-cache",
      "detected_at": "2026-07-04T10:15:00Z",
      "affected_endpoints": [],
      "metric_snapshot": {}
    },
    {
      "signature_id": "sig-3",
      "service_id": "payment-api",
      "severity": "CRITICAL",
      "error_code": "HTTP_504",
      "symptom_description": "Timeout calling fraud scorer",
      "upstream_culprit_id": "fraud-scorer",
      "detected_at": "2026-07-04T10:16:00Z",
      "affected_endpoints": [],
      "metric_snapshot": {}
    }
  ]
}

