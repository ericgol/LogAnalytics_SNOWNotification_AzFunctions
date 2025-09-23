# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Project Overview

This is an Azure Functions application that integrates Azure Log Analytics with ServiceNow for automated incident management. It monitors domain controllers through Log Analytics agents and automatically creates ServiceNow incidents when critical security events are detected.

**Key Architecture**: Timer-triggered Azure Function → Log Analytics KQL queries → Event processing → ServiceNow API integration

## Common Development Commands

### Local Development
```bash
# Install Python dependencies
pip install -r requirements.txt

# Initialize Azure Functions runtime
func init --python

# Run function locally (requires local.settings.json)
func start

# Test the function manually
func start --verbose
```

### Testing
```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ --cov=src --cov-report=html

# Run specific test file
pytest tests/test_query_handler.py -v
```

### Code Quality
```bash
# Format code
black src/ tests/

# Sort imports
isort src/ tests/

# Lint code
flake8 src/ tests/

# Type checking
mypy src/
```

### Deployment
```bash
# Deploy using the provided script
./scripts/deploy-azure-functions.sh

# Manual deployment via Azure Functions CLI
func azure functionapp publish <function-app-name> --python
```

## Architecture & Key Components

### Core Integration Flow
1. **Timer Trigger** (`src/azure_functions/log_analytics_trigger/`) - Runs every 5 minutes
2. **Log Analytics Handler** (`src/loganalytics_integration/query_handler.py`) - Executes KQL queries
3. **ServiceNow Manager** (`src/servicenow_integration/incident_manager.py`) - Creates/updates incidents

### Authentication Strategy
- **Log Analytics**: Uses Azure Managed Identity (DefaultAzureCredential)
- **ServiceNow**: Basic authentication via environment variables
- **Azure Resources**: Managed Identity with role-based access control

### Event Processing Logic
The system uses a simplified KQL query focused on critical domain controller availability:
- **NTDS Service Monitoring**: Detects when NTDS service stops or encounters issues (Event IDs 7034, 7036)
- **Agent Heartbeat Monitoring**: Alerts when DC agents haven't reported in 5+ minutes (Custom Event ID 9999)
- **Smart DC Detection**: Identifies domain controllers by computer name patterns ("DC", "DomainController", "domain")
- **Critical Priority**: All availability issues are marked as critical severity
- **Focused Alerting**: Eliminates noise from normal authentication activities

### ServiceNow Integration Pattern
- **Deduplication**: Uses correlation_id to prevent duplicate incidents
- **Priority Mapping**: Severity → ServiceNow priority (critical=1, high=2, etc.)
- **Automatic Updates**: Updates existing incidents when new events occur
- **Custom Fields**: Uses u_alert_source, u_alert_id, u_computer, u_event_id for tracking

## Configuration Management

### Required Environment Variables
```bash
# Azure Log Analytics
LOG_ANALYTICS_WORKSPACE_ID="workspace-id"
QUERY_TIMESPAN_MINUTES="5"

# ServiceNow API
SERVICENOW_INSTANCE_URL="https://instance.service-now.com"
SERVICENOW_USERNAME="username"
SERVICENOW_PASSWORD="password"
SERVICENOW_ASSIGNMENT_GROUP="IT Operations"
SERVICENOW_CALLER_ID="log.analytics.system"
```

### Configuration Template
- Use `config/config.template.json` as the base configuration
- Contains event ID mappings, severity classifications, and ServiceNow field mappings
- Environment variables override template values

## Development Patterns

### Error Handling Strategy
- Comprehensive logging with structured data
- Graceful degradation (individual event failures don't stop processing)
- Azure Application Insights integration for monitoring
- Retry logic for transient failures (configured in host.json)

### Data Flow Pattern
1. Raw Log Analytics events → Standardized alert format
2. Alert enrichment (urgency calculation, metadata addition)
3. ServiceNow incident mapping with custom fields
4. Deduplication and update logic

### Extensibility Points
- **Additional Services**: Add DNS, KDC, or other critical service monitoring to KQL query in `_build_domain_controller_query()`
- **DC Detection Logic**: Modify DCComputers query to match your naming conventions
- **Custom Timespan**: Adjust query timespan for different monitoring intervals
- **Additional Data Sources**: Create new handlers following LogAnalyticsQueryHandler pattern
- **Custom ServiceNow Fields**: Extend incident_data in `_create_incident()`
- **Alert Processing**: Modify `process_event()` for custom enrichment

## Critical Code Sections

### KQL Query Construction
The domain controller monitoring query in `query_handler.py` is the core of the system. It:
- Uses two critical monitoring scenarios: NTDS service status and agent heartbeat
- Identifies domain controllers through naming patterns and heartbeat data
- Creates custom Event ID 9999 for agent connectivity issues
- Focuses on availability rather than security events
- Limits results to 50 to prevent function timeout

### ServiceNow Deduplication Logic
The `_find_existing_incident()` method prevents duplicate tickets by:
- Searching correlation_id field
- Fallback search in short_description
- Only creating new incidents when no match found

### Azure Function Trigger Configuration
Timer trigger in `function.json` uses cron expression "0 */5 * * * *" (every 5 minutes)
- Configurable via template
- Monitor setting enabled for missed executions
- HTTP output binding for debugging

## Performance Considerations

- **Query Limits**: KQL query limited to 50 results to prevent timeout
- **Simplified Logic**: Two focused scenarios reduce query complexity and execution time
- **Concurrent Processing**: ServiceNow API calls limited to prevent rate limiting
- **Function Timeout**: 5-minute timeout configured in host.json
- **Event Batching**: Processes events individually with continue-on-error pattern

## Security Requirements

- Never commit ServiceNow credentials to version control
- Use Azure Managed Identity for all Azure resource access
- Store sensitive configuration in Azure Function App Settings
- Validate all inputs before ServiceNow API calls
- Log security events without exposing sensitive data

## Monitoring & Troubleshooting

### Key Application Insights Queries
```kql
// Function execution logs
traces
| where cloud_RoleName == "function-app-name"
| where severityLevel >= 2
| order by timestamp desc

// Performance monitoring
dependencies
| where type == "HTTP"
| where target contains "service-now.com"
| summarize avg(duration) by name
```

### Common Issues
- **No events found**: Verify Log Analytics workspace ID and agent configuration
- **ServiceNow API errors**: Check credentials and rate limits
- **Function timeouts**: Reduce query timespan or optimize KQL query
- **Duplicate incidents**: Verify correlation_id field mapping
