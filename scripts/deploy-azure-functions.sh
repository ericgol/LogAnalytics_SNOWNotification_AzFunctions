#!/bin/bash

# Deploy Log Analytics ServiceNow Notification Azure Functions
# This script deploys the function app and configures environment variables

set -e

# Configuration
RESOURCE_GROUP_NAME="${AZURE_RESOURCE_GROUP:-loganalytics-snow-rg}"
FUNCTION_APP_NAME="${AZURE_FUNCTION_APP_NAME:-loganalytics-snow-func}"
STORAGE_ACCOUNT_NAME="${AZURE_STORAGE_ACCOUNT:-loganalyticssnow$(date +%s)}"
LOCATION="${AZURE_LOCATION:-eastus}"
PYTHON_VERSION="3.9"

echo "Deploying Log Analytics ServiceNow Notification System..."
echo "Resource Group: $RESOURCE_GROUP_NAME"
echo "Function App: $FUNCTION_APP_NAME"
echo "Storage Account: $STORAGE_ACCOUNT_NAME"
echo "Location: $LOCATION"

# Create resource group if it doesn't exist
echo "Creating resource group..."
az group create --name $RESOURCE_GROUP_NAME --location $LOCATION

# Create storage account
echo "Creating storage account..."
az storage account create \
  --name $STORAGE_ACCOUNT_NAME \
  --location $LOCATION \
  --resource-group $RESOURCE_GROUP_NAME \
  --sku Standard_LRS

# Create function app
echo "Creating function app..."
az functionapp create \
  --resource-group $RESOURCE_GROUP_NAME \
  --consumption-plan-location $LOCATION \
  --runtime python \
  --runtime-version $PYTHON_VERSION \
  --functions-version 4 \
  --name $FUNCTION_APP_NAME \
  --storage-account $STORAGE_ACCOUNT_NAME

# Configure application settings
echo "Configuring application settings..."

# Log Analytics settings
if [ ! -z "$LOG_ANALYTICS_WORKSPACE_ID" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings LOG_ANALYTICS_WORKSPACE_ID=$LOG_ANALYTICS_WORKSPACE_ID
fi

if [ ! -z "$QUERY_TIMESPAN_MINUTES" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings QUERY_TIMESPAN_MINUTES=$QUERY_TIMESPAN_MINUTES
fi

# ServiceNow settings
if [ ! -z "$SERVICENOW_INSTANCE_URL" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings SERVICENOW_INSTANCE_URL=$SERVICENOW_INSTANCE_URL
fi

if [ ! -z "$SERVICENOW_USERNAME" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings SERVICENOW_USERNAME=$SERVICENOW_USERNAME
fi

if [ ! -z "$SERVICENOW_PASSWORD" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings SERVICENOW_PASSWORD=$SERVICENOW_PASSWORD
fi

if [ ! -z "$SERVICENOW_ASSIGNMENT_GROUP" ]; then
  az functionapp config appsettings set --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME \
    --settings SERVICENOW_ASSIGNMENT_GROUP=$SERVICENOW_ASSIGNMENT_GROUP
fi

# Enable managed identity for the function app
echo "Enabling managed identity..."
az functionapp identity assign --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME

# Get the managed identity principal ID
PRINCIPAL_ID=$(az functionapp identity show --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP_NAME --query principalId -o tsv)
echo "Managed Identity Principal ID: $PRINCIPAL_ID"

# Deploy the function code
echo "Deploying function code..."
func azure functionapp publish $FUNCTION_APP_NAME --python

echo "Deployment completed successfully!"
echo "Function App URL: https://$FUNCTION_APP_NAME.azurewebsites.net"
echo ""
echo "Next steps:"
echo "1. Configure Log Analytics workspace permissions for the managed identity"
echo "2. Test the function with a manual trigger"
echo "3. Monitor the function logs in Azure Application Insights"
echo ""
echo "To assign Log Analytics Reader permissions to the managed identity:"
echo "az role assignment create --assignee $PRINCIPAL_ID --role 'Log Analytics Reader' --scope '/subscriptions/YOUR_SUBSCRIPTION_ID/resourceGroups/YOUR_LOG_ANALYTICS_RG/providers/Microsoft.OperationalInsights/workspaces/YOUR_WORKSPACE_NAME'"