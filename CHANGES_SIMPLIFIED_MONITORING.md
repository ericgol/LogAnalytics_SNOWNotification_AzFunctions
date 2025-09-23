# Simplified Domain Controller Monitoring - Changes Summary

## Overview
The KQL query has been simplified to focus on basic domain controller availability monitoring, addressing the critical gap you mentioned around knowing if DCs are down. This complements your existing Sentinel security monitoring.

## Key Changes Made

### 1. Simplified KQL Query (`src/loganalytics_integration/query_handler.py`)
**Before**: Complex security event monitoring with multiple Event IDs (4625, 4648, 4771, etc.)
**After**: Two focused availability scenarios:

#### Scenario 1: NTDS Service Monitoring
- Monitors Windows Event Log (System)
- Tracks Service Control Manager events (Event IDs 7034, 7036)
- Filters for NTDS service specifically
- Detects service crashes and unexpected stops

#### Scenario 2: Agent Heartbeat Monitoring  
- Monitors Log Analytics agent connectivity
- Creates custom Event ID 9999 for offline agents
- Alerts when DCs haven't reported heartbeat in 5+ minutes
- Provides last-seen timestamps

### 2. Updated Event Processing
- **Alert Titles**: Now use `IssueType` for clearer incident naming
- **Descriptions**: Focus on availability issues with clear problem statements
- **Severity**: All DC availability issues marked as critical
- **Categories**: `service-availability` and `agent-connectivity`

### 3. Enhanced Documentation
- Updated WARP.md with new monitoring focus
- Added extensibility points for additional services
- Clarified query construction approach

## Benefits of This Approach

### ✅ Immediate Value
- **Catches Critical Failures**: NTDS service down = DC unusable
- **Agent Monitoring**: Know when DC agents stop reporting
- **Reduced False Positives**: No more noise from authentication events
- **Better Performance**: Simpler query = faster execution

### ✅ Operational Excellence
- **Clear Incident Titles**: "NTDS Service Issue on DC01" vs generic security alerts
- **Actionable Alerts**: Each alert indicates a clear availability problem
- **Complements Security**: Works alongside Sentinel for comprehensive monitoring
- **Infrastructure Focus**: Monitors what keeps DCs running, not just security

## Testing the Changes

### Manual Query Testing
1. Copy the KQL query from `view_query.py` 
2. Test in your Log Analytics workspace
3. Verify DC computer detection works for your naming conventions

### Local Testing
```bash
# View the new query structure
python3 view_query.py

# Test event processing (requires Azure dependencies)
python3 test_simplified_query.py
```

## Deployment Steps

1. **Test Query**: Validate in Log Analytics workspace first
2. **Deploy Function**: Use existing deployment process
3. **Monitor Results**: Check ServiceNow for new incident types
4. **Validate Alerting**: Confirm both NTDS and agent scenarios trigger

## Customization Options

### DC Detection Logic
Modify the `DCComputers` query to match your environment:
```kql
let DCComputers = (
    Heartbeat
    | where Computer contains "DC" or Computer contains "DomainController" 
        or Computer contains "dc" or Computer contains "domain"
    | distinct Computer
);
```

### Additional Services
Add DNS, KDC, or other services to the NTDS monitoring:
```kql
| where ParameterXml contains "NTDS" or ParameterXml contains "DNS"
    or RenderedDescription contains "NTDS" or RenderedDescription contains "DNS"
```

### Timespan Adjustment
Change monitoring window via environment variable:
```bash
QUERY_TIMESPAN_MINUTES="10"  # Monitor last 10 minutes instead of 5
```

## Monitoring and Alerting

### Expected ServiceNow Incidents
- **NTDS Service Issue on [DC-Name]**: When NTDS service stops/crashes
- **Agent Offline on [DC-Name]**: When DC agent doesn't report heartbeat

### Alert Frequency
- **NTDS Issues**: Only when service actually fails (rare but critical)
- **Agent Issues**: When connectivity lost for 5+ minutes (configurable)

## Troubleshooting

### No Alerts Generated
- Check Log Analytics workspace ID configuration
- Verify DC agents are installed and reporting
- Test KQL query manually in Log Analytics

### False Positives
- Adjust DC computer name detection logic
- Modify heartbeat timeout threshold
- Verify NTDS service filtering

### Missing Domain Controllers
- Update DCComputers query for your naming conventions
- Check agent installation on all DCs
- Verify heartbeat data exists

## Future Enhancements

### Phase 2 Additions
- **DNS Service Monitoring**: Add Event IDs for DNS service failures
- **KDC Service Monitoring**: Monitor Kerberos Key Distribution Center
- **Disk Space Monitoring**: Alert on low disk space for SYSVOL/NTDS
- **Replication Monitoring**: Track AD replication failures

### Integration Opportunities
- **Azure Monitor Integration**: Connect with Azure Monitor alerts
- **Teams Notifications**: Add Teams channel notifications for critical issues
- **Dashboards**: Create Log Analytics dashboards for DC health

This simplified approach provides immediate value by catching the most critical DC failures while setting the foundation for expanded monitoring capabilities.