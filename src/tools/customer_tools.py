"""
Mock tools for the customer support ticket triage agent.
These are the three required tools: lookup_customer_details, search_knowledge_base, escalate_to_human
"""

from typing import Dict, List, Optional
from langchain.tools import tool


# Mock customer database
CUSTOMER_DB = {
    "john.doe@example.com": {
        "name": "John Doe",
        "customer_id": "CUST-001",
        "plan": "Premium",
        "signup_date": "2023-01-15",
        "support_tickets": 3,
        "last_interaction": "2024-01-10"
    },
    "jane.smith@company.com": {
        "name": "Jane Smith",
        "customer_id": "CUST-002",
        "plan": "Basic",
        "signup_date": "2023-06-20",
        "support_tickets": 1,
        "last_interaction": "2024-01-08"
    },
    "bob.wilson@test.org": {
        "name": "Bob Wilson",
        "customer_id": "CUST-003",
        "plan": "Enterprise",
        "signup_date": "2022-11-10",
        "support_tickets": 8,
        "last_interaction": "2024-01-12"
    }
}


# Mock knowledge base
KNOWLEDGE_BASE = {
    "password_reset": {
        "title": "How to Reset Your Password",
        "content": "To reset your password, go to the login page and click 'Forgot Password'. Enter your email address and follow the instructions sent to your email.",
        "category": "Account Management"
    },
    "billing_issue": {
        "title": "Billing and Payment Issues",
        "content": "For billing questions, check your account dashboard for recent invoices. Contact billing support if you see unexpected charges.",
        "category": "Billing"
    },
    "feature_request": {
        "title": "Requesting New Features",
        "content": "Feature requests can be submitted through our feedback portal. Our product team reviews all requests quarterly.",
        "category": "Product"
    },
    "account_suspension": {
        "title": "Account Suspension and Reinstatement",
        "content": "Accounts may be suspended due to policy violations. Contact support immediately to discuss reinstatement options.",
        "category": "Account Management"
    },
    "data_export": {
        "title": "Exporting Your Data",
        "content": "You can export your data from Settings > Privacy > Data Export. The export will be available for download within 24 hours.",
        "category": "Privacy"
    },
    "api_limits": {
        "title": "API Rate Limits and Quotas",
        "content": "API limits vary by plan: Basic (1000 req/day), Premium (10000 req/day), Enterprise (unlimited). Check your dashboard for current usage.",
        "category": "Technical"
    }
}


@tool
def lookup_customer_details(email: str) -> str:
    """
    Look up customer details by email address.

    Args:
        email: The customer's email address

    Returns:
        Customer information as a formatted string, or error message if not found
    """
    if email in CUSTOMER_DB:
        customer = CUSTOMER_DB[email]
        return f"""Customer Details:
Name: {customer['name']}
Customer ID: {customer['customer_id']}
Plan: {customer['plan']}
Signup Date: {customer['signup_date']}
Support Tickets: {customer['support_tickets']}
Last Interaction: {customer['last_interaction']}"""
    else:
        return f"No customer found with email: {email}"


@tool
def search_knowledge_base(query: str) -> str:
    """
    Search the knowledge base for relevant articles based on a query.

    Args:
        query: Search query string

    Returns:
        Relevant knowledge base articles as formatted text
    """
    # Simple keyword matching for demo purposes
    query_lower = query.lower()
    relevant_articles = []

    for key, article in KNOWLEDGE_BASE.items():
        if (key in query_lower or
            any(keyword in query_lower for keyword in article['title'].lower().split()) or
            any(keyword in query_lower for keyword in article['category'].lower().split())):
            relevant_articles.append(article)

    if not relevant_articles:
        return "No relevant articles found in the knowledge base for your query."

    result = "Relevant Knowledge Base Articles:\n\n"
    for i, article in enumerate(relevant_articles[:3], 1):  # Limit to top 3 results
        result += f"{i}. {article['title']}\n"
        result += f"   Category: {article['category']}\n"
        result += f"   {article['content']}\n\n"

    return result


def escalate_to_human(department: str, summary: str) -> str:
    """
    Escalate the ticket to a human agent in the specified department.

    Args:
        department: The department to escalate to (billing, technical, account, general)
        summary: Brief summary of the issue for the human agent

    Returns:
        Confirmation message about the escalation
    """
    valid_departments = ["billing", "technical", "account", "general"]

    if department.lower() not in valid_departments:
        return f"Invalid department '{department}'. Valid departments are: {', '.join(valid_departments)}"

    return f"""Ticket escalated to {department.title()} department.

Summary: {summary}

A human agent will review this ticket and contact the customer within 24 hours.
Ticket has been prioritized as: {'High' if 'urgent' in summary.lower() or 'emergency' in summary.lower() else 'Normal'}"""


def escalate_to_human_original(department: str, summary: str) -> str:
    """
    Escalate the ticket to a human agent in the specified department.

    Args:
        department: The department to escalate to (billing, technical, account, general)
        summary: Brief summary of the issue for the human agent

    Returns:
        Confirmation message about the escalation
    """
    valid_departments = ["billing", "technical", "account", "general"]

    if department.lower() not in valid_departments:
        return f"Invalid department '{department}'. Valid departments are: {', '.join(valid_departments)}"

    return f"""Ticket escalated to {department.title()} department.

Summary: {summary}

A human agent will review this ticket and contact the customer within 24 hours.
Ticket has been prioritized as: {'High' if 'urgent' in summary.lower() or 'emergency' in summary.lower() else 'Normal'}"""


def escalate_to_human(query: str) -> str:
    """
    Escalate the ticket to a human agent. Provide the department and summary in the format: "department: summary"

    Args:
        query: Department and summary in format "department: summary"

    Returns:
        Confirmation message about the escalation
    """
    try:
        if ":" in query:
            department, summary = query.split(":", 1)
            department = department.strip()
            summary = summary.strip()
        else:
            # If no colon, assume it's just the summary and default to general department
            department = "general"
            summary = query.strip()

        return escalate_to_human_original(department, summary)
    except Exception as e:
        return f"Error processing escalation request: {str(e)}. Please provide in format 'department: summary'"


# Create tool instance for LangChain
escalate_to_human = tool(escalate_to_human)
