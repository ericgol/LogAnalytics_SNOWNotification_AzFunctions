#Requires -Version 5.1
#Requires -Modules Az

<#
.SYNOPSIS
    Deploy Log Analytics workspace and Azure Monitor Agent to existing domain controllers

.DESCRIPTION
    This script deploys the complete Log Analytics monitoring solution for domain controllers:
    - Creates Log Analytics workspace with security event collection
    - Creates Data Collection Rules for domain controller events
    - Installs Azure Monitor Agent on specified domain controllers
    - Configures data collection associations

.PARAMETER Environment
    Environment to deploy (dev, prod). Determines which parameter file to use.

.PARAMETER ResourceGroupName
    Name of the resource group for Log Analytics workspace

.PARAMETER DomainControllerResourceGroup
    Name of the resource group containing domain controllers

.PARAMETER SubscriptionId
    Azure subscription ID to deploy to

.PARAMETER Location
    Azure region for deployment

.PARAMETER DomainControllers
    Array of domain controller VM names to configure

.PARAMETER WhatIf
    Show what would be deployed without actually deploying

.PARAMETER Force
    Skip confirmation prompts

.EXAMPLE
    .\Deploy-LogAnalyticsAgent.ps1 -Environment dev -ResourceGroupName "rg-loganalytics-dev" -DomainControllerResourceGroup "rg-dc-dev" -SubscriptionId "12345678-1234-1234-1234-123456789012"

.EXAMPLE
    .\Deploy-LogAnalyticsAgent.ps1 -Environment prod -ResourceGroupName "rg-loganalytics-prod" -DomainControllerResourceGroup "rg-dc-prod" -SubscriptionId "12345678-1234-1234-1234-123456789012" -Force
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dev', 'prod')]
    [string]$Environment,

    [Parameter(Mandatory = $true)]
    [string]$ResourceGroupName,

    [Parameter(Mandatory = $true)]
    [string]$DomainControllerResourceGroup,

    [Parameter(Mandatory = $true)]
    [string]$SubscriptionId,

    [Parameter(Mandatory = $false)]
    [string]$Location = "East US",

    [Parameter(Mandatory = $false)]
    [string[]]$DomainControllers = @(),

    [Parameter(Mandatory = $false)]
    [switch]$WhatIf,

    [Parameter(Mandatory = $false)]
    [switch]$Force
)

# Set error action preference
$ErrorActionPreference = 'Stop'

# Script variables
$ScriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition
$RootPath = Split-Path -Parent $ScriptPath
$BicepPath = Join-Path $RootPath "bicep"
$ParametersPath = Join-Path $RootPath "parameters"
$MainTemplate = Join-Path $BicepPath "main.bicep"
$ParametersFile = Join-Path $ParametersPath "$Environment.parameters.json"

# Functions
function Write-Status {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Message,
        
        [Parameter(Mandatory = $false)]
        [ValidateSet('Info', 'Warning', 'Error', 'Success')]
        [string]$Type = 'Info'
    )
    
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $color = switch ($Type) {
        'Info' { 'White' }
        'Warning' { 'Yellow' }
        'Error' { 'Red' }
        'Success' { 'Green' }
    }
    
    Write-Host "[$timestamp] [$Type] $Message" -ForegroundColor $color
}

function Test-Prerequisites {
    Write-Status "Checking prerequisites..." -Type Info
    
    # Check if Azure PowerShell module is installed
    if (-not (Get-Module -ListAvailable -Name Az)) {
        throw "Azure PowerShell module (Az) is not installed. Install with: Install-Module -Name Az"
    }
    
    # Check if Bicep template exists
    if (-not (Test-Path $MainTemplate)) {
        throw "Main Bicep template not found at: $MainTemplate"
    }
    
    # Check if parameters file exists
    if (-not (Test-Path $ParametersFile)) {
        throw "Parameters file not found at: $ParametersFile"
    }
    
    Write-Status "Prerequisites check passed" -Type Success
}

function Connect-ToAzure {
    Write-Status "Connecting to Azure..." -Type Info
    
    # Check if already connected
    $context = Get-AzContext
    if (-not $context -or $context.Subscription.Id -ne $SubscriptionId) {
        Connect-AzAccount -SubscriptionId $SubscriptionId
    }
    
    # Set subscription context
    Set-AzContext -SubscriptionId $SubscriptionId | Out-Null
    
    $subscription = Get-AzSubscription -SubscriptionId $SubscriptionId
    Write-Status "Connected to subscription: $($subscription.Name)" -Type Success
}

function Test-ResourceGroups {
    Write-Status "Validating resource groups..." -Type Info
    
    # Check Log Analytics resource group
    $laRg = Get-AzResourceGroup -Name $ResourceGroupName -ErrorAction SilentlyContinue
    if (-not $laRg) {
        Write-Status "Creating resource group: $ResourceGroupName" -Type Info
        New-AzResourceGroup -Name $ResourceGroupName -Location $Location | Out-Null
        Write-Status "Created resource group: $ResourceGroupName" -Type Success
    } else {
        Write-Status "Resource group exists: $ResourceGroupName" -Type Info
    }
    
    # Check domain controller resource group
    $dcRg = Get-AzResourceGroup -Name $DomainControllerResourceGroup -ErrorAction SilentlyContinue
    if (-not $dcRg) {
        throw "Domain controller resource group not found: $DomainControllerResourceGroup"
    }
    
    Write-Status "Resource group validation completed" -Type Success
}

function Get-DomainControllerVMs {
    if ($DomainControllers.Count -eq 0) {
        Write-Status "Discovering domain controllers in resource group: $DomainControllerResourceGroup" -Type Info
        
        $vms = Get-AzVM -ResourceGroupName $DomainControllerResourceGroup | Where-Object {
            $_.Name -like "*DC*" -or $_.Name -like "*DomainController*" -or $_.Name -like "*dc*"
        }
        
        if ($vms.Count -eq 0) {
            throw "No domain controllers found in resource group: $DomainControllerResourceGroup"
        }
        
        $DomainControllers = $vms | ForEach-Object { $_.Name }
        Write-Status "Found domain controllers: $($DomainControllers -join ', ')" -Type Info
    }
    
    return $DomainControllers
}

function Deploy-LogAnalyticsSolution {
    param(
        [string[]]$DomainControllerNames
    )
    
    Write-Status "Starting deployment of Log Analytics solution..." -Type Info
    
    # Load parameters file and update domain controllers
    $parameters = Get-Content $ParametersFile | ConvertFrom-Json
    $parameters.parameters.domainControllers.value = $DomainControllerNames
    $parameters.parameters.domainControllerResourceGroup.value = $DomainControllerResourceGroup
    
    # Save updated parameters to temp file
    $tempParametersFile = Join-Path $env:TEMP "temp-parameters-$(Get-Date -Format 'yyyyMMddHHmmss').json"
    $parameters | ConvertTo-Json -Depth 10 | Set-Content $tempParametersFile
    
    try {
        $deploymentName = "loganalytics-dc-deployment-$(Get-Date -Format 'yyyyMMddHHmmss')"
        
        if ($WhatIf) {
            Write-Status "Running deployment validation..." -Type Info
            $result = Test-AzResourceGroupDeployment -ResourceGroupName $ResourceGroupName -TemplateFile $MainTemplate -TemplateParameterFile $tempParametersFile
            
            if ($result.Count -eq 0) {
                Write-Status "Deployment validation passed" -Type Success
            } else {
                Write-Status "Deployment validation failed:" -Type Error
                $result | ForEach-Object { Write-Status $_.Message -Type Error }
                throw "Deployment validation failed"
            }
        } else {
            Write-Status "Starting Azure deployment: $deploymentName" -Type Info
            
            $deployment = New-AzResourceGroupDeployment `
                -Name $deploymentName `
                -ResourceGroupName $ResourceGroupName `
                -TemplateFile $MainTemplate `
                -TemplateParameterFile $tempParametersFile `
                -Verbose
            
            if ($deployment.ProvisioningState -eq 'Succeeded') {
                Write-Status "Deployment completed successfully" -Type Success
                
                # Display outputs
                Write-Status "Deployment outputs:" -Type Info
                $deployment.Outputs.Keys | ForEach-Object {
                    $key = $_
                    $value = $deployment.Outputs[$key].Value
                    Write-Status "  $key`: $value" -Type Info
                }
                
                return $deployment.Outputs
            } else {
                throw "Deployment failed with state: $($deployment.ProvisioningState)"
            }
        }
    }
    finally {
        # Clean up temp file
        if (Test-Path $tempParametersFile) {
            Remove-Item $tempParametersFile -Force
        }
    }
}

function Test-AgentDeployment {
    param(
        [string[]]$DomainControllerNames
    )
    
    Write-Status "Verifying Azure Monitor Agent deployment..." -Type Info
    
    foreach ($dcName in $DomainControllerNames) {
        $vm = Get-AzVM -ResourceGroupName $DomainControllerResourceGroup -Name $dcName
        $extensions = Get-AzVMExtension -ResourceGroupName $DomainControllerResourceGroup -VMName $dcName
        
        $amaExtension = $extensions | Where-Object { $_.ExtensionType -eq 'AzureMonitorWindowsAgent' }
        
        if ($amaExtension -and $amaExtension.ProvisioningState -eq 'Succeeded') {
            Write-Status "Azure Monitor Agent successfully deployed on: $dcName" -Type Success
        } else {
            Write-Status "Azure Monitor Agent deployment failed on: $dcName" -Type Warning
        }
    }
}

# Main execution
try {
    Write-Status "Starting Log Analytics Agent deployment for environment: $Environment" -Type Info
    
    # Run prerequisites check
    Test-Prerequisites
    
    # Connect to Azure
    Connect-ToAzure
    
    # Validate resource groups
    Test-ResourceGroups
    
    # Get domain controller VMs
    $domainControllerNames = Get-DomainControllerVMs
    
    # Confirm deployment
    if (-not $Force -and -not $WhatIf) {
        Write-Status "About to deploy Log Analytics solution with the following configuration:" -Type Warning
        Write-Status "  Environment: $Environment" -Type Info
        Write-Status "  Log Analytics Resource Group: $ResourceGroupName" -Type Info
        Write-Status "  Domain Controller Resource Group: $DomainControllerResourceGroup" -Type Info
        Write-Status "  Domain Controllers: $($domainControllerNames -join ', ')" -Type Info
        Write-Status "  Location: $Location" -Type Info
        
        $confirmation = Read-Host "Do you want to continue? (yes/no)"
        if ($confirmation -ne 'yes') {
            Write-Status "Deployment cancelled by user" -Type Warning
            exit 0
        }
    }
    
    # Deploy the solution
    $deploymentOutputs = Deploy-LogAnalyticsSolution -DomainControllerNames $domainControllerNames
    
    if (-not $WhatIf) {
        # Test agent deployment
        Start-Sleep -Seconds 30  # Wait for extensions to be deployed
        Test-AgentDeployment -DomainControllerNames $domainControllerNames
        
        Write-Status "Deployment completed successfully!" -Type Success
        Write-Status "Next steps:" -Type Info
        Write-Status "1. Verify data collection in Log Analytics workspace" -Type Info
        Write-Status "2. Test KQL queries for security events" -Type Info
        Write-Status "3. Configure Azure Function with the workspace ID" -Type Info
        
        if ($deploymentOutputs -and $deploymentOutputs.logAnalyticsWorkspaceId) {
            Write-Status "Log Analytics Workspace ID: $($deploymentOutputs.logAnalyticsWorkspaceId.Value)" -Type Info
        }
    }
}
catch {
    Write-Status "Deployment failed: $($_.Exception.Message)" -Type Error
    throw
}