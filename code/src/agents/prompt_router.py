"""
Dynamic prompt routing system for the customer support agent.
Classifies user intent and selects specialized prompts for optimal performance.
"""

from enum import Enum
from typing import Dict, Any, Optional, Tuple
from langchain.prompts import ChatPromptTemplate


class IntentCategory(Enum):
    """Categories of customer support intents."""
    ACCOUNT_ACCESS = "account_access"
    BILLING_PAYMENT = "billing_payment"
    TECHNICAL_ISSUE = "technical_issue"
    FEATURE_REQUEST = "feature_request"
    GENERAL_INQUIRY = "general_inquiry"
    COMPLAINT = "complaint"
    FOLLOW_UP = "follow_up"
    UNKNOWN = "unknown"


class PromptRouter:
    """
    Router that classifies user intent and selects the most appropriate prompt template.
    This enables more accurate and efficient agent responses.
    """

    def __init__(self):
        # For now, just return a simple template
        pass

    def classify_intent(self, message: str, context: Optional[Dict[str, Any]] = None) -> IntentCategory:
        """
        Classify the user's intent from their message.
        """
        return IntentCategory.UNKNOWN

    def get_prompt_for_intent(
        self,
        intent: IntentCategory,
        customer_context: str = "",
        chat_history: str = "",
        is_follow_up: bool = False
    ) -> ChatPromptTemplate:
        """
        Get the appropriate prompt template for the classified intent.
        """
        # Return a simple template for now
        template = ChatPromptTemplate.from_template("Answer the user's question: {input}")
        return template

    def route_request(
        self,
        message: str,
        customer_context: str = "",
        chat_history: str = "",
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Tuple[IntentCategory, ChatPromptTemplate]:
        """
        Route a customer request by classifying intent and selecting prompt.
        """
        intent = self.classify_intent(message, conversation_context)
        prompt = self.get_prompt_for_intent(intent, customer_context, chat_history)
        return intent, prompt
