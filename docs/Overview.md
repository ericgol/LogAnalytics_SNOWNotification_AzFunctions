# Log Analytics ServiceNow Integration Overview

## Purpose

This Azure Functions application provides automated incident management by:

1. **Monitoring**: Continuously queries Azure Log Analytics for domain controller security events
2. **Processing**: Analyzes events using KQL queries and applies intelligent filtering
3. **Alerting**: Creates ServiceNow incidents for critical and repeated security events
4. **Correlation**: Groups related events to reduce noise and improve incident quality

## Key Differences from Splunk Version

### Data Source Changes
- **From**: Splunk webhook-driven alerts
- **To**: Azure Log Analytics timer-based queries
- **Benefit**: More control over query logic and scheduling

### Authentication Changes  
- **From**: Static API tokens and credentials
- **To**: Azure Managed Identity + environment variables
- **Benefit**: Enhanced security and automated credential management

### Query Language Changes
- **From**: Splunk SPL (Search Processing Language)
- **To**: KQL (Kusto Query Language) 
- **Benefit**: Better performance and Azure-native integration

### Event Processing Changes
- **From**: Real-time webhook processing
- **To**: Batch processing with intelligent correlation
- **Benefit**: Reduced alert fatigue and better event grouping

## Implementation Approach

This implementation follows the same architectural patterns as the original Splunk version:

- **Modular Design**: Separate modules for data source, processing, and ServiceNow integration
- **Configuration Management**: Template-based configuration with environment variable overrides
- **Error Handling**: Comprehensive logging and retry mechanisms
- **Extensibility**: Easy to add new event types or notification channels

## Deployment Model

- **Infrastructure**: Azure Functions Consumption Plan for cost efficiency
- **Scheduling**: Timer trigger every 5 minutes (configurable)
- **Scaling**: Automatic scaling based on execution frequency
- **Monitoring**: Built-in Azure Application Insights integration

## Security Model

- **Identity**: Uses Azure Managed Identity for Log Analytics access
- **Secrets**: ServiceNow credentials stored in Azure Function App settings
- **Network**: All communication over HTTPS with certificate validation
- **Logging**: Sensitive data excluded from logs and telemetry