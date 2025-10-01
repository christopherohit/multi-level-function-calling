"""
Senior-level customer support triage agent with guardrails and validation.
This implements the Senior Level requirements with validation, self-correction, memory, and dynamic prompting.
"""

from langchain.prompts import PromptTemplate
from langchain.agents import create_react_agent, AgentExecutor
from langchain_anthropic import ChatAnthropicMessages
from langchain.schema import BaseMessage, HumanMessage, AIMessage
from langchain.memory import ConversationBufferMemory
from typing import Dict, Any, List, Optional
import json
import logging

from src.tools.customer_tools import lookup_customer_details, search_knowledge_base, escalate_to_human
from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL
from src.models.validation import validate_tool_call, GuardrailsConfig
from src.utils.logging import log_senior_interaction


# Senior-level ReAct prompt template
SENIOR_REACT_PROMPT = """You are Alex, a senior customer support specialist at TechCorp with 8+ years of experience.

Your expertise includes:
- Deep knowledge of customer service and platform issues
- Complex problem-solving and escalation decisions
- Professional communication and thorough analysis

Available tools:
{tools}

**Tool Usage:**
- lookup_customer_details: Input is just the email address
- search_knowledge_base: Input is specific search terms
- escalate_to_human: Input is "department: summary" (e.g., "billing: urgent payment issue")

**Guidelines:**
- Always check customer details first when email is provided
- Use knowledge base for solutions before escalating
- Only escalate complex issues requiring human judgment
- Be thorough, professional, and helpful
- Reference previous conversation context when applicable

Follow this exact format:

Question: the input question you must answer
Thought: your reasoning about what to do next
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: your final response to the customer

Question: {input}
Thought: {agent_scratchpad}"""


class ValidatingAgentExecutor:
    """
    Custom agent executor with guardrails that validates tool calls before execution
    and allows the agent to self-correct on validation errors.
    """

    def __init__(
        self,
        agent,
        tools,
        memory=None,
        max_iterations=10,
        max_execution_time=90,
        guardrails_config=None
    ):
        self.agent = agent
        self.tools = {tool.name: tool for tool in tools}
        self.memory = memory or ConversationBufferMemory(
            memory_key="chat_history",
            return_messages=True
        )
        self.max_iterations = max_iterations
        self.max_execution_time = max_execution_time
        self.guardrails = guardrails_config or GuardrailsConfig()
        self.logger = logging.getLogger(__name__)

    def invoke(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent with validation guardrails.

        Args:
            inputs: Input dictionary with 'input' key

        Returns:
            Result dictionary with output and intermediate steps
        """
        intermediate_steps = []
        iterations = 0
        correction_attempts = 0

        # Add current input to memory
        self.memory.chat_memory.add_message(HumanMessage(content=inputs["input"]))

        current_input = inputs["input"]

        while iterations < self.max_iterations:
            iterations += 1

            # Prepare agent input with memory
            agent_input = {
                "input": current_input,
                "chat_history": self.memory.chat_memory.messages,
                "intermediate_steps": intermediate_steps
            }

            try:
                # Get agent action
                action = self.agent.invoke(agent_input)

                if hasattr(action, 'tool') and hasattr(action, 'tool_input'):
                    # This is a tool call
                    tool_name = action.tool
                    tool_args = action.tool_input

                    self.logger.info(f"Agent attempting tool call: {tool_name} with args: {tool_args}")

                    # Validate the tool call
                    if self.guardrails.enable_validation:
                        validation_error = validate_tool_call(tool_name, tool_args)

                        if validation_error:
                            # Validation failed - add error to context for self-correction
                            if correction_attempts < self.guardrails.max_correction_attempts:
                                correction_attempts += 1

                                error_message = f"Tool validation failed: {validation_error.error_message}"
                                if validation_error.suggestion:
                                    error_message += f" Suggestion: {validation_error.suggestion}"

                                self.logger.warning(f"Tool validation failed: {error_message}")

                                # Add validation error as intermediate step
                                intermediate_steps.append((action, f"VALIDATION_ERROR: {error_message}"))

                                # Modify input to include validation error for self-correction
                                current_input = f"{current_input}\n\nVALIDATION ERROR: {error_message}\nPlease correct your tool call and try again."

                                continue  # Retry with corrected input
                            else:
                                # Max correction attempts reached
                                final_response = {
                                    "action_taken": "error_max_attempts",
                                    "confidence_level": "low",
                                    "tools_used": [],
                                    "customer_context": "validation errors occurred",
                                    "solution_summary": "unable to execute tools due to validation failures",
                                    "escalation_info": None,
                                    "response_message": "I apologize, but I'm having trouble processing your request due to technical validation issues. Please contact support directly for immediate assistance."
                                }
                                break

                    # Validation passed (or disabled) - execute the tool
                    tool = self.tools.get(tool_name)
                    if not tool:
                        intermediate_steps.append((action, f"ERROR: Tool '{tool_name}' not found"))
                        continue

                    try:
                        tool_result = tool.invoke(tool_args)
                        intermediate_steps.append((action, tool_result))
                        self.logger.info(f"Tool {tool_name} executed successfully")
                    except Exception as e:
                        error_msg = f"Tool execution failed: {str(e)}"
                        intermediate_steps.append((action, error_msg))
                        self.logger.error(f"Tool execution failed: {error_msg}")

                        # Add execution error to context
                        current_input = f"{current_input}\n\nTOOL EXECUTION ERROR: {error_msg}\nPlease adjust your approach."

                else:
                    # This is a final answer
                    final_answer = action.return_values.get("output", str(action.return_values))

                    # Try to parse as JSON
                    try:
                        if isinstance(final_answer, str) and final_answer.strip().startswith('{'):
                            parsed_response = json.loads(final_answer)
                        else:
                            parsed_response = self._create_fallback_response(final_answer, intermediate_steps)
                    except json.JSONDecodeError:
                        parsed_response = self._create_fallback_response(final_answer, intermediate_steps)

                    # Add final response to memory
                    self.memory.chat_memory.add_message(AIMessage(content=json.dumps(parsed_response)))

                    return {
                        "output": json.dumps(parsed_response),
                        "intermediate_steps": intermediate_steps
                    }

            except Exception as e:
                self.logger.error(f"Agent execution error: {str(e)}")
                error_response = {
                    "action_taken": "error",
                    "confidence_level": "low",
                    "tools_used": [],
                    "customer_context": "error occurred",
                    "solution_summary": "system error",
                    "escalation_info": None,
                    "response_message": f"I apologize, but I encountered a system error: {str(e)}. Please contact support directly."
                }
                return {
                    "output": json.dumps(error_response),
                    "intermediate_steps": intermediate_steps
                }

        # Max iterations reached
        fallback_response = {
            "action_taken": "max_iterations_reached",
            "confidence_level": "low",
            "tools_used": [step[0].tool for step in intermediate_steps if hasattr(step[0], 'tool')],
            "customer_context": "processing limit reached",
            "solution_summary": "unable to complete within limits",
            "escalation_info": {"department": "general", "reason": "complex case requiring human review", "priority": "medium"},
            "response_message": "I'm having trouble fully resolving your issue automatically. Let me escalate this to our support team for personalized assistance."
        }

        return {
            "output": json.dumps(fallback_response),
            "intermediate_steps": intermediate_steps
        }

    def _create_fallback_response(self, text_response: str, intermediate_steps: List) -> Dict[str, Any]:
        """Create a structured response from unstructured text."""
        tools_used = [step[0].tool for step in intermediate_steps if hasattr(step[0], 'tool')]

        escalated = "escalated" in text_response.lower() or "escalate" in text_response.lower()

        return {
            "action_taken": "escalated" if escalated else "solution_provided",
            "confidence_level": "medium",
            "tools_used": tools_used,
            "customer_context": "parsed from response",
            "solution_summary": "solution attempted" if not escalated else "escalated to human",
            "escalation_info": {
                "department": "general",
                "reason": "complex issue",
                "priority": "medium"
            } if escalated else None,
            "response_message": text_response
        }


def create_senior_agent():
    """
    Create a senior-level agent using create_react_agent with sophisticated prompting.

    Returns:
        A runnable agent that can process tickets
    """
    # Initialize the language model
    llm = ChatAnthropicMessages(
        model=ANTHROPIC_MODEL,
        temperature=0.3,  # Balanced creativity and consistency
        anthropic_api_key=ANTHROPIC_API_KEY
    )

    # Create the prompt template
    prompt = PromptTemplate.from_template(SENIOR_REACT_PROMPT)

    # Create the agent using create_react_agent
    agent = create_react_agent(
        llm=llm,
        tools=[lookup_customer_details, search_knowledge_base, escalate_to_human],
        prompt=prompt
    )

    return agent


def _create_fallback_response(text_response: str, intermediate_steps: List = None) -> Dict[str, Any]:
    """
    Fallback parser for responses that aren't properly formatted JSON.
    """
    if intermediate_steps is None:
        intermediate_steps = []

    # Check for escalation
    escalated = "escalated" in text_response.lower() or "escalate" in text_response.lower()
    escalation_details = None

    if escalated:
        if "billing" in text_response.lower():
            escalation_details = {"department": "billing", "reason": "billing issue"}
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


def process_ticket_with_senior_agent(
    ticket_text: str,
    chat_history: List[BaseMessage] = None
) -> Dict[str, Any]:
    """
    Process a customer support ticket using the senior agent with memory.

    Args:
        ticket_text: The customer's support ticket message
        chat_history: Previous conversation messages (for follow-ups)

    Returns:
        Structured response with action details and customer message
    """
    agent = create_senior_agent()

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

        # Parse the final answer
        final_answer = result["output"]

        # Try to parse as JSON, fallback to text parsing
        try:
            if isinstance(final_answer, str) and final_answer.strip().startswith('{'):
                parsed_response = json.loads(final_answer)
            else:
                # Fallback parsing for non-JSON responses
                parsed_response = _create_fallback_response(final_answer, [])
        except json.JSONDecodeError:
            parsed_response = _create_fallback_response(final_answer, [])

        response_data = {
            "success": True,
            "response": parsed_response
        }
        log_senior_interaction(ticket_text, [], final_answer, {"model": ANTHROPIC_MODEL, "success": True})

        return response_data

    except Exception as e:
        error_response = {
            "success": False,
            "error": str(e),
            "response": {
                "action_taken": "system_error",
                "response_message": f"A system error occurred: {str(e)}. Please contact support."
            }
        }

        # Log the error interaction
        metadata = {
            "model": ANTHROPIC_MODEL,
            "success": False,
            "error_type": type(e).__name__,
            "error_message": str(e)
        }
        log_senior_interaction(ticket_text, [], f"ERROR: {str(e)}", metadata)

        return error_response


if __name__ == "__main__":
    # Test the senior agent with validation
    test_ticket = "I need help with my billing. I see an extra charge of $29.99. Email: invalid-email"  # Intentional validation error
    result = process_ticket_with_senior_agent(test_ticket)

    print("Senior Agent Response:")
    print(json.dumps(result, indent=2))
