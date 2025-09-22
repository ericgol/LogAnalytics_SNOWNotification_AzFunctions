# Quick Start Guide - Log Analytics Agent Deployment

Deploy Azure Monitor Agent to your domain controllers in 5 minutes.

## Prerequisites Check

✅ Azure PowerShell installed: `Install-Module -Name Az`  
✅ Azure subscription with Contributor access  
✅ Existing domain controller VMs in Azure  

## 1. Configure Parameters

Edit `parameters/dev.parameters.json` (or `main.parameters.json` for production):

```json
{
  "parameters": {
    "domainControllers": {
      "value": ["YOUR-DC-01", "YOUR-DC-02"]
    },
    "domainControllerResourceGroup": {
      "value": "your-dc-resource-group"
    }
  }
}
```

## 2. Deploy

```powershell
# Navigate to deployment folder
cd deployment/log-analytics-agent

# Deploy to development
.\scripts\Deploy-LogAnalyticsAgent.ps1 `
  -Environment dev `
  -ResourceGroupName "rg-loganalytics-dev" `
  -DomainControllerResourceGroup "your-dc-resource-group" `
  -SubscriptionId "your-subscription-id"

# For production, add -Force to skip confirmations
```

## 3. Verify

Check data collection in 5-10 minutes:

```kql
SecurityEvent
| where Computer contains "DC"
| where TimeGenerated > ago(1h)
| take 10
```

## 4. Get Workspace ID

From deployment output, copy the `logAnalyticsWorkspaceId` for your Azure Functions configuration.

## Next Steps

1. Configure your Azure Functions with the workspace ID
2. Test the ServiceNow integration
3. Review the full [README.md](README.md) for advanced configuration

## Troubleshooting

- **No data after 10 minutes**: Check agent extensions with `Get-AzVMExtension`
- **Deployment fails**: Verify permissions and resource group names
- **Need help**: See [README.md](README.md#troubleshooting) for detailed troubleshooting