@description('Main deployment template for Log Analytics workspace and domain controller monitoring')

targetScope = 'resourceGroup'

// Parameters
@description('Name of the Log Analytics workspace')
param workspaceName string

@description('Location for all resources')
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
param workspaceSku string = 'PerGB2018'

@description('Data retention in days')
@minValue(30)
@maxValue(730)
param retentionInDays int = 90

@description('Data Collection Rule name')
param dataCollectionRuleName string

@description('Domain controller computer names to monitor')
param domainControllers array

@description('Resource group containing the domain controllers')
param domainControllerResourceGroup string

@description('Tags to apply to all resources')
param tags object = {}

// Variables
var logAnalyticsWorkspaceName = '${workspaceName}-${uniqueString(resourceGroup().id)}'

// Deploy Log Analytics Workspace
module logAnalyticsWorkspace 'modules/log-analytics-workspace.bicep' = {
  name: 'deploy-log-analytics-workspace'
  params: {
    workspaceName: logAnalyticsWorkspaceName
    location: location
    sku: workspaceSku
    retentionInDays: retentionInDays
    tags: tags
  }
}

// Deploy Data Collection Rule for Security Events
module dataCollectionRule 'modules/data-collection-rule.bicep' = {
  name: 'deploy-data-collection-rule'
  params: {
    dataCollectionRuleName: dataCollectionRuleName
    location: location
    workspaceResourceId: logAnalyticsWorkspace.outputs.workspaceId
    tags: tags
  }
  dependsOn: [
    logAnalyticsWorkspace
  ]
}

// Deploy Azure Monitor Agent to Domain Controllers
module azureMonitorAgentExtensions 'modules/azure-monitor-agent.bicep' = [for (dc, index) in domainControllers: {
  name: 'deploy-ama-${dc}'
  scope: resourceGroup(domainControllerResourceGroup)
  params: {
    vmName: dc
    location: location
    dataCollectionRuleId: dataCollectionRule.outputs.dataCollectionRuleId
    tags: tags
  }
  dependsOn: [
    dataCollectionRule
  ]
}]

// Outputs
@description('Log Analytics workspace ID')
output logAnalyticsWorkspaceId string = logAnalyticsWorkspace.outputs.workspaceId

@description('Log Analytics workspace name')
output logAnalyticsWorkspaceName string = logAnalyticsWorkspace.outputs.workspaceName

@description('Data Collection Rule ID')
output dataCollectionRuleId string = dataCollectionRule.outputs.dataCollectionRuleId

@description('Data Collection Rule name')
output dataCollectionRuleName string = dataCollectionRule.outputs.dataCollectionRuleName

@description('Deployed domain controllers')
output domainControllers array = domainControllers