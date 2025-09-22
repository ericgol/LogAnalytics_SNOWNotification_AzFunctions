# Log Analytics ServiceNow Notification System

A comprehensive notification system that integrates Azure Log Analytics with ServiceNow for automated incident management based on domain controller events and security telemetry.

## Overview

This system monitors domain controllers through Azure Log Analytics agents and automatically creates ServiceNow incidents when critical security events are detected. It replaces Splunk-based alerting with Azure-native Log Analytics queries and maintains the same ServiceNow integration patterns.

## Architecture

```
Domain Controllers → Log Analytics Agents → Azure Log Analytics Workspace
                                                        ↓
Azure Function (Timer Trigger) ← KQL Queries ← Log Analytics API
                ↓
    Alert Processing & Filtering
                ↓
        ServiceNow API → Incident Creation/Updates
```

### Components

- **Azure Functions**: Serverless compute for timer-based Log Analytics queries and ServiceNow API calls
- **Azure Log Analytics**: Centralized logging and query platform for domain controller events
- **Log Analytics Agents**: Installed on domain controllers to collect security events
- **ServiceNow Integration**: API handlers for ticket creation and updates
- **Configuration Management**: Environment-specific settings and credentials
- **Monitoring & Logging**: Azure Application Insights integration

## Features

- **Scheduled Event Monitoring**: Timer-triggered queries to Log Analytics every 5 minutes
- **Domain Controller Focus**: Specifically monitors DC security events and authentication patterns
- **Intelligent Alerting**: Only creates alerts for repeated events (configurable threshold)
- **Automatic ServiceNow Integration**: Creates and updates incidents based on event severity
- **Event Correlation**: Groups related events by computer, event type, and timeframe
- **Comprehensive Logging**: Structured logging with Azure Application Insights
- **Managed Identity Authentication**: Secure, credential-free Azure resource access

## Monitored Events

The system monitors these critical domain controller events:

| Event ID | Description | Severity | Category |
|----------|-------------|----------|----------|
| 4625 | Failed logon attempts | High | Authentication |
| 4648 | Logon with explicit credentials | Medium | Authentication |
| 4771 | Kerberos pre-authentication failed | High | Authentication |
| 4776 | Domain controller credential validation | Medium | Authentication |
| 1102 | Audit log was cleared | **Critical** | Security Audit |
| 4719 | System audit policy changed | **Critical** | Security Audit |
| 4720 | User account created | Medium | Account Management |
| 4724 | Password reset attempt | Medium | Account Management |
| 4738 | User account changed | Low | Account Management |
| 4781 | Account name changed | Low | Account Management |

## Prerequisites

- Azure subscription with Function Apps enabled
- Azure Log Analytics workspace with domain controllers sending data
- Log Analytics agents installed on domain controllers
- ServiceNow instance with API access
- Python 3.9+ for local development
- Azure CLI for deployment

## Quick Start

1. **Clone this repository**
   ```bash
   git clone <repository-url>
   cd LogAnalytics_SNOWNotification_AzFunctions
   ```

2. **Configure environment variables**
   ```bash
   # Copy the configuration template
   cp config/config.template.json config/config.json
   
   # Edit config.json with your specific values
   ```

3. **Set up Azure resources**
   ```bash
   # Set environment variables for deployment
   export AZURE_RESOURCE_GROUP="your-resource-group"
   export AZURE_FUNCTION_APP_NAME="your-function-app"
   export LOG_ANALYTICS_WORKSPACE_ID="your-workspace-id"
   export SERVICENOW_INSTANCE_URL="https://your-instance.service-now.com"
   export SERVICENOW_USERNAME="your-username"
   export SERVICENOW_PASSWORD="your-password"
   
   # Deploy Azure Functions
   ./scripts/deploy-azure-functions.sh
   ```

4. **Configure Log Analytics permissions**
   ```bash
   # Get the function's managed identity principal ID from deployment output
   az role assignment create \
     --assignee <PRINCIPAL_ID> \
     --role "Log Analytics Reader" \
     --scope "/subscriptions/<SUBSCRIPTION_ID>/resourceGroups/<LA_RG>/providers/Microsoft.OperationalInsights/workspaces/<WORKSPACE_NAME>"
   ```

5. **Test the integration**
   - Trigger the function manually in the Azure portal
   - Check Application Insights for execution logs
   - Verify ServiceNow incident creation

## Project Structure

```
├── src/
│   ├── azure_functions/
│   │   └── log_analytics_trigger/    # Timer-triggered Azure Function
│   ├── loganalytics_integration/     # Log Analytics query handlers
│   └── servicenow_integration/       # ServiceNow API clients
├── config/                           # Configuration templates
├── docs/                            # Additional documentation
├── scripts/                         # Deployment and utility scripts
├── host.json                        # Azure Functions host configuration
├── requirements.txt                 # Python dependencies
└── README.md                        # This file
```

## Configuration

The system uses environment variables and configuration files to manage:

### Required Environment Variables

```bash
# Azure Log Analytics
LOG_ANALYTICS_WORKSPACE_ID="your-workspace-id"
QUERY_TIMESPAN_MINUTES="5"

# ServiceNow
SERVICENOW_INSTANCE_URL="https://your-instance.service-now.com"
SERVICENOW_USERNAME="your-username"
SERVICENOW_PASSWORD="your-password"
SERVICENOW_ASSIGNMENT_GROUP="IT Operations"
SERVICENOW_CALLER_ID="log.analytics.system"
```

### Optional Environment Variables

```bash
# Azure Authentication
AZURE_TENANT_ID="your-tenant-id"  # For service principal auth

# Performance Tuning
MAX_EVENTS_PER_EXECUTION="100"
MAX_CONCURRENT_INCIDENTS="10"
TIMEOUT_SECONDS="300"
```

## KQL Query Details

The system uses this KQL query to find domain controller security events:

```kql
SecurityEvent
| where Computer contains "DC" or Computer contains "DomainController"
| where EventID in (4625, 4648, 4771, 4776, 1102, 4719, 4720, 4724, 4738, 4781)
| where TimeGenerated >= ago(5m)
| extend Severity = case(
    EventID in (1102, 4719), "critical",
    EventID in (4625, 4771), "high", 
    EventID in (4648, 4776), "medium",
    "low"
)
| summarize EventCount = count(), 
           FirstSeen = min(TimeGenerated),
           LastSeen = max(TimeGenerated),
           Accounts = make_set(Account),
           SourceIPs = make_set(IpAddress)
    by Computer, EventID, Severity
| where EventCount >= 3  // Only alert on repeated events
| order by LastSeen desc
```

## Development

### Local Development Setup

1. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure local Azure Function runtime**
   ```bash
   func init --python
   ```

3. **Set up local.settings.json**
   ```json
   {
     "IsEncrypted": false,
     "Values": {
       "AzureWebJobsStorage": "your-storage-connection",
       "FUNCTIONS_WORKER_RUNTIME": "python",
       "LOG_ANALYTICS_WORKSPACE_ID": "your-workspace-id",
       "SERVICENOW_INSTANCE_URL": "https://your-instance.service-now.com",
       "SERVICENOW_USERNAME": "your-username",
       "SERVICENOW_PASSWORD": "your-password"
     }
   }
   ```

4. **Run locally**
   ```bash
   func start
   ```

### Testing

Run the test suite:
```bash
pytest tests/ -v
```

Run with coverage:
```bash
pytest tests/ --cov=src --cov-report=html
```

## Deployment

### Automated Deployment

Use the provided deployment script:
```bash
./scripts/deploy-azure-functions.sh
```

### Manual Deployment

1. **Create Azure resources**
   ```bash
   az group create --name myResourceGroup --location eastus
   az storage account create --name mystorageaccount --resource-group myResourceGroup
   az functionapp create --name myFunctionApp --resource-group myResourceGroup --storage-account mystorageaccount --consumption-plan-location eastus --runtime python --runtime-version 3.9
   ```

2. **Deploy function code**
   ```bash
   func azure functionapp publish myFunctionApp --python
   ```

3. **Configure application settings**
   ```bash
   az functionapp config appsettings set --name myFunctionApp --resource-group myResourceGroup --settings LOG_ANALYTICS_WORKSPACE_ID=your-workspace-id
   ```

## Monitoring & Troubleshooting

### Application Insights Integration

The function automatically logs to Application Insights. Key metrics to monitor:

- **Function execution success rate**
- **Log Analytics query performance** 
- **ServiceNow API response times**
- **Alert processing throughput**

### Common Issues

1. **No events found in Log Analytics**
   - Verify Log Analytics agents are installed on domain controllers
   - Check that agents are configured to send Security events
   - Ensure workspace ID is correct

2. **ServiceNow API errors**
   - Verify credentials and instance URL
   - Check ServiceNow API rate limits
   - Validate incident table permissions

3. **Function timeout**
   - Reduce query timespan or event count limits
   - Optimize KQL queries for performance
   - Consider breaking large batches into smaller chunks

### Log Analysis

Check function logs in Application Insights:
```kql
traces
| where cloud_RoleName == "your-function-app-name"
| where severityLevel >= 2  // Warning and above
| order by timestamp desc
```

## Security Considerations

- **Managed Identity**: Uses Azure Managed Identity for Log Analytics access
- **Credential Storage**: ServiceNow credentials stored as secure application settings
- **Network Security**: Function runs in Azure's secure environment
- **Data Privacy**: Minimal PII exposure in logs and ServiceNow incidents

## Performance & Scaling

- **Timer Schedule**: Runs every 5 minutes by default (configurable)
- **Event Batching**: Processes up to 100 events per execution
- **Concurrent Processing**: Handles up to 10 concurrent ServiceNow API calls
- **Timeout Protection**: 5-minute execution timeout with retry logic

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Check the troubleshooting section above
- Review existing issues in the repository
- Create a new issue with detailed information about your problem
- Include relevant logs and configuration details

## Roadmap

- [ ] Support for additional event types (Application, System logs)
- [ ] Email notification capabilities
- [ ] Dashboard for monitoring alert trends
- [ ] Advanced correlation rules
- [ ] Integration with Azure Sentinel
- [ ] Support for multiple ServiceNow instances