# Runbook: Payroll Export Failure

## Overview
The payroll export worker runs every 15 minutes to batch-process employee payroll records and upload them to the external payroll provider via SFTP.

## Architecture
- **Service:** payroll-worker (Kubernetes CronJob)
- **Database:** MongoDB (mongo-primary-01, mongo-secondary-01)
- **Connector:** mongo-connector service (connection pooling proxy)
- **External:** SFTP server at sftp.payrollprovider.com

## Common Failure Modes

### 1. Database Connection Timeout
**Symptoms:**
- Worker logs show "Database connection timeout"
- Connection pool exhausted warnings precede the timeout
- mongo-connector health checks failing

**Root Cause:** Usually caused by:
- MongoDB primary failover
- mongo-connector deployment (connections reset during rolling update)
- Network partition between worker and database

**Resolution:**
1. Check mongo-connector pod status: `kubectl get pods -l app=mongo-connector`
2. Check MongoDB primary: `kubectl exec mongo-primary-01 -- mongosh --eval "rs.status()"`
3. If mongo-connector was recently deployed, wait for connection pool to warm up (60s)
4. If MongoDB is down, initiate failover to secondary

### 2. SFTP Upload Failure
**Symptoms:**
- Worker logs show "SFTP connection refused" or "Upload timeout"

**Resolution:**
1. Verify SFTP endpoint: `nc -zv sftp.payrollprovider.com 22`
2. Check credentials in Vault: `vault read secret/payroll/sftp`
3. Contact payroll provider if endpoint is down

### 3. Data Validation Failure
**Symptoms:**
- Worker logs show "Validation failed" with specific field errors

**Resolution:**
1. Check recent employee data changes
2. Review validation rules in `payroll-worker/config/validation.yaml`
3. Fix data and rerun batch manually

## Escalation
- **L1:** #payroll-alerts Slack channel
- **L2:** Payroll team on-call (PagerDuty)
- **L3:** Platform team (database/infrastructure issues)

## Recovery Commands
```bash
# Rerun failed batch
kubectl exec payroll-worker -- ./run-batch.sh --batch-id=BATCH-ID --retry

# Check connection pool status
kubectl exec mongo-connector-POD -- curl localhost:8080/metrics | grep pool

# Force mongo-connector restart
kubectl rollout restart deployment/mongo-connector
```

## SLA
- Payroll exports must complete within 30 minutes of scheduled time
- Maximum 1 missed export per month
- Recovery time target: 15 minutes
