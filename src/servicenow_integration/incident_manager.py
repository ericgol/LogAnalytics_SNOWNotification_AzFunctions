"""
ServiceNow Incident Manager

This module handles creating and updating ServiceNow incidents
based on processed Log Analytics events.
"""

import logging
import os
from typing import Dict, Any, Optional
import requests
from datetime import datetime


class ServiceNowIncidentManager:
    """Manages ServiceNow incident creation and updates."""
    
    def __init__(self, instance_url: str = None, username: str = None, password: str = None):
        """
        Initialize ServiceNow client.
        
        Args:
            instance_url: ServiceNow instance URL
            username: ServiceNow username  
            password: ServiceNow password
        """
        self.logger = logging.getLogger(__name__)
        
        # Load from environment variables or use provided values
        self.instance_url = instance_url or os.getenv('SERVICENOW_INSTANCE_URL')
        self.username = username or os.getenv('SERVICENOW_USERNAME')
        self.password = password or os.getenv('SERVICENOW_PASSWORD')
        
        if not all([self.instance_url, self.username, self.password]):
            raise ValueError("ServiceNow credentials must be provided via parameters or environment variables")
        
        # API endpoints
        self.incident_api = f"{self.instance_url}/api/now/table/incident"
        self.alert_api = f"{self.instance_url}/api/now/table/em_alert"
        
        # Session for API calls
        self.session = requests.Session()
        self.session.auth = (self.username, self.password)
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
    
    def handle_alert(self, alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle a processed alert by creating or updating a ServiceNow incident.
        
        Args:
            alert_data: Processed alert data from Log Analytics
            
        Returns:
            Result containing incident details and status
        """
        self.logger.info(f"Handling alert for ServiceNow: {alert_data.get('id')}")
        
        try:
            # Check if incident already exists for this alert
            existing_incident = self._find_existing_incident(alert_data['id'])
            
            if existing_incident:
                # Update existing incident
                result = self._update_incident(existing_incident, alert_data)
                self.logger.info(f"Updated existing incident: {result['number']}")
            else:
                # Create new incident
                result = self._create_incident(alert_data)
                self.logger.info(f"Created new incident: {result['number']}")
            
            return {
                'status': 'success',
                'action': 'updated' if existing_incident else 'created',
                'incident': result,
                'alert_id': alert_data['id']
            }
            
        except Exception as e:
            self.logger.error(f"Failed to handle alert: {str(e)}")
            raise
    
    def _find_existing_incident(self, alert_id: str) -> Optional[Dict[str, Any]]:
        """Find existing incident by alert ID."""
        
        # Query for incidents with matching alert ID in correlation_id or short_description
        query_params = {
            'sysparm_query': f'correlation_id={alert_id}^ORshort_descriptionCONTAINS{alert_id}',
            'sysparm_limit': '1',
            'sysparm_fields': 'sys_id,number,state,short_description,correlation_id'
        }
        
        try:
            response = self.session.get(self.incident_api, params=query_params)
            response.raise_for_status()
            
            results = response.json().get('result', [])
            return results[0] if results else None
            
        except Exception as e:
            self.logger.warning(f"Error searching for existing incident: {str(e)}")
            return None
    
    def _create_incident(self, alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new ServiceNow incident from alert data."""
        
        incident_data = {
            'short_description': f"Domain Controller Alert: {alert_data['title']}",
            'description': self._build_incident_description(alert_data),
            'correlation_id': alert_data['id'],
            'priority': self._map_priority(alert_data['severity']),
            'urgency': self._map_urgency(alert_data.get('urgency', 'medium')),
            'category': self._map_category(alert_data.get('category', 'security')),
            'assignment_group': os.getenv('SERVICENOW_ASSIGNMENT_GROUP', 'IT Operations'),
            'caller_id': os.getenv('SERVICENOW_CALLER_ID', 'log.analytics.system'),
            'opened_at': alert_data['timestamp'],
            'work_notes': f"Created from Log Analytics alert {alert_data['id']} at {datetime.now().isoformat()}",
            'u_alert_source': 'Log Analytics',
            'u_alert_id': alert_data['id'],
            'u_computer': alert_data.get('computer', 'Unknown'),
            'u_event_id': str(alert_data.get('event_id', 'Unknown'))
        }
        
        response = self.session.post(self.incident_api, json=incident_data)
        response.raise_for_status()
        
        return response.json()['result']
    
    def _update_incident(self, existing_incident: Dict[str, Any], alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing ServiceNow incident with new alert data."""
        
        incident_id = existing_incident['sys_id']
        
        update_data = {
            'work_notes': f"Updated from Log Analytics alert {alert_data['id']} at {datetime.now().isoformat()}",
            'last_updated': datetime.now().isoformat()
        }
        
        # If severity increased, update priority
        current_priority = existing_incident.get('priority', '4')
        new_priority = self._map_priority(alert_data['severity'])
        if int(new_priority) < int(current_priority):
            update_data['priority'] = new_priority
            update_data['work_notes'] += f" - Priority escalated to {new_priority}"
        
        # Add event count information
        event_count = alert_data.get('event_count', 0)
        if event_count > 0:
            update_data['work_notes'] += f" - Event count: {event_count}"
        
        response = self.session.patch(f"{self.incident_api}/{incident_id}", json=update_data)
        response.raise_for_status()
        
        return response.json()['result']
    
    def _build_incident_description(self, alert_data: Dict[str, Any]) -> str:
        """Build detailed incident description from alert data."""
        
        description_parts = [
            f"Alert ID: {alert_data['id']}",
            f"Severity: {alert_data['severity']}",
            f"Category: {alert_data.get('category', 'Unknown')}",
            f"Timestamp: {alert_data['timestamp']}",
            "",
            "Description:",
            alert_data.get('description', 'No description provided'),
            "",
            f"Computer: {alert_data.get('computer', 'Unknown')}",
            f"Event ID: {alert_data.get('event_id', 'Unknown')}",
            f"Event Count: {alert_data.get('event_count', 0)}",
            f"First Seen: {alert_data.get('first_seen', 'Unknown')}",
            f"Last Seen: {alert_data.get('last_seen', 'Unknown')}",
            "",
            f"Source: {alert_data.get('source', 'Log Analytics')}",
            f"Source Type: {alert_data.get('source_type', 'domain_controller')}"
        ]
        
        # Add affected accounts if available
        if alert_data.get('accounts') and len(alert_data.get('accounts', [])) > 0:
            accounts = ", ".join(alert_data.get('accounts', [])[:10])  # Limit to 10 accounts
            description_parts.extend([
                "",
                f"Affected Accounts: {accounts}"
            ])
        
        # Add source IPs if available
        if alert_data.get('source_ips') and len(alert_data.get('source_ips', [])) > 0:
            ips = ", ".join(alert_data.get('source_ips', [])[:10])  # Limit to 10 IPs
            description_parts.extend([
                "",
                f"Source IPs: {ips}"
            ])
        
        return "\\\\n".join(description_parts)
    
    def _map_priority(self, severity: str) -> str:
        """Map alert severity to ServiceNow priority."""
        priority_mapping = {
            'critical': '1',
            'high': '2', 
            'medium': '3',
            'low': '4',
            'info': '5'
        }
        return priority_mapping.get(severity, '3')
    
    def _map_urgency(self, urgency: str) -> str:
        """Map alert urgency to ServiceNow urgency."""
        urgency_mapping = {
            'high': '1',
            'medium': '2',
            'low': '3'
        }
        return urgency_mapping.get(urgency, '2')
    
    def _map_category(self, category: str) -> str:
        """Map alert category to ServiceNow category."""
        category_mapping = {
            'security': 'Security',
            'security-audit': 'Security',
            'authentication': 'Security',
            'account-management': 'Security', 
            'network': 'Network',
            'application': 'Software',
            'infrastructure': 'Hardware'
        }
        return category_mapping.get(category, 'Software')