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
The system uses a sophisticated KQL query to:
- Monitor domain controllers (Computer contains "DC" or "DomainController")
- Track critical Event IDs (4625, 4648, 4771, 4776, 1102, 4719, 4720, 4724, 4738, 4781)
- Apply intelligent filtering (only alerts on 3+ repeated events)
- Categorize by severity (critical, high, medium, low)
- Correlate events by computer, event type, and timeframe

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
- **New Event Types**: Add to KQL query in `_build_domain_controller_query()`
- **Additional Data Sources**: Create new handlers following LogAnalyticsQueryHandler pattern
- **Custom ServiceNow Fields**: Extend incident_data in `_create_incident()`
- **Alert Processing**: Modify `process_event()` for custom enrichment

## Critical Code Sections

### KQL Query Construction
The domain controller monitoring query in `query_handler.py` is the core of the system. It:
- Uses summarization to reduce noise
- Applies intelligent thresholds (EventCount >= 3)
- Categorizes events by security impact
- Limits results to prevent function timeout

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

- **Query Limits**: KQL query limited to 100 results to prevent timeout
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
