"""
Pydantic models for tool validation and guardrails.
This implements the Senior Level validation requirements.
"""

from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, Literal
import re


class CustomerLookupRequest(BaseModel):
    """Validation model for customer lookup requests."""
    email: EmailStr = Field(..., description="Customer's email address")

    @validator('email')
    def validate_email_domain(cls, v):
        """Ensure email is from a reasonable domain."""
        blocked_domains = ['10minutemail.com', 'temp-mail.org', 'guerrillamail.com']
        domain = v.split('@')[-1].lower()
        if domain in blocked_domains:
            raise ValueError(f"Invalid email domain: {domain}")
        return v


class KnowledgeBaseSearchRequest(BaseModel):
    """Validation model for knowledge base search requests."""
    query: str = Field(..., min_length=2, max_length=200, description="Search query string")

    @validator('query')
    def validate_query_length(cls, v):
        """Ensure query is meaningful."""
        if len(v.strip()) < 2:
            raise ValueError("Query must be at least 2 characters long")
        return v.strip()

    @validator('query')
    def validate_no_special_chars_only(cls, v):
        """Prevent queries that are only special characters."""
        if not re.search(r'[a-zA-Z0-9]', v):
            raise ValueError("Query must contain at least one alphanumeric character")
        return v


class EscalationRequest(BaseModel):
    """Validation model for escalation requests."""
    department: Literal['billing', 'technical', 'account', 'general'] = Field(
        ..., description="Department to escalate to"
    )
    summary: str = Field(
        ..., min_length=10, max_length=500,
        description="Brief summary of the issue for the human agent"
    )

    @validator('summary')
    def validate_summary_content(cls, v):
        """Ensure summary is meaningful and not just filler text."""
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Summary must be at least 10 characters long")

        # Check for meaningful content (not just repeated words)
        words = v.split()
        if len(set(words)) < 3:  # Less than 3 unique words
            raise ValueError("Summary must contain meaningful content")

        return v


class ToolValidationError(BaseModel):
    """Model for tool validation errors."""
    tool_name: str
    error_message: str
    suggestion: Optional[str] = None


def validate_tool_call(tool_name: str, tool_args: dict) -> Optional[ToolValidationError]:
    """
    Validate a tool call using Pydantic models.

    Args:
        tool_name: Name of the tool being called
        tool_args: Arguments passed to the tool

    Returns:
        ToolValidationError if validation fails, None if valid
    """
    try:
        if tool_name == "lookup_customer_details":
            CustomerLookupRequest(**tool_args)
        elif tool_name == "search_knowledge_base":
            KnowledgeBaseSearchRequest(**tool_args)
        elif tool_name == "escalate_to_human":
            EscalationRequest(**tool_args)
        else:
            return ToolValidationError(
                tool_name=tool_name,
                error_message=f"Unknown tool: {tool_name}",
                suggestion="Available tools: lookup_customer_details, search_knowledge_base, escalate_to_human"
            )

        return None  # Validation passed

    except Exception as e:
        error_msg = str(e)

        # Generate helpful suggestions based on the error
        suggestion = None
        if "email" in error_msg.lower():
            suggestion = "Please provide a valid email address (e.g., user@example.com)"
        elif "query" in error_msg.lower():
            suggestion = "Please provide a meaningful search query (at least 2 characters)"
        elif "department" in error_msg.lower():
            suggestion = "Valid departments: billing, technical, account, general"
        elif "summary" in error_msg.lower():
            suggestion = "Please provide a detailed summary of the issue (10-500 characters)"

        return ToolValidationError(
            tool_name=tool_name,
            error_message=error_msg,
            suggestion=suggestion
        )


class GuardrailsConfig(BaseModel):
    """Configuration for agent guardrails."""
    max_tool_calls_per_request: int = Field(default=5, ge=1, le=10)
    enable_validation: bool = Field(default=True)
    allow_self_correction: bool = Field(default=True)
    max_correction_attempts: int = Field(default=2, ge=0, le=5)
