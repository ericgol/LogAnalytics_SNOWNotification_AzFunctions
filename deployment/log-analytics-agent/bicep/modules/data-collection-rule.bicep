@description('Bicep module for Data Collection Rule optimized for domain controller security event collection')

// Parameters
@description('Name of the Data Collection Rule')
param dataCollectionRuleName string

@description('Location for the Data Collection Rule')
param location string = resourceGroup().location

@description('Log Analytics workspace resource ID')
param workspaceResourceId string

@description('Tags to apply to resources')
param tags object = {}

// Data Collection Rule for Domain Controller Security Events
resource dataCollectionRule 'Microsoft.Insights/dataCollectionRules@2023-03-11' = {
  name: dataCollectionRuleName
  location: location
  tags: tags
  properties: {
    description: 'Data Collection Rule for Domain Controller security events monitoring'
    dataSources: {
      windowsEventLogs: [
        {
          name: 'SecurityEvents'
          streams: [
            'Microsoft-SecurityEvent'
          ]
          xPathQueries: [
            // Critical Security Events - Audit Log Cleared
            'Security!*[System[(EventID=1102)]]'
            // Critical Security Events - Audit Policy Changed  
            'Security!*[System[(EventID=4719)]]'
            // Authentication Failures
            'Security!*[System[(EventID=4625)]]'
            // Logon with Explicit Credentials
            'Security!*[System[(EventID=4648)]]'
            // Kerberos Pre-authentication Failed
            'Security!*[System[(EventID=4771)]]'
            // Domain Controller Credential Validation
            'Security!*[System[(EventID=4776)]]'
            // Account Management Events
            'Security!*[System[(EventID=4720)]]'  // User account created
            'Security!*[System[(EventID=4724)]]'  // Password reset attempt
            'Security!*[System[(EventID=4738)]]'  // User account changed
            'Security!*[System[(EventID=4781)]]'  // Account name changed
          ]
        }
        {
          name: 'SystemEvents'
          streams: [
            'Microsoft-Event'
          ]
          xPathQueries: [
            // System startup/shutdown events
            'System!*[System[(EventID=1074)]]'  // System shutdown
            'System!*[System[(EventID=6005)]]'  // Event log service started
            'System!*[System[(EventID=6006)]]'  // Event log service stopped
            'System!*[System[(EventID=6008)]]'  // Unexpected shutdown
            'System!*[System[(EventID=6009)]]'  // System startup
          ]
        }
        {
          name: 'DirectoryServiceEvents'
          streams: [
            'Microsoft-Event'
          ]
          xPathQueries: [
            // Directory Service events
            'Directory Service!*[System[(EventID=1644)]]'  // Account lockout
            'Directory Service!*[System[(EventID=1645)]]'  // Account unlocked
            'Directory Service!*[System[(EventID=1946)]]'  // Replication link failure
            'Directory Service!*[System[(EventID=2889)]]'  // LDAP over SSL connection failure
          ]
        }
        {
          name: 'DNSServerEvents'
          streams: [
            'Microsoft-Event'
          ]
          xPathQueries: [
            // DNS Server security-related events
            'DNS Server!*[System[(EventID=150)]]'   // DNS server could not bind to socket
            'DNS Server!*[System[(EventID=4013)]]'  // DNS server unable to load zone
            'DNS Server!*[System[(EventID=4015)]]'  // DNS server received packet with bad signature
          ]
        }
      ]
      performanceCounters: [
        {
          name: 'DomainControllerPerformance'
          streams: [
            'Microsoft-Perf'
          ]
          samplingFrequencyInSeconds: 60
          counterSpecifiers: [
            '\\NTDS\\DRA Inbound Objects Applied/sec'
            '\\NTDS\\DRA Inbound Objects Filtered/sec'  
            '\\NTDS\\DRA Outbound Objects Filtered/sec'
            '\\NTDS\\LDAP Active Threads'
            '\\NTDS\\LDAP Bind Time'
            '\\NTDS\\LDAP Client Sessions'
            '\\NTDS\\LDAP Searches/sec'
            '\\NTDS\\LDAP Successful Binds/sec'
            '\\NTDS\\Kerberos Authentications/sec'
            '\\Security System-Wide Statistics\\Kerberos Authentications'
            '\\Security System-Wide Statistics\\NTLM Authentications'
            '\\Security System-Wide Statistics\\Digest Authentications'
          ]
        }
      ]
    }
    destinations: {
      logAnalytics: [
        {
          name: 'LogAnalyticsDestination'
          workspaceResourceId: workspaceResourceId
        }
      ]
    }
    dataFlows: [
      {
        streams: [
          'Microsoft-SecurityEvent'
        ]
        destinations: [
          'LogAnalyticsDestination'
        ]
        transformKql: '''
source
| where Computer contains "DC" or Computer contains "DomainController" or Computer contains "dc" or Computer contains "domaincontroller"
| extend EventCategory = case(
    EventID in (1102, 4719), "Critical-Security-Audit",
    EventID in (4625, 4771), "High-Authentication-Failure", 
    EventID in (4648, 4776), "Medium-Authentication",
    EventID in (4720, 4724, 4738, 4781), "Account-Management",
    "Other-Security"
)
| extend EventSeverity = case(
    EventID in (1102, 4719), "Critical",
    EventID in (4625, 4771), "High", 
    EventID in (4648, 4776), "Medium",
    "Low"
)
        '''
        outputStream: 'Microsoft-SecurityEvent'
      }
      {
        streams: [
          'Microsoft-Event'
        ]
        destinations: [
          'LogAnalyticsDestination'
        ]
        transformKql: '''
source
| where Computer contains "DC" or Computer contains "DomainController" or Computer contains "dc" or Computer contains "domaincontroller"
| extend EventCategory = case(
    EventID in (1074, 6005, 6006, 6008, 6009), "System-Lifecycle",
    EventID in (1644, 1645, 1946, 2889), "Directory-Service",
    EventID in (150, 4013, 4015), "DNS-Service",
    "Other-System"
)
        '''
        outputStream: 'Microsoft-Event'
      }
      {
        streams: [
          'Microsoft-Perf'
        ]
        destinations: [
          'LogAnalyticsDestination'
        ]
        outputStream: 'Microsoft-Perf'
      }
    ]
  }
}

// Outputs
@description('Data Collection Rule resource ID')
output dataCollectionRuleId string = dataCollectionRule.id

@description('Data Collection Rule name')
output dataCollectionRuleName string = dataCollectionRule.name

@description('Data Collection Rule location')
output dataCollectionRuleLocation string = dataCollectionRule.location