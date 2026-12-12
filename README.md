# Cloud Service Status & Incident Monitor

An end-to-end DevOps mini-project demonstrating Git source control, automated testing and security scanning (`pytest`, `bandit`, `pip-audit`), Docker containerization, automated EC2 deployment via GitHub Actions, and live observability (`/health`, `/metrics`, structured logs, and AWS CloudWatch).

## Endpoints
- `GET /` — Live web dashboard for viewing and registering microservices
- `GET /api/services` — JSON service status inventory
- `POST /services` — Register a new microservice (`name`, `status`)
- `GET /health` — Health check returning HTTP `200`, timestamp, and uptime
- `GET /metrics` — Operational counters (`requests_total`, `errors_total`, `uptime_seconds`)
