"""
Log Analytics Query Handler

This module handles querying Azure Log Analytics for domain controller events
and transforms them into a standardized format for processing.
"""

import logging
import os
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json

from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient
from azure.core.exceptions import HttpResponseError


class LogAnalyticsQueryHandler:
    """Handles Log Analytics queries and event processing for domain controllers."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Initialize Azure credentials
        self.credential = DefaultAzureCredential()
        self.client = LogsQueryClient(self.credential)
        
        # Configuration from environment variables
        self.workspace_id = os.getenv('LOG_ANALYTICS_WORKSPACE_ID')
        self.query_timespan = int(os.getenv('QUERY_TIMESPAN_MINUTES', '5'))
        
        if not self.workspace_id:
            raise ValueError("LOG_ANALYTICS_WORKSPACE_ID environment variable is required")
    
    def query_domain_controller_events(self) -> List[Dict[str, Any]]:
        """
        Query Log Analytics for domain controller events that may require attention.
        
        Returns:
            List of events that match alert criteria
        """
        self.logger.info("Querying Log Analytics for domain controller events")
        
        try:
            # Define the KQL query for domain controller events
            kql_query = self._build_domain_controller_query()
            
            # Set timespan for the query (last N minutes)
            timespan = timedelta(minutes=self.query_timespan)
            
            # Execute the query
            response = self.client.query_workspace(
                workspace_id=self.workspace_id,
                query=kql_query,
                timespan=timespan
            )
            
            # Process results
            events = []
            if response.tables:
                for table in response.tables:
                    for row in table.rows:
                        event = self._row_to_dict(table.columns, row)
                        events.append(event)
            
            self.logger.info(f"Found {len(events)} domain controller events")
            return events
            
        except HttpResponseError as e:
            self.logger.error(f"HTTP error querying Log Analytics: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"Error querying Log Analytics: {str(e)}")
            raise
    
    def process_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a Log Analytics event into standardized alert format.
        
        Args:
            event: Raw event data from Log Analytics
            
        Returns:
            Standardized alert data for further processing
        """
        self.logger.info(f"Processing Log Analytics event: {event.get('TimeGenerated', 'unknown')}")
        
        try:
            # Extract standard alert fields from Log Analytics event
            alert = self._extract_alert_fields(event)
            
            # Validate required fields
            self._validate_alert(alert)
            
            # Enrich with additional metadata
            alert = self._enrich_alert(alert)
            
            self.logger.info(f"Successfully processed event: {alert['id']}")
            return alert
            
        except Exception as e:
            self.logger.error(f"Failed to process event: {str(e)}")
            raise
    
    def _build_domain_controller_query(self) -> str:
        """Build KQL query for basic domain controller availability monitoring."""
        
        # Simplified KQL query focusing on critical DC availability issues
        query = f"""
        // Union of two critical DC monitoring scenarios
        let DCComputers = (
            Heartbeat
            | where Computer contains "DC" or Computer contains "DomainController" 
                or Computer contains "dc" or Computer contains "domain"
            | distinct Computer
        );
        
        // Scenario 1: NTDS Service Status - Check if NTDS service is stopped
        let NTDSServiceIssues = (
            Event
            | where Computer in (DCComputers)
            | where EventLog == "System" 
            | where Source == "Service Control Manager"
            | where EventID in (7034, 7036)  // Service terminated unexpectedly or state change
            | where ParameterXml contains "NTDS" or RenderedDescription contains "NTDS"
            | where TimeGenerated >= ago({self.query_timespan}m)
            | extend Severity = "critical"
            | extend AlertCategory = "service-availability"
            | extend IssueType = "NTDS Service Issue"
            | extend Description = strcat("NTDS Service issue detected: ", RenderedDescription)
            | project TimeGenerated, Computer, EventID, Severity, AlertCategory, IssueType, Description
        );
        
        // Scenario 2: Agent Heartbeat - Check if agents haven't reported in 5+ minutes
        let AgentHeartbeatIssues = (
            DCComputers
            | join kind=leftouter (
                Heartbeat
                | where TimeGenerated >= ago({self.query_timespan}m)
                | summarize LastHeartbeat = max(TimeGenerated) by Computer
            ) on Computer
            | where isnull(LastHeartbeat) or LastHeartbeat < ago({self.query_timespan}m)
            | extend TimeGenerated = now()
            | extend EventID = 9999  // Custom event ID for missing heartbeat
            | extend Severity = "critical"
            | extend AlertCategory = "agent-connectivity"
            | extend IssueType = "Agent Offline"
            | extend Description = case(
                isnull(LastHeartbeat), strcat("Domain Controller agent has not reported any heartbeat in the last ", {self.query_timespan}, " minutes"),
                strcat("Domain Controller agent last seen: ", LastHeartbeat, " (over ", {self.query_timespan}, " minutes ago)")
            )
            | project TimeGenerated, Computer, EventID, Severity, AlertCategory, IssueType, Description
        );
        
        // Union both scenarios and format for processing
        NTDSServiceIssues
        | union AgentHeartbeatIssues
        | summarize EventCount = count(),
                   FirstSeen = min(TimeGenerated),
                   LastSeen = max(TimeGenerated),
                   Description = any(Description)
            by Computer, EventID, Severity, AlertCategory, IssueType
        | extend AlertType = strcat(IssueType, " on ", Computer)
        | order by Severity desc, LastSeen desc
        | limit 50
        """
        
        return query.strip()
    
    def _row_to_dict(self, columns, row) -> Dict[str, Any]:
        """Convert Log Analytics table row to dictionary."""
        event = {}
        for i, column in enumerate(columns):
            if i < len(row):
                event[column.name] = row[i]
        return event
    
    def _extract_alert_fields(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and map Log Analytics event fields to standard format."""
        
        # Generate unique alert ID
        alert_id = f"loganalytics_{event.get('Computer', 'unknown')}_{event.get('EventID', 'unknown')}_{event.get('FirstSeen', datetime.now().isoformat())}"
        
        # Use IssueType and AlertType for better titles
        issue_type = event.get('IssueType', 'Unknown Issue')
        alert_type = event.get('AlertType', f"{issue_type} on {event.get('Computer', 'Unknown')}")
        
        return {
            'id': alert_id,
            'title': f"Domain Controller: {alert_type}",
            'description': self._build_event_description(event),
            'severity': event.get('Severity', 'critical'),
            'timestamp': event.get('FirstSeen', datetime.now().isoformat()),
            'computer': event.get('Computer', 'Unknown'),
            'event_id': event.get('EventID', 'Unknown'),
            'event_count': event.get('EventCount', 0),
            'first_seen': event.get('FirstSeen'),
            'last_seen': event.get('LastSeen'),
            'issue_type': issue_type,
            'alert_type': alert_type,
            'category': event.get('AlertCategory', 'availability'),
            'source_data': event
        }
    
    def _build_event_description(self, event: Dict[str, Any]) -> str:
        """Build detailed description from Log Analytics event."""
        
        # Use the Description field from KQL query if available, otherwise build one
        if event.get('Description'):
            base_description = event.get('Description')
        else:
            # Fallback for specific event types
            event_id = event.get('EventID', 'Unknown')
            issue_type = event.get('IssueType', 'Unknown')
            
            if str(event_id) == '9999':
                base_description = f"Domain Controller agent connectivity issue: {issue_type}"
            elif 'NTDS' in str(issue_type):
                base_description = f"NTDS Service availability issue detected"
            else:
                base_description = f"{issue_type} detected on domain controller"
        
        description_parts = [
            f"Issue: {base_description}",
            f"Domain Controller: {event.get('Computer', 'Unknown')}",
            f"Issue Type: {event.get('IssueType', 'Unknown')}",
            f"Severity: {event.get('Severity', 'Critical').upper()}"
        ]
        
        # Add timing information
        if event.get('FirstSeen') and event.get('LastSeen'):
            if event.get('FirstSeen') == event.get('LastSeen'):
                description_parts.append(f"Detected At: {event.get('FirstSeen')}")
            else:
                description_parts.append(f"Time Range: {event.get('FirstSeen')} to {event.get('LastSeen')}")
        
        # Add event count if relevant
        if event.get('EventCount', 0) > 1:
            description_parts.append(f"Occurrences: {event.get('EventCount')} times")
        
        # Add category information
        category = event.get('AlertCategory', 'availability')
        description_parts.append(f"Category: {category.replace('-', ' ').title()}")
        
        return "\\n".join(description_parts)
    
    def _validate_alert(self, alert: Dict[str, Any]) -> None:
        """Validate that required alert fields are present."""
        required_fields = ['id', 'title', 'severity', 'timestamp']
        
        for field in required_fields:
            if not alert.get(field):
                raise ValueError(f"Missing required field: {field}")
    
    def _enrich_alert(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Add additional metadata and context to the alert."""
        
        # Add processing timestamp
        alert['processed_at'] = datetime.now().isoformat()
        
        # Add urgency based on severity and event count
        alert['urgency'] = self._calculate_urgency(alert)
        
        # Add source information
        alert['source'] = 'LogAnalytics'
        alert['source_type'] = 'domain_controller'
        
        return alert
    
    def _calculate_urgency(self, alert: Dict[str, Any]) -> str:
        """Calculate urgency based on severity and issue type."""
        
        severity = alert.get('severity', 'critical')
        issue_type = alert.get('issue_type', '')
        event_id = str(alert.get('event_id', 'Unknown'))
        
        # Domain controller availability issues are always high urgency
        if severity == 'critical':
            # NTDS service issues and agent offline are critical for domain operations
            if 'NTDS' in issue_type or 'Agent Offline' in issue_type or event_id == '9999':
                return 'high'
            else:
                return 'high'  # All critical DC issues are high urgency
        elif severity == 'high':
            return 'medium'
        else:
            return 'low'
