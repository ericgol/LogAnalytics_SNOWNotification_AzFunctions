@description('Bicep module for deploying Azure Monitor Agent to existing domain controllers')

// Parameters
@description('Name of the existing virtual machine (domain controller)')
param vmName string

@description('Location of the virtual machine')
param location string = resourceGroup().location

@description('Data Collection Rule resource ID to associate with the agent')
param dataCollectionRuleId string

@description('Tags to apply to resources')
param tags object = {}

// Reference to existing VM
resource vm 'Microsoft.Compute/virtualMachines@2023-09-01' existing = {
  name: vmName
}

// Azure Monitor Agent Extension for Windows
resource azureMonitorAgentExtension 'Microsoft.Compute/virtualMachines/extensions@2023-09-01' = {
  parent: vm
  name: 'AzureMonitorWindowsAgent'
  location: location
  tags: tags
  properties: {
    publisher: 'Microsoft.Azure.Monitor'
    type: 'AzureMonitorWindowsAgent'
    typeHandlerVersion: '1.22'
    autoUpgradeMinorVersion: true
    enableAutomaticUpgrade: true
    settings: {
      workspaceId: ''
      stopOnMultipleConnections: false
    }
    protectedSettings: {}
  }
}

// Associate Data Collection Rule with the VM
resource dataCollectionRuleAssociation 'Microsoft.Insights/dataCollectionRuleAssociations@2023-03-11' = {
  name: 'dcr-${vmName}-association'
  scope: vm
  properties: {
    description: 'Association of Data Collection Rule for ${vmName}'
    dataCollectionRuleId: dataCollectionRuleId
  }
  dependsOn: [
    azureMonitorAgentExtension
  ]
}

// System-assigned managed identity for the VM (required for Azure Monitor Agent)
resource vmManagedIdentity 'Microsoft.Compute/virtualMachines@2023-09-01' = {
  name: vmName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: vm.properties
}

// Outputs
@description('Azure Monitor Agent extension name')
output extensionName string = azureMonitorAgentExtension.name

@description('Data Collection Rule association name')
output dataCollectionRuleAssociationName string = dataCollectionRuleAssociation.name

@description('VM managed identity principal ID')
output vmManagedIdentityPrincipalId string = vmManagedIdentity.identity.principalId