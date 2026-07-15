# Demo Data

Sample data for IncidentLens that demonstrates the "Payroll Export Failure" incident scenario.

## Files

| File | Type | Description |
|------|------|-------------|
| `payroll-worker.log` | Worker Log | Shows successful batch followed by connection timeout failure |
| `application.log` | Application Log | API gateway, deployment controller, mongo-connector, db-proxy logs |
| `deployment.json` | Deployment | mongo-connector v2.4.1 rolling update (the trigger) |
| `alert.json` | Alert | Datadog critical alert for health check failure |
| `runbook-payroll.md` | Runbook | Operational runbook with troubleshooting steps |
| `architecture-payroll.md` | Architecture Doc | System architecture showing service dependencies |
| `historical-incident.md` | Incident Report | Previous similar incident (MongoDB failover) |

## Scenario

1. **08:38:05** — `mongo-connector` v2.4.1 deployed (rolling update terminates existing connections)
2. **08:41:02** — Payroll worker starts batch job
3. **08:41:05** — Connection pool exhausted (mongo-connector still warming up)
4. **08:41:08** — Database connection timeout
5. **08:41:18** — Worker fails after 3 retry attempts

**Root Cause:** Worker started before mongo-connector's connection pool finished warming up (~60s required, only ~3 minutes after deployment began).

## Usage

The seed script automatically loads this data when you run:
```bash
docker compose up --build
```

Login with: `demo@incidentlens.dev` / `demo1234`
