#!/usr/bin/env python3
"""
Simple script to view the simplified KQL query without Azure dependencies.
"""

def build_simplified_dc_query(query_timespan_minutes=5):
    """Build the simplified domain controller monitoring query."""
    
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
            | where TimeGenerated >= ago({query_timespan_minutes}m)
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
                | where TimeGenerated >= ago({query_timespan_minutes}m)
                | summarize LastHeartbeat = max(TimeGenerated) by Computer
            ) on Computer
            | where isnull(LastHeartbeat) or LastHeartbeat < ago({query_timespan_minutes}m)
            | extend TimeGenerated = now()
            | extend EventID = 9999  // Custom event ID for missing heartbeat
            | extend Severity = "critical"
            | extend AlertCategory = "agent-connectivity"
            | extend IssueType = "Agent Offline"
            | extend Description = case(
                isnull(LastHeartbeat), strcat("Domain Controller agent has not reported any heartbeat in the last ", {query_timespan_minutes}, " minutes"),
                strcat("Domain Controller agent last seen: ", LastHeartbeat, " (over ", {query_timespan_minutes}, " minutes ago)")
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


def main():
    """Display the simplified query and explain the changes."""
    print("=" * 80)
    print("SIMPLIFIED DOMAIN CONTROLLER MONITORING QUERY")
    print("=" * 80)
    print()
    
    print("🔄 CHANGES MADE:")
    print("- Replaced complex security event monitoring with basic availability checks")
    print("- Added NTDS service status monitoring (Event IDs 7034, 7036)")
    print("- Added agent heartbeat monitoring (custom Event ID 9999)")
    print("- Focuses on two critical scenarios that indicate DC unavailability")
    print("- Removed noise from repeated authentication events")
    print()
    
    print("📊 MONITORING SCENARIOS:")
    print("1. NTDS Service Issues:")
    print("   - Monitors System event log for Service Control Manager events")
    print("   - Detects when NTDS service stops or encounters problems")
    print("   - Uses Event IDs 7034 (service crash) and 7036 (service state change)")
    print()
    print("2. Agent Connectivity:")
    print("   - Monitors Log Analytics agent heartbeat")
    print("   - Alerts when DC agents haven't reported in 5+ minutes")
    print("   - Uses custom Event ID 9999 for tracking")
    print()
    
    print("📝 KQL QUERY:")
    print("-" * 80)
    query = build_simplified_dc_query(5)
    print(query)
    print("-" * 80)
    print()
    
    print("✅ BENEFITS OF THIS APPROACH:")
    print("- Catches the most critical DC failures (service down, agent offline)")
    print("- Reduces false positives from normal authentication activity")
    print("- Provides immediate visibility into DC availability issues")
    print("- Simpler query = better performance and reliability")
    print("- Complements existing Sentinel security monitoring")
    print()
    
    print("🚀 NEXT STEPS:")
    print("1. Test this query in your Log Analytics workspace")
    print("2. Verify DC computer name detection logic works for your environment")
    print("3. Adjust the query timespan if needed (currently 5 minutes)")
    print("4. Deploy the updated Azure Function")
    print("5. Monitor ServiceNow for new incident types")
    print()
    
    print("💡 CUSTOMIZATION OPTIONS:")
    print("- Modify DCComputers detection logic for your naming conventions")
    print("- Add additional service monitoring (e.g., DNS, KDC)")
    print("- Adjust timespan based on your monitoring requirements")
    print("- Add custom Event IDs for other critical services")
    print("=" * 80)


if __name__ == "__main__":
    main()