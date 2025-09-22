# Log Analytics Agent Deployment for Domain Controllers

This project provides Infrastructure-as-Code (IaC) templates and scripts to deploy Azure Log Analytics workspace and Azure Monitor Agent to existing domain controllers for security event monitoring.

## Overview

This deployment solution:
- Creates a Log Analytics workspace optimized for domain controller security events
- Configures Data Collection Rules for comprehensive event collection
- Installs Azure Monitor Agent on existing domain controllers
- Sets up data collection associations and security event filtering
- Provides monitoring and alerting for critical security events

## Architecture

```
Domain Controllers → Azure Monitor Agent → Data Collection Rules → Log Analytics Workspace
                                                                           ↓
                                          Azure Functions ← KQL Queries ← SecurityEvent Table
                                                   ↓
                                            ServiceNow Integration
```

## Prerequisites

### Azure Requirements
- Azure subscription with Contributor access
- Existing domain controller VMs in Azure
- Azure PowerShell module (Az) installed
- Bicep CLI installed (optional, but recommended)

### PowerShell Requirements
- PowerShell 5.1 or later
- Azure PowerShell module: `Install-Module -Name Az -Scope CurrentUser`

### Permissions
- **Subscription Level**: Reader access to discover resources
- **Log Analytics Resource Group**: Contributor access to create workspace
- **Domain Controller Resource Group**: Contributor access to install extensions

## Project Structure

```
deployment/log-analytics-agent/
├── bicep/
│   ├── main.bicep                          # Main deployment template
│   └── modules/
│       ├── log-analytics-workspace.bicep   # Log Analytics workspace module
│       ├── data-collection-rule.bicep      # Data Collection Rules module
│       └── azure-monitor-agent.bicep       # Azure Monitor Agent module
├── parameters/
│   ├── main.parameters.json               # Production parameters
│   └── dev.parameters.json                # Development parameters
├── scripts/
│   └── Deploy-LogAnalyticsAgent.ps1       # PowerShell deployment script
└── README.md                              # This documentation
```

## Configuration

### Parameters File

The deployment uses parameter files to configure environment-specific settings. Update the appropriate parameters file:

**Production** (`parameters/main.parameters.json`):
```json
{
  "workspaceName": { "value": "dc-monitoring-loganalytics" },
  "location": { "value": "East US" },
  "domainControllers": { "value": ["DC01-PROD", "DC02-PROD"] },
  "domainControllerResourceGroup": { "value": "rg-domain-controllers-prod" }
}
```

**Development** (`parameters/dev.parameters.json`):
```json
{
  "workspaceName": { "value": "dc-monitoring-dev-loganalytics" },
  "domainControllers": { "value": ["DC01-DEV"] },
  "domainControllerResourceGroup": { "value": "rg-domain-controllers-dev" }
}
```

### Key Configuration Options

| Parameter | Description | Default | Required |
|-----------|-------------|---------|----------|
| `workspaceName` | Log Analytics workspace name | - | Yes |
| `location` | Azure region for deployment | Resource Group location | No |
| `workspaceSku` | Pricing tier for Log Analytics | PerGB2018 | No |
| `retentionInDays` | Data retention period | 90 | No |
| `domainControllers` | Array of DC VM names | - | Yes |
| `domainControllerResourceGroup` | DC resource group name | - | Yes |

## Deployment

### Quick Start

1. **Clone the repository and navigate to the deployment folder:**
   ```bash
   cd deployment/log-analytics-agent
   ```

2. **Update parameters file:**
   ```bash
   # Edit parameters/dev.parameters.json or parameters/main.parameters.json
   # Update domain controller names and resource groups
   ```

3. **Run deployment script:**
   ```powershell
   # Development environment
   .\scripts\Deploy-LogAnalyticsAgent.ps1 -Environment dev -ResourceGroupName "rg-loganalytics-dev" -DomainControllerResourceGroup "rg-dc-dev" -SubscriptionId "your-subscription-id"
   
   # Production environment
   .\scripts\Deploy-LogAnalyticsAgent.ps1 -Environment prod -ResourceGroupName "rg-loganalytics-prod" -DomainControllerResourceGroup "rg-dc-prod" -SubscriptionId "your-subscription-id" -Force
   ```

### Manual Deployment

If you prefer to deploy using Azure CLI or Bicep directly:

```bash
# Deploy using Bicep CLI
az deployment group create \
  --resource-group "rg-loganalytics-dev" \
  --template-file bicep/main.bicep \
  --parameters @parameters/dev.parameters.json

# Deploy using Azure CLI with ARM template
az bicep build --file bicep/main.bicep
az deployment group create \
  --resource-group "rg-loganalytics-dev" \
  --template-file bicep/main.json \
  --parameters @parameters/dev.parameters.json
```

### Validation Mode

Test your deployment without making changes:

```powershell
.\scripts\Deploy-LogAnalyticsAgent.ps1 -Environment dev -ResourceGroupName "rg-loganalytics-dev" -DomainControllerResourceGroup "rg-dc-dev" -SubscriptionId "your-subscription-id" -WhatIf
```

## Monitored Events

The solution is configured to collect these critical domain controller events:

### Security Events (Security Log)
| Event ID | Description | Severity | Category |
|----------|-------------|----------|----------|
| 1102 | Audit log was cleared | Critical | Security Audit |
| 4719 | System audit policy was changed | Critical | Security Audit |
| 4625 | Failed logon attempts | High | Authentication |
| 4771 | Kerberos pre-authentication failed | High | Authentication |
| 4648 | Logon with explicit credentials | Medium | Authentication |
| 4776 | Domain controller credential validation | Medium | Authentication |
| 4720 | User account was created | Medium | Account Management |
| 4724 | Password reset attempt | Medium | Account Management |
| 4738 | User account was changed | Low | Account Management |
| 4781 | Account name was changed | Low | Account Management |

### System Events (System Log)
- System startup/shutdown events
- Event log service status
- Unexpected shutdowns

### Directory Service Events
- Account lockout/unlock events
- Replication failures
- LDAP connection issues

### Performance Counters
- NTDS performance metrics
- LDAP statistics
- Kerberos authentication counters

## Data Collection Rules

The deployment creates advanced Data Collection Rules (DCR) that:

- **Filter at source**: Only domain controllers are monitored
- **Transform data**: Events are categorized and enriched
- **Optimize performance**: Reduces unnecessary data ingestion
- **Provide flexibility**: Easy to extend with new event types

### Custom KQL Transformations

Events are enriched with:
```kql
| extend EventCategory = case(
    EventID in (1102, 4719), "Critical-Security-Audit",
    EventID in (4625, 4771), "High-Authentication-Failure", 
    EventID in (4648, 4776), "Medium-Authentication",
    "Other-Security"
)
| extend EventSeverity = case(
    EventID in (1102, 4719), "Critical",
    EventID in (4625, 4771), "High", 
    "Low"
)
```

## Post-Deployment Verification

### 1. Verify Agent Installation
Check that Azure Monitor Agent is installed on domain controllers:

```powershell
# List extensions on a domain controller
Get-AzVMExtension -ResourceGroupName "rg-dc-prod" -VMName "DC01-PROD"
```

### 2. Verify Data Collection
Test data ingestion in Log Analytics:

```kql
// Check for recent security events
SecurityEvent
| where Computer contains "DC"
| where TimeGenerated > ago(1h)
| take 10
```

### 3. Verify Data Collection Rule Association
```kql
// Check DCR associations
InsightsMetrics
| where Namespace == "DataCollectionRule"
| where Computer contains "DC"
| summarize by Computer, Name
```

## Troubleshooting

### Common Issues

#### 1. No Data in Log Analytics
**Symptoms**: No events appearing in SecurityEvent table
**Solutions**:
- Verify Azure Monitor Agent extension is installed and running
- Check Data Collection Rule associations
- Ensure domain controllers have system-assigned managed identity
- Verify network connectivity from VMs to Azure Monitor endpoints

#### 2. Agent Installation Failed
**Symptoms**: Extension installation fails or shows failed state
**Solutions**:
- Check VM is running and accessible
- Verify sufficient permissions on domain controller resource group
- Review extension logs on the VM
- Ensure VM has outbound internet connectivity

#### 3. Permission Issues
**Symptoms**: Deployment fails with access denied errors
**Solutions**:
- Verify Contributor role on target resource groups
- Check Azure subscription permissions
- Ensure proper PowerShell execution policy

### Diagnostic Commands

```powershell
# Check agent status on VM
Get-AzVMExtension -ResourceGroupName "rg-dc-prod" -VMName "DC01-PROD" | Where-Object {$_.ExtensionType -eq "AzureMonitorWindowsAgent"}

# Validate Log Analytics workspace
Get-AzOperationalInsightsWorkspace -ResourceGroupName "rg-loganalytics-prod"

# Check Data Collection Rule
Get-AzDataCollectionRule -ResourceGroupName "rg-loganalytics-prod"
```

### Logs and Monitoring

Monitor deployment and agent status through:
- **Azure Activity Log**: Deployment progress and errors
- **VM Extension Logs**: Agent installation status
- **Log Analytics Workspace**: Data ingestion metrics
- **Azure Monitor**: Overall health and performance

## Integration with Azure Functions

After successful deployment, integrate with your Azure Functions application:

1. **Update Function App Settings:**
   ```bash
   # Get workspace ID from deployment output
   az functionapp config appsettings set \
     --name "your-function-app" \
     --resource-group "your-function-rg" \
     --settings LOG_ANALYTICS_WORKSPACE_ID="your-workspace-id"
   ```

2. **Test KQL Queries:**
   Use the same queries from your Azure Function in the Log Analytics workspace to verify data collection.

3. **Configure Permissions:**
   Grant your Azure Function's managed identity Log Analytics Reader permissions on the workspace.

## Cost Optimization

### Data Ingestion Costs
- Monitor daily ingestion volume in the Log Analytics workspace
- Use the Data Collection Rule transforms to filter unnecessary events
- Consider shorter retention periods for development environments

### Compute Costs
- Azure Monitor Agent has minimal resource overhead
- No additional compute costs for the agent itself
- Log Analytics workspace charges based on data ingestion and retention

### Cost Monitoring Queries
```kql
// Daily ingestion by table
Usage
| where TimeGenerated > ago(30d)
| where IsBillable == true
| summarize DataGB = sum(Quantity) / 1000 by bin(TimeGenerated, 1d), DataType
| order by TimeGenerated desc

// Top computers by data volume
Usage
| where TimeGenerated > ago(7d)
| where IsBillable == true
| summarize DataGB = sum(Quantity) / 1000 by Computer
| order by DataGB desc
```

## Maintenance

### Regular Tasks
- Review and update Data Collection Rules as security requirements evolve
- Monitor agent health and update versions as needed
- Review Log Analytics workspace retention settings
- Monitor costs and optimize data collection rules

### Updating the Solution
To update domain controllers or add new ones:

1. Update the appropriate parameters file
2. Re-run the deployment script
3. Verify new agents are installed and collecting data

### Extending Event Collection
To add new event types:

1. Update `data-collection-rule.bicep` with new XPath queries
2. Update KQL transforms to categorize new events
3. Redeploy the solution

## Security Considerations

### Permissions
- Uses system-assigned managed identities for authentication
- Minimal permissions granted (Log Analytics contributor for data ingestion)
- No stored credentials or secrets in templates

### Network Security
- Agent communicates over HTTPS with Azure Monitor endpoints
- No inbound network requirements
- Outbound connectivity required to specific Azure endpoints

### Data Security
- Data encrypted in transit and at rest
- Access controlled through Azure RBAC
- Audit trail maintained for all configuration changes

## Support

For issues with this deployment:

1. **Check Azure Activity Log**: Review deployment operations for errors
2. **Review VM Extension Status**: Check agent installation logs
3. **Validate Permissions**: Ensure proper RBAC assignments
4. **Test Connectivity**: Verify network access to Azure Monitor endpoints
5. **Review Documentation**: Check Azure Monitor Agent documentation

For Azure Functions integration issues, refer to the main project's WARP.md file.

## Contributing

When modifying this deployment solution:

1. Test changes in development environment first
2. Update parameter files and documentation
3. Validate Bicep templates with `az bicep build`
4. Test deployment scripts with `-WhatIf` parameter
5. Update this README with any new features or requirements