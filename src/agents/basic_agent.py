"""
Welcome to the Basic Customer Support Triage Agent! This agent is designed to meet the Junior Level requirements using LangChain's create_react_agent.

Our goal is to provide friendly and empathetic support to our customers.
"""

from langchain.agents import create_react_agent
from langchain_anthropic import ChatAnthropicMessages
from langchain.prompts import PromptTemplate

from src.tools.customer_tools import lookup_customer_details, search_knowledge_base, escalate_to_human
from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL
from src.utils.logging import log_junior_interaction


# Basic ReAct prompt template for the junior level agent
BASIC_REACT_PROMPT = """
You are a helpful customer support triage agent. Your role is to quickly assist customers by using the available tools.

Available tools:
{tools}

**Decision Flow:**
1. If customer provides email → Use lookup_customer_details
2. If you have customer context → Search knowledge base for solutions
3. If you can solve the issue → Provide solution
4. If you need more info → Ask customer clearly
5. If issue is complex → Escalate to human

**Important Guidelines:**
- Don't repeat the same action if it already failed
- If you can't find customer details, ask for their email
- Use the knowledge base for general account help
- Only escalate if you truly can't help
- Keep responses clear and helpful

**Tool Usage Instructions:**
- lookup_customer_details: Provide just the email address
- search_knowledge_base: Provide search terms related to the issue
- escalate_to_human: Format as "department: summary" (e.g., "account: customer needs password help")

**Response Rules:**
- If you have enough information to help, provide the solution
- If you need more information, ask a specific question
- If the issue requires human judgment, escalate immediately

Follow this exact format:

Question: the input question you must answer
Thought: your reasoning about what to do next
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know what to do
Final Answer: your final response to the customer

Begin!

Question: {input}
Thought: {agent_scratchpad}
"""


def create_basic_agent():
    """
    Create a basic ReAct agent with the three required tools.
    """
    # Initialize the language model
    llm = ChatAnthropicMessages(
        model=ANTHROPIC_MODEL,
        temperature=0.1,  # Low temperature for more predictable responses
        anthropic_api_key=ANTHROPIC_API_KEY
    )

    # Define the tools
    tools = [lookup_customer_details, search_knowledge_base, escalate_to_human]

    # Create the ReAct agent with custom prompt
    prompt = PromptTemplate.from_template(BASIC_REACT_PROMPT)
    agent = create_react_agent(
        llm=llm,
        tools=tools,
        prompt=prompt
    )

    return agent


def process_ticket_with_basic_agent(ticket_text: str) -> str:
    """
    Process a customer support ticket using the basic agent.

    Args:
        ticket_text: The customer's support ticket message

    Returns:
        The agent's response and actions taken
    """
    agent = create_basic_agent()

    # Create an agent executor with increased timeout and iterations
    from langchain.agents import AgentExecutor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=[lookup_customer_details, search_knowledge_base, escalate_to_human],
        verbose=True,
        handle_parsing_errors=True,
        max_iterations=10,  # Increased from 5
        max_execution_time=90  # 90 second timeout
    )

    # Process the ticket
    try:
        result = agent_executor.invoke({"input": ticket_text})
        response = result["output"]

        # Log the interaction for assignment proof
        metadata = {
            "model": ANTHROPIC_MODEL,
            "tools_used": ["lookup_customer_details", "search_knowledge_base", "escalate_to_human"],
            "has_error": "Error code: 404" in response
        }
        log_junior_interaction(ticket_text, response, metadata)

        return response
    except Exception as e:
        error_msg = f"I apologize, but I encountered an error while processing your request: {str(e)}. Please try again or contact support directly."

        # Log the error interaction
        log_junior_interaction(ticket_text, error_msg, {"error": str(e), "model": ANTHROPIC_MODEL})

        return error_msg


if __name__ == "__main__":
    # Test the basic agent
    test_ticket = "Hi, I can't log into my account. My email is john.doe@example.com. Can you help me reset my password?"
    response = process_ticket_with_basic_agent(test_ticket)
    print("Agent Response:")
    print(response)
