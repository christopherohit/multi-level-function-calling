
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import json

from src.agents.senior_agent import process_ticket_with_senior_agent
from src.agents.basic_agent import process_ticket_with_basic_agent  # Junior level
from src.agents.mid_level_agent import process_ticket_with_mid_level_agent  # Mid level
from src.agents.prompt_router import PromptRouter, IntentCategory
from src.models.conversation import conversation_memory, extract_conversation_context, ConversationContext
from src.models.validation import GuardrailsConfig

# Let's set up our FastAPI app with some basic info
app = FastAPI(
    title="Customer Support Triage Agent",
    description="An AI-powered system to triage customer support tickets with advanced features",
    version="1.0.0"
)

# Define the structure of a ticket request
class TicketRequest(BaseModel):
    """This is what a support ticket request looks like."""
    ticket_text: str
    customer_email: Optional[str] = None
    conversation_id: Optional[str] = None

# Define the structure of a conversation request
class ConversationRequest(BaseModel):
    """This is how we manage ongoing conversations."""
    conversation_id: str
    message: str
    customer_email: Optional[str] = None

# Define the structure of a ticket response
class TicketResponse(BaseModel):
    """Here's what you get back after processing a ticket."""
    agent_response: str
    ticket_id: Optional[str] = None
    escalated: bool = False
    department: Optional[str] = None
    intent_category: Optional[str] = None
    confidence_level: Optional[str] = None
    conversation_id: Optional[str] = None
    validation_events: Optional[List[Dict[str, Any]]] = None

# Define the structure of a conversation response
class ConversationResponse(BaseModel):
    """Here's what you get back after continuing a conversation."""
    response: Dict[str, Any]
    conversation_id: str
    intent_category: str
    message_count: int
    is_resolved: bool

# Endpoint to process a ticket
@app.post("/api/v1/process-ticket", response_model=TicketResponse)
async def process_ticket(request: TicketRequest):
    """
    Let's process a customer support ticket using our top-notch senior AI agent.

    What we offer:
    - Smart intent classification and dynamic prompting
    - Tool validation and self-correction
    - Memory of past conversations and context
    - Guardrails to keep things on track
    """
    try:
        if not request.ticket_text.strip():
            raise HTTPException(status_code=400, detail="Ticket text cannot be empty")

        # Check if we're continuing a conversation or starting fresh
        conversation_id = request.conversation_id
        chat_history = []

        if conversation_id:
            # Fetch the chat history if we're continuing
            chat_history = conversation_memory.get_langchain_messages(conversation_id)
            context = conversation_memory.get_context(conversation_id)
        else:
            # Start a new conversation if needed
            conversation_id = conversation_memory.create_conversation(request.ticket_text)
            context = conversation_memory.get_context(conversation_id)

        # Figure out what the customer needs
        router = PromptRouter()
        intent_category, _ = router.route_request(
            message=request.ticket_text,
            customer_context=f"Email: {request.customer_email}" if request.customer_email else "",
            chat_history=str(chat_history),
            conversation_context=context.to_dict() if context else None
        )

        # Get the senior agent to work on the ticket
        guardrails_config = GuardrailsConfig(
            enable_validation=True,
            allow_self_correction=True,
            max_correction_attempts=2
        )

        result = process_ticket_with_senior_agent(
            ticket_text=request.ticket_text,
            chat_history=chat_history,
            guardrails_config=guardrails_config
        )

        if not result["success"]:
            raise HTTPException(status_code=500, detail=f"Agent processing failed: {result.get('error', 'Unknown error')}")

        response_data = result["response"]

        # Save the agent's response in our memory
        conversation_memory.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=response_data.get("response_message", json.dumps(response_data)),
            metadata={
                "intent_category": intent_category.value,
                "action_taken": response_data.get("action_taken"),
                "tools_used": response_data.get("tools_used", [])
            }
        )

        # Update the conversation context with new info
        context_updates = extract_conversation_context(request.ticket_text, context)
        if request.customer_email:
            context_updates["customer_email"] = request.customer_email

        conversation_memory.update_context(conversation_id, **context_updates)

        # Check if the issue is resolved
        if response_data.get("action_taken") in ["solution_provided", "escalated"]:
            conversation_memory.mark_resolved(conversation_id)

        # Create a unique ticket ID
        import uuid
        ticket_id = f"TICKET-{str(uuid.uuid4())[:8].upper()}"

        # Check if the issue needs to be escalated
        escalation_info = response_data.get("escalation_info")
        escalated = escalation_info is not None
        department = escalation_info.get("department") if escalation_info else None

        return TicketResponse(
            agent_response=response_data.get("response_message", "Unable to generate response"),
            ticket_id=ticket_id,
            escalated=escalated,
            department=department,
            intent_category=intent_category.value,
            confidence_level=response_data.get("confidence_level", "medium"),
            conversation_id=conversation_id,
            validation_events=result.get("validation_events", [])
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing ticket: {str(e)}")

# Endpoint to continue a conversation
@app.post("/api/v1/conversation", response_model=ConversationResponse)
async def continue_conversation(request: ConversationRequest):
    """
    Continue a conversation with follow-up questions.

    This endpoint lets customers ask more questions while keeping the full conversation context and history intact.
    """
    try:
        if not request.conversation_id:
            raise HTTPException(status_code=400, detail="Conversation ID is required")

        if not request.message.strip():
            raise HTTPException(status_code=400, detail="Message cannot be empty")

        # Make sure the conversation exists
        context = conversation_memory.get_context(request.conversation_id)
        if not context:
            raise HTTPException(status_code=404, detail="Conversation not found")

        # Fetch the conversation history
        chat_history = conversation_memory.get_langchain_messages(request.conversation_id)

        # Determine the intent of the follow-up
        router = PromptRouter()
        intent_category, _ = router.route_request(
            message=request.message,
            customer_context=f"Email: {request.customer_email or context.customer_email}",
            chat_history=str(chat_history),
            conversation_context=context.to_dict()
        )

        # Get the senior agent to handle the follow-up
        result = process_ticket_with_senior_agent(
            ticket_text=request.message,
            chat_history=chat_history,
            guardrails_config=GuardrailsConfig()
        )

        if not result["success"]:
            raise HTTPException(status_code=500, detail=f"Agent processing failed: {result.get('error', 'Unknown error')}")

        response_data = result["response"]

        # Add the follow-up to the conversation memory
        conversation_memory.add_message(
            conversation_id=request.conversation_id,
            role="human",
            content=request.message
        )

        conversation_memory.add_message(
            conversation_id=request.conversation_id,
            role="assistant",
            content=response_data.get("response_message", json.dumps(response_data)),
            metadata={
                "intent_category": intent_category.value,
                "is_follow_up": True
            }
        )

        # Update the context with new information
        context_updates = extract_conversation_context(request.message, context)
        conversation_memory.update_context(request.conversation_id, **context_updates)

        # Check if the conversation is resolved
        is_resolved = response_data.get("action_taken") in ["solution_provided", "escalated"]
        if is_resolved:
            conversation_memory.mark_resolved(request.conversation_id)

        return ConversationResponse(
            response=response_data,
            conversation_id=request.conversation_id,
            intent_category=intent_category.value,
            message_count=len(conversation_memory.get_messages(request.conversation_id)),
            is_resolved=is_resolved
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error continuing conversation: {str(e)}")

# Endpoint to get conversation details
@app.get("/api/v1/conversation/{conversation_id}")
async def get_conversation(conversation_id: str):
    """Fetch the history and context of a conversation."""
    try:
        context = conversation_memory.get_context(conversation_id)
        if not context:
            raise HTTPException(status_code=404, detail="Conversation not found")

        messages = conversation_memory.get_messages(conversation_id)

        return {
            "conversation_id": conversation_id,
            "context": context.to_dict(),
            "messages": [msg.to_dict() for msg in messages],
            "message_count": len(messages),
            "is_resolved": context.resolved
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving conversation: {str(e)}")

# Endpoint to get system stats
@app.get("/api/v1/stats")
async def get_stats():
    """Retrieve system statistics and active conversations."""
    try:
        active_conversations = conversation_memory.get_active_conversations(hours=24)
        total_conversations = len(conversation_memory.contexts)

        # Count the intents from recent conversations
        intent_counts = {}
        for conv_id in active_conversations:
            messages = conversation_memory.get_messages(conv_id)
            for msg in messages:
                if msg.metadata and "intent_category" in msg.metadata:
                    intent = msg.metadata["intent_category"]
                    intent_counts[intent] = intent_counts.get(intent, 0) + 1

        return {
            "total_conversations": total_conversations,
            "active_conversations_24h": len(active_conversations),
            "intent_distribution": intent_counts,
            "system_health": "operational"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting stats: {str(e)}")

# Endpoint for junior-level ticket processing
@app.post("/api/v1/junior/process-ticket")
async def process_ticket_junior(ticket_text: str):
    """
    JUNIOR LEVEL: A straightforward endpoint that takes ticket text and returns the agent's final action.

    This endpoint meets the Junior level requirement:
    "Wrap the agent in a simple FastAPI endpoint that takes a ticket text and returns the agent's final action"
    """
    try:
        if not ticket_text.strip():
            raise HTTPException(status_code=400, detail="Ticket text cannot be empty")

        # Use the basic agent for junior-level processing
        agent_response = process_ticket_with_basic_agent(ticket_text)

        return {
            "agent_final_action": agent_response,
            "status": "success"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing ticket: {str(e)}")

# Endpoint for mid-level ticket processing
@app.post("/api/v1/mid/process-ticket")
async def process_ticket_mid(ticket_text: str, customer_email: Optional[str] = None):
    try:
        if not ticket_text.strip():
            raise HTTPException(status_code=400, detail="Ticket text cannot be empty")

        # Use the mid-level agent for processing
        result = process_ticket_with_mid_level_agent(ticket_text)

        return {
            "agent_response": result["response"]["response_message"] if result["success"] else "Error occurred",
            "action_taken": result["response"]["action_taken"] if result["success"] else "error",
            "tools_used": result["response"].get("tools_used", []),  # Mid-level doesn't track tools used
            "status": "success" if result["success"] else "error"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing ticket: {str(e)}")


@app.post("/api/v1/senior/process-ticket")
async def process_ticket_senior(ticket_text: str, customer_email: Optional[str] = None):
    """
    SENIOR LEVEL: Endpoint with agent guardrails, validation, and self-correction.

    This endpoint satisfies the Senior-level requirements:
    - Agent guardrails with Pydantic validation
    - Self-correction on validation failures
    - Stateful conversation memory
    - Dynamic prompting with intent classification
    """
    try:
        if not ticket_text.strip():
            raise HTTPException(status_code=400, detail="Ticket text cannot be empty")

        # Use the senior agent (full implementation with guardrails)
        result = process_ticket_with_senior_agent(ticket_text)

        return {
            "agent_response": result["response"]["response_message"] if result["success"] else "Error occurred",
            "action_taken": result["response"]["action_taken"] if result["success"] else "error",
            "tools_used": result["response"].get("tools_used", []),  # Senior doesn't track tools used
            "status": "success" if result["success"] else "error"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing ticket: {str(e)}")


# Health check endpoint
@app.get("/health")
async def health_check():
    """Check if the service is up and running."""
    return {"status": "healthy", "service": "customer-support-triage-agent"}

# Root endpoint with API information
@app.get("/")
async def root():
    """Welcome to the Customer Support Triage Agent API! Here's what you can do:"""
    return {
        "message": "Customer Support Triage Agent API",
        "version": "1.0.0",
        "endpoints": {
            "POST /api/v1/process-ticket": "Process a customer support ticket (Senior Level)",
            "POST /api/v1/senior/process-ticket": "Full agent with guardrails and validation (Senior Level)",
            "POST /api/v1/mid/process-ticket": "LCEL agent with multi-step reasoning (Mid Level)",
            "POST /api/v1/junior/process-ticket": "Simple ticket processing (Junior Level)",
            "POST /api/v1/conversation": "Continue existing conversation",
            "GET /api/v1/conversation/{id}": "Get conversation history",
            "GET /api/v1/stats": "System statistics",
            "GET /health": "Health check"
        }
    }

# Run the app
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)
