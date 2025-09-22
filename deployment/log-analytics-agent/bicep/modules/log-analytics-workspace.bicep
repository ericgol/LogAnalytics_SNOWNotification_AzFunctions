@description('Bicep module for Log Analytics workspace optimized for domain controller monitoring')

// Parameters
@description('Name of the Log Analytics workspace')
param workspaceName string

@description('Location for the workspace')
param location string = resourceGroup().location

@description('Log Analytics workspace pricing tier')
@allowed([
  'PerGB2018'
  'PerNode'
  'Premium'
  'Standard'
  'Standalone'
  'Unlimited'
  'CapacityReservation'
])
param sku string = 'PerGB2018'

@description('Data retention in days')
@minValue(30)
@maxValue(730)
param retentionInDays int = 90

@description('Tags to apply to resources')
param tags object = {}

// Log Analytics Workspace
resource logAnalyticsWorkspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: workspaceName
  location: location
  tags: tags
  properties: {
    sku: {
      name: sku
    }
    retentionInDays: retentionInDays
    features: {
      enableLogAccessUsingOnlyResourcePermissions: true
      disableLocalAuth: false
    }
    workspaceCapping: {
      dailyQuotaGb: -1  // No daily quota limit
    }
    publicNetworkAccessForIngestion: 'Enabled'
    publicNetworkAccessForQuery: 'Enabled'
  }
}

// Security Events solution for the workspace
resource securityEventsSolution 'Microsoft.OperationsManagement/solutions@2015-11-01-preview' = {
  name: 'Security(${workspaceName})'
  location: location
  tags: tags
  plan: {
    name: 'Security(${workspaceName})'
    publisher: 'Microsoft'
    product: 'OMSGallery/Security'
    promotionCode: ''
  }
  properties: {
    workspaceResourceId: logAnalyticsWorkspace.id
  }
}

// WindowsEventLogs solution for advanced event collection
resource windowsEventLogsSolution 'Microsoft.OperationsManagement/solutions@2015-11-01-preview' = {
  name: 'WindowsEventLogs(${workspaceName})'
  location: location
  tags: tags
  plan: {
    name: 'WindowsEventLogs(${workspaceName})'
    publisher: 'Microsoft'
    product: 'OMSGallery/WindowsEventLogs'
    promotionCode: ''
  }
  properties: {
    workspaceResourceId: logAnalyticsWorkspace.id
  }
}

// Configure saved searches for domain controller monitoring
resource domainControllerSearches 'Microsoft.OperationalInsights/workspaces/savedSearches@2020-08-01' = {
  parent: logAnalyticsWorkspace
  name: 'DomainControllerSecurityEvents'
  properties: {
    category: 'Domain Controller Monitoring'
    displayName: 'Domain Controller Security Events'
    query: '''
SecurityEvent
| where Computer contains "DC" or Computer contains "DomainController"
| where EventID in (4625, 4648, 4771, 4776, 1102, 4719, 4720, 4724, 4738, 4781)
| extend Severity = case(
    EventID in (1102, 4719), "critical",
    EventID in (4625, 4771), "high", 
    EventID in (4648, 4776), "medium",
    "low"
)
| extend AlertCategory = case(
    EventID in (1102, 4719), "security-audit",
    EventID in (4625, 4771, 4648), "authentication",
    EventID in (4720, 4724, 4738, 4781), "account-management",
    "security-general"
)
    '''
    version: 2
  }
}

// Alert rule for critical security events
resource criticalSecurityAlert 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: '${workspaceName}-critical-security-events'
  location: location
  tags: tags
  properties: {
    displayName: 'Domain Controller Critical Security Events'
    description: 'Alert for critical security events on domain controllers (Event IDs 1102, 4719)'
    severity: 0  // Critical
    enabled: true
    evaluationFrequency: 'PT5M'  // Every 5 minutes
    windowSize: 'PT5M'  // 5 minute window
    criteria: {
      allOf: [
        {
          query: '''
SecurityEvent
| where Computer contains "DC" or Computer contains "DomainController"
| where EventID in (1102, 4719)
| summarize count() by Computer, EventID
          '''
          timeAggregation: 'Count'
          threshold: 1
          operator: 'GreaterThanOrEqual'
          failingPeriods: {
            numberOfEvaluationPeriods: 1
            minFailingPeriodsToAlert: 1
          }
        }
      ]
    }
    scopes: [
      logAnalyticsWorkspace.id
    ]
    targetResourceTypes: [
      'Microsoft.OperationalInsights/workspaces'
    ]
  }
}

// Outputs
@description('Log Analytics workspace resource ID')
output workspaceId string = logAnalyticsWorkspace.id

@description('Log Analytics workspace name')
output workspaceName string = logAnalyticsWorkspace.name

@description('Log Analytics workspace customer ID')
output workspaceCustomerId string = logAnalyticsWorkspace.properties.customerId

@description('Log Analytics workspace location')
output workspaceLocation string = logAnalyticsWorkspace.location