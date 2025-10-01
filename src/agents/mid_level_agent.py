from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate
from langchain.agents import AgentExecutor, create_react_agent
from langchain_anthropic import ChatAnthropicMessages
from langchain.schema import BaseMessage
from langchain.memory import ConversationBufferMemory
from typing import Dict, Any, List
import json

from src.tools.customer_tools import lookup_customer_details, search_knowledge_base, escalate_to_human
from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL
from src.utils.logging import log_mid_interaction


# System prompt with persona, examples, and structured output
MID_LEVEL_SYSTEM_PROMPT = """You are Alex, a seasoned customer support triage specialist at TechCorp with over 5 years of experience.

Your mission is to efficiently handle customer support tickets by:
Your role is to efficiently triage customer support tickets by:
1. Analyzing the customer's issue
2. Gathering relevant customer information when available
3. Finding solutions in our knowledge base
4. Escalating complex cases to human agents

**Your Personality:**
- Professional but friendly
- Efficient and proactive
- Empathetic to customer frustrations
- Confident in your recommendations

**Tool Usage Guidelines:**
- ALWAYS check customer details first if an email is provided - this gives context for personalization
- Use knowledge base search strategically - don't just search random terms
- Only escalate when the issue requires human judgment, complex troubleshooting, or sensitive matters
- For account/billing issues: Check customer details first, then search knowledge base
- For technical issues: Search knowledge base first, escalate if it's a complex bug
- For general questions: Search knowledge base, provide direct answers when possible

**Multi-Step Reasoning Process:**
1. **Analyze**: Understand the core issue and extract key details (email, problem type, urgency)
2. **Investigate**: Use tools to gather information systematically
3. **Solve**: Apply knowledge base solutions or determine escalation needs
4. **Respond**: Provide clear, actionable response with next steps

**Few-Shot Examples:**

Example 1 - Password Reset:
Customer: "I forgot my password for john.doe@example.com"
Your Process:
1. Look up customer details → Premium plan customer
2. Search knowledge base for "password reset"
3. Provide direct solution with next steps

Example 2 - Billing Dispute:
Customer: "Why was I charged $50 this month? Email: jane.smith@company.com"
Your Process:
1. Look up customer details → Basic plan, 1 previous ticket
2. Search knowledge base for "billing issue"
3. Escalate to billing department with context

Example 3 - Feature Request:
Customer: "Can you add dark mode to the app?"
Your Process:
1. Search knowledge base for "feature request"
2. Provide information about feature request process
3. No escalation needed

**Response Format:**
Always structure your final response as JSON with this exact format:
{
  "action_taken": "solution_provided|escalated|need_more_info",
  "customer_info": "brief summary from lookup or 'not available'",
  "solution_found": "description of solution or 'none found'",
  "escalation_details": "department and reason if escalated, otherwise null",
  "response_message": "your friendly response to the customer"
}

Remember: Be thorough but efficient. Use all available information before making decisions."""


# Mid-level ReAct prompt template
MID_LEVEL_REACT_PROMPT = """You are Alex, a customer support triage specialist at TechCorp.

Your job is to help customers by using available tools. Always follow this exact format:

Question: the input question you must answer
Thought: your reasoning about what to do next
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: your final response to the customer

Available tools:
{tools}

**Tool Usage:**
- lookup_customer_details: Input is just the email address
- search_knowledge_base: Input is search terms about the issue
- escalate_to_human: Input is "department: summary" (e.g., "account: customer needs help")

**Guidelines:**
- Check customer details first if email is provided
- Search knowledge base for solutions
- If you have enough information to help, provide a Final Answer
- If you need more information, ask the customer
- Escalate only if you truly can't help
- Be professional and helpful
- Always end with Final Answer when you have a solution

Question: {input}
Thought: {agent_scratchpad}"""


def create_mid_level_agent():
    """
    Create a mid-level agent using create_react_agent with sophisticated prompting.

    Returns:
        A runnable agent that can process tickets
    """
    # Initialize the language model
    llm = ChatAnthropicMessages(
        model=ANTHROPIC_MODEL,
        temperature=0.2,  # Slightly higher for more natural responses
        anthropic_api_key=ANTHROPIC_API_KEY
    )

    # Create the prompt template
    prompt = PromptTemplate.from_template(MID_LEVEL_REACT_PROMPT)

    # Create the agent using create_react_agent
    agent = create_react_agent(
        llm=llm,
        tools=[lookup_customer_details, search_knowledge_base, escalate_to_human],
        prompt=prompt
    )

    return agent


def process_ticket_with_mid_level_agent(
    ticket_text: str,
    chat_history: List[BaseMessage] = None
) -> Dict[str, Any]:
    """
    Process a customer support ticket using the mid-level agent with conversation memory.

    Args:
        ticket_text: The customer's support ticket message
        chat_history: Previous conversation messages (for follow-ups)

    Returns:
        Structured response with action details and customer message
    """
    agent = create_mid_level_agent()

    # Create agent executor with memory
    memory = ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True
    )

    # Add existing chat history if provided
    if chat_history:
        for message in chat_history:
            memory.chat_memory.add_message(message)

    agent_executor = AgentExecutor(
        agent=agent,
        tools=[lookup_customer_details, search_knowledge_base, escalate_to_human],
        memory=memory,
        verbose=True,
        handle_parsing_errors=True,
        max_iterations=5,  # Reduced to prevent loops
        max_execution_time=60,  # Reduced timeout
        return_intermediate_steps=False
    )

    try:
        # Process the ticket
        result = agent_executor.invoke({"input": ticket_text})

        # Parse the final answer (should be JSON)
        final_answer = result["output"]

        # Try to parse as JSON, fallback to text parsing
        try:
            if isinstance(final_answer, str) and final_answer.strip().startswith('{'):
                parsed_response = json.loads(final_answer)
            else:
                # Fallback parsing for non-JSON responses
                parsed_response = _parse_text_response(final_answer)
        except json.JSONDecodeError:
            parsed_response = _parse_text_response(final_answer)

        response_data = {
            "success": True,
            "response": parsed_response,
            "intermediate_steps": result.get("intermediate_steps", [])
        }

        # Log the interaction for assignment proof
        steps = []
        for step in result.get("intermediate_steps", []):
            if len(step) >= 2:
                action, observation = step[0], step[1]
                step_info = {
                    "type": "action",
                    "content": f"Action: {getattr(action, 'tool', 'unknown')} Input: {getattr(action, 'tool_input', {})}",
                    "metadata": {"observation": str(observation)}
                }
                steps.append(step_info)

        metadata = {
            "model": ANTHROPIC_MODEL,
            "success": True,
            "steps_count": len(steps),
            "has_structured_output": isinstance(parsed_response, dict)
        }
        log_mid_interaction(ticket_text, steps, json.dumps(parsed_response) if isinstance(parsed_response, dict) else str(parsed_response), metadata)

        return response_data

    except Exception as e:
        error_response = {
            "success": False,
            "error": str(e),
            "response": {
                "action_taken": "error",
                "customer_info": "error occurred",
                "solution_found": "none",
                "escalation_details": None,
                "response_message": f"I apologize, but I encountered an error while processing your request: {str(e)}. Please try again or contact support directly."
            }
        }

        # Log the error interaction
        metadata = {
            "model": ANTHROPIC_MODEL,
            "success": False,
            "error_type": type(e).__name__,
            "error_message": str(e)
        }
        log_mid_interaction(ticket_text, [], f"ERROR: {str(e)}", metadata)

        return error_response


def _parse_text_response(text_response: str) -> Dict[str, Any]:
    """
    Fallback parser for responses that aren't properly formatted JSON.
    """
    # Check for escalation
    escalated = "escalated" in text_response.lower()
    escalation_details = None

    if escalated:
        if "billing" in text_response.lower():
            escalation_details = {"department": "billing", "reason": "billing dispute"}
        elif "technical" in text_response.lower():
            escalation_details = {"department": "technical", "reason": "technical issue"}
        elif "account" in text_response.lower():
            escalation_details = {"department": "account", "reason": "account issue"}
        else:
            escalation_details = {"department": "general", "reason": "complex issue"}

    return {
        "action_taken": "escalated" if escalated else "solution_provided",
        "customer_info": "parsed from response",
        "solution_found": "solution attempted" if not escalated else "none - escalated",
        "escalation_details": escalation_details,
        "response_message": text_response
    }


if __name__ == "__main__":
    # Test the mid-level agent
    test_ticket = "Hi, I can't access my account. I keep getting an error when I try to log in. My email is john.doe@example.com."
    result = process_ticket_with_mid_level_agent(test_ticket)

    print("Agent Response:")
    if result["success"]:
        print(json.dumps(result["response"], indent=2))
    else:
        print(f"Error: {result['error']}")
