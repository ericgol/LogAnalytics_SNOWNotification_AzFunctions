"""
Azure Function for Log Analytics to ServiceNow integration.

This function runs on a timer schedule to query Log Analytics for
domain controller events and create ServiceNow incidents as needed.
"""

import logging
import azure.functions as func
from typing import Dict, Any

from ...loganalytics_integration.query_handler import LogAnalyticsQueryHandler
from ...servicenow_integration.incident_manager import ServiceNowIncidentManager


def main(mytimer: func.TimerRequest) -> func.HttpResponse:
    """
    Main Azure Function entry point.
    
    Triggered by timer to check Log Analytics for domain controller events
    and create ServiceNow incidents when issues are detected.
    """
    logging.info('Log Analytics ServiceNow integration function started.')
    
    try:
        # Initialize handlers
        log_analytics_handler = LogAnalyticsQueryHandler()
        incident_manager = ServiceNowIncidentManager()
        
        # Query Log Analytics for domain controller events
        events = log_analytics_handler.query_domain_controller_events()
        
        processed_count = 0
        incident_count = 0
        
        for event in events:
            try:
                # Process the event into standardized alert format
                alert = log_analytics_handler.process_event(event)
                
                # Handle alert with ServiceNow
                result = incident_manager.handle_alert(alert)
                
                if result['status'] == 'success':
                    if result['action'] == 'created':
                        incident_count += 1
                    processed_count += 1
                
            except Exception as e:
                logging.error(f"Failed to process event {event.get('TimeGenerated', 'unknown')}: {str(e)}")
                continue
        
        summary = {
            'events_found': len(events),
            'events_processed': processed_count,
            'incidents_created': incident_count,
            'status': 'success'
        }
        
        logging.info(f'Function completed successfully. {summary}')
        
        return func.HttpResponse(
            f"Processed {processed_count} events, created {incident_count} incidents",
            status_code=200
        )
        
    except Exception as e:
        logging.error(f'Function execution failed: {str(e)}')
        return func.HttpResponse(
            f"Function failed: {str(e)}",
            status_code=500
        )