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
        """Build KQL query for domain controller events requiring attention."""
        
        # KQL query to find critical domain controller events
        query = """
        // Domain Controller Security Events
        SecurityEvent
        | where Computer contains "DC" or Computer contains "DomainController"
        | where EventID in (
            4625,  // Failed logon
            4648,  // Logon with explicit credentials
            4771,  // Kerberos pre-authentication failed
            4776,  // Domain controller attempted to validate credentials
            1102,  // Audit log was cleared
            4719,  // System audit policy was changed
            4720,  // User account was created
            4724,  // Password reset attempt
            4738,  // User account was changed
            4781   // Account name was changed
        )
        | where TimeGenerated >= ago(5m)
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
        | summarize EventCount = count(), 
                   FirstSeen = min(TimeGenerated),
                   LastSeen = max(TimeGenerated),
                   Accounts = make_set(Account),
                   SourceIPs = make_set(IpAddress)
            by Computer, EventID, Severity, AlertCategory
        | where EventCount >= 3  // Only alert on repeated events
        | order by LastSeen desc
        | limit 100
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
        
        return {
            'id': alert_id,
            'title': f"Domain Controller Alert: Event {event.get('EventID', 'Unknown')} on {event.get('Computer', 'Unknown')}",
            'description': self._build_event_description(event),
            'severity': event.get('Severity', 'medium'),
            'timestamp': event.get('FirstSeen', datetime.now().isoformat()),
            'computer': event.get('Computer', 'Unknown'),
            'event_id': event.get('EventID', 'Unknown'),
            'event_count': event.get('EventCount', 0),
            'first_seen': event.get('FirstSeen'),
            'last_seen': event.get('LastSeen'),
            'accounts': event.get('Accounts', []),
            'source_ips': event.get('SourceIPs', []),
            'category': event.get('AlertCategory', 'security'),
            'source_data': event
        }
    
    def _build_event_description(self, event: Dict[str, Any]) -> str:
        """Build detailed description from Log Analytics event."""
        
        event_descriptions = {
            4625: "Failed logon attempts detected",
            4648: "Logon with explicit credentials detected", 
            4771: "Kerberos pre-authentication failed",
            4776: "Domain controller credential validation attempts",
            1102: "CRITICAL: Audit log was cleared",
            4719: "CRITICAL: System audit policy was changed",
            4720: "User account was created",
            4724: "Password reset attempt detected",
            4738: "User account was changed",
            4781: "Account name was changed"
        }
        
        event_id = event.get('EventID', 'Unknown')
        base_description = event_descriptions.get(int(event_id) if str(event_id).isdigit() else 0, f"Event {event_id} detected")
        
        description_parts = [
            f"Event Description: {base_description}",
            f"Computer: {event.get('Computer', 'Unknown')}",
            f"Event Count: {event.get('EventCount', 0)} occurrences",
            f"Time Range: {event.get('FirstSeen', 'Unknown')} to {event.get('LastSeen', 'Unknown')}"
        ]
        
        # Add account information if available
        if event.get('Accounts') and len(event.get('Accounts', [])) > 0:
            accounts = ", ".join(event.get('Accounts', [])[:5])  # Limit to 5 accounts
            description_parts.append(f"Affected Accounts: {accounts}")
        
        # Add source IP information if available
        if event.get('SourceIPs') and len(event.get('SourceIPs', [])) > 0:
            ips = ", ".join(event.get('SourceIPs', [])[:5])  # Limit to 5 IPs
            description_parts.append(f"Source IPs: {ips}")
        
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
        """Calculate urgency based on severity and other factors."""
        
        severity = alert.get('severity', 'medium')
        event_count = alert.get('event_count', 0)
        event_id = alert.get('event_id', 'Unknown')
        
        # Critical security events always high urgency
        if severity == 'critical' or event_id in ['1102', '4719']:
            return 'high'
        elif severity == 'high' or event_count > 10:
            return 'medium'
        else:
            return 'low'