# Architecture: Payroll System

## System Overview
The payroll system processes employee compensation data and delivers it to external payroll providers for payment disbursement.

## Components

### payroll-api
- **Type:** REST API (Node.js/Express)
- **Replicas:** 3
- **Port:** 8080
- **Health:** /health
- **Dependencies:** mongo-connector, redis-cache
- **Purpose:** Serves payroll data to internal dashboards and management tools

### payroll-worker
- **Type:** CronJob (Python)
- **Schedule:** Every 15 minutes
- **Dependencies:** mongo-connector, sftp-client
- **Purpose:** Batch-processes payroll records and uploads to external provider
- **Timeout:** 10 minutes per run

### mongo-connector
- **Type:** Connection pooling proxy (Go)
- **Replicas:** 3
- **Port:** 27017 (proxy), 8080 (metrics)
- **Purpose:** Manages connection pool to MongoDB, provides circuit breaking
- **Pool size:** 10 connections per pod
- **Circuit breaker:** Opens after 3 consecutive failures, half-open after 30s

### MongoDB Cluster
- **Primary:** mongo-primary-01
- **Secondary:** mongo-secondary-01, mongo-secondary-02
- **Replica set:** rs-payroll
- **Storage:** 500GB SSD
- **Backup:** Hourly snapshots to S3

## Data Flow
```
payroll-api  →  mongo-connector  →  MongoDB
payroll-worker  →  mongo-connector  →  MongoDB
payroll-worker  →  SFTP  →  External Provider
```

## Deployment
- All services deployed via ArgoCD
- Canary deployments for payroll-api
- Rolling updates for mongo-connector and payroll-worker
- MongoDB managed by operator (no direct deployments)

## Known Issues
- mongo-connector connection pool takes ~60s to warm up after restart
- During rolling updates, existing connections are terminated (by design)
- payroll-worker does NOT wait for mongo-connector readiness before starting
- If worker starts during mongo-connector deployment, connections will fail

## Monitoring
- **Metrics:** Datadog (service.*, mongodb.*, network.*)
- **Logs:** Datadog Log Management
- **Traces:** Datadog APM
- **Alerts:** PagerDuty (P1 for export failures, P2 for latency)
