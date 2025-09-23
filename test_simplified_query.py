#!/usr/bin/env python3
"""
Test script for the simplified domain controller monitoring query.

This script helps validate the KQL query syntax and test the monitoring logic
without running the full Azure Function.
"""

import os
import sys
import logging
from datetime import datetime

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from loganalytics_integration.query_handler import LogAnalyticsQueryHandler


def setup_logging():
    """Setup basic logging for testing."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def print_query():
    """Print the KQL query for manual validation."""
    print("=" * 60)
    print("SIMPLIFIED DOMAIN CONTROLLER MONITORING QUERY")
    print("=" * 60)
    
    # Set test environment variables if not already set
    if not os.getenv('LOG_ANALYTICS_WORKSPACE_ID'):
        os.environ['LOG_ANALYTICS_WORKSPACE_ID'] = 'test-workspace-id'
    if not os.getenv('QUERY_TIMESPAN_MINUTES'):
        os.environ['QUERY_TIMESPAN_MINUTES'] = '5'
    
    try:
        handler = LogAnalyticsQueryHandler()
        query = handler._build_domain_controller_query()
        
        print("KQL Query:")
        print("-" * 40)
        print(query)
        print("-" * 40)
        
        print("\nQuery Summary:")
        print("- Monitors NTDS service status (Event IDs 7034, 7036)")
        print("- Tracks agent heartbeat for domain controllers")
        print("- Alerts when agents offline for 5+ minutes")
        print("- Focuses on critical availability issues only")
        print("- Simplified from complex security event monitoring")
        
    except Exception as e:
        print(f"Error building query: {e}")
        return False
    
    return True


def test_event_processing():
    """Test the event processing logic with sample data."""
    print("\n" + "=" * 60)
    print("TESTING EVENT PROCESSING")
    print("=" * 60)
    
    if not os.getenv('LOG_ANALYTICS_WORKSPACE_ID'):
        os.environ['LOG_ANALYTICS_WORKSPACE_ID'] = 'test-workspace-id'
    
    try:
        handler = LogAnalyticsQueryHandler()
        
        # Sample NTDS service issue event
        ntds_event = {
            'TimeGenerated': datetime.now().isoformat(),
            'Computer': 'DC01.domain.local',
            'EventID': 7034,
            'Severity': 'critical',
            'AlertCategory': 'service-availability',
            'IssueType': 'NTDS Service Issue',
            'Description': 'NTDS Service issue detected: Service terminated unexpectedly',
            'EventCount': 1,
            'FirstSeen': datetime.now().isoformat(),
            'LastSeen': datetime.now().isoformat(),
            'AlertType': 'NTDS Service Issue on DC01.domain.local'
        }
        
        # Sample agent offline event
        offline_event = {
            'TimeGenerated': datetime.now().isoformat(),
            'Computer': 'DC02.domain.local',
            'EventID': 9999,
            'Severity': 'critical',
            'AlertCategory': 'agent-connectivity',
            'IssueType': 'Agent Offline',
            'Description': 'Domain Controller agent has not reported any heartbeat in the last 5 minutes',
            'EventCount': 1,
            'FirstSeen': datetime.now().isoformat(),
            'LastSeen': datetime.now().isoformat(),
            'AlertType': 'Agent Offline on DC02.domain.local'
        }
        
        print("Sample Event 1 - NTDS Service Issue:")
        print("-" * 40)
        processed_ntds = handler.process_event(ntds_event)
        print(f"Title: {processed_ntds['title']}")
        print(f"Severity: {processed_ntds['severity']}")
        print(f"Urgency: {processed_ntds['urgency']}")
        print(f"Category: {processed_ntds['category']}")
        print("Description:")
        print(processed_ntds['description'].replace('\\n', '\n  '))
        
        print("\nSample Event 2 - Agent Offline:")
        print("-" * 40)
        processed_offline = handler.process_event(offline_event)
        print(f"Title: {processed_offline['title']}")
        print(f"Severity: {processed_offline['severity']}")
        print(f"Urgency: {processed_offline['urgency']}")
        print(f"Category: {processed_offline['category']}")
        print("Description:")
        print(processed_offline['description'].replace('\\n', '\n  '))
        
        return True
        
    except Exception as e:
        print(f"Error processing events: {e}")
        return False


def main():
    """Main test function."""
    setup_logging()
    
    print("Domain Controller Monitoring - Simplified Query Test")
    print("This script validates the new simplified monitoring approach.")
    print()
    
    success = True
    
    # Test 1: Query generation
    if not print_query():
        success = False
    
    # Test 2: Event processing
    if not test_event_processing():
        success = False
    
    print("\n" + "=" * 60)
    if success:
        print("✅ ALL TESTS PASSED")
        print("\nNext steps:")
        print("1. Review the KQL query above")
        print("2. Test in Azure Log Analytics workspace")
        print("3. Deploy and monitor for DC availability issues")
        print("4. Validate ServiceNow incident creation")
    else:
        print("❌ SOME TESTS FAILED")
        print("Please review the errors above and fix before deploying.")
    
    print("=" * 60)


if __name__ == "__main__":
    main()