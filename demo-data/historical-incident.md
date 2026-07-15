# Historical Incident Report: INC-2023-1102

## Title
Payroll Export Delay Due to MongoDB Failover

## Date
2023-11-02

## Severity
SEV-3

## Status
Resolved

## Summary
Payroll export job failed during a scheduled MongoDB maintenance window. The maintenance caused a primary failover that was not communicated to the payroll team, resulting in a 45-minute delay in payroll processing.

## Timeline
- 06:00 - MongoDB maintenance window began (planned)
- 06:02 - Primary failover initiated
- 06:03 - mongo-connector detected new primary
- 06:05 - Connection pool re-established
- 06:15 - Payroll worker triggered (scheduled)
- 06:15 - Worker connected successfully (no issue)
- 08:00 - Second maintenance phase: index rebuild
- 08:02 - Queries slowed significantly (full table scans)
- 08:15 - Payroll worker triggered
- 08:15 - Worker timeout after 10 minutes (slow queries)
- 08:25 - Alert fired: payroll export failed
- 08:30 - On-call acknowledged, identified maintenance as cause
- 08:45 - Index rebuild complete, normal performance restored
- 09:00 - Payroll worker successful on next run

## Root Cause
MongoDB index rebuild during maintenance window caused full collection scans, making payroll queries exceed the 10-minute job timeout. The maintenance window was not communicated to application teams.

## Resolution
- Waited for index rebuild to complete
- Payroll export succeeded on next scheduled run (09:00)
- No data loss

## Preventive Actions
- Added maintenance window notifications to #payroll-alerts
- Added pre-maintenance check: verify no critical jobs running
- Increased worker timeout to 15 minutes
- Added slow-query alerting threshold at 3000ms

## Lessons Learned
- Cross-team communication is critical for maintenance windows
- MongoDB index rebuilds can cause significant query latency
- Worker timeouts should account for degraded database performance
