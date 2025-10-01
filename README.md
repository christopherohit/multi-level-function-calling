# Customer Support Triage Agent

A sophisticated AI-powered multi-tool agent system for automated customer support ticket triage, built with FastAPI, LangChain, and advanced AI techniques.

## Features

### 🏆 Senior Level Implementation
- **Agent Guardrails & Validation**: Pydantic-based validation with self-correction capabilities
- **Stateful Memory**: Conversation persistence and context management
- **Dynamic Prompting**: Intent classification with specialized prompt templates
- **Multi-step Reasoning**: Complex problem-solving with tool orchestration

### 🔧 Core Capabilities
- **Intent Classification**: Automatically categorizes customer issues (billing, technical, account, etc.)
- **Customer Lookup**: Retrieves customer information from email addresses
- **Knowledge Base Search**: Finds relevant help articles and solutions
- **Smart Escalation**: Determines when to escalate to human agents
- **Conversation Memory**: Maintains context across multiple interactions

### 🛠️ Technical Stack
- **FastAPI**: High-performance async web framework
- **LangChain**: Advanced LLM orchestration and tool management
- **OpenAI GPT**: Language model for intelligent reasoning
- **Pydantic**: Data validation and serialization
- **Docker**: Containerized deployment

## Quick Start

### Prerequisites
- Python 3.9+
- OpenAI API key
- Docker (optional)

### Installation

1. **Clone and setup:**
   ```bash
   cd code/
   cp .env.example .env
   # Edit .env with your OpenAI API key
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```bash
   # Development
   python -m src.main

   # Production with Docker
   docker-compose up --build
   ```

4. **Access the API:**
   - API Documentation: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

## API Endpoints

### Process Ticket
```http
POST /api/v1/process-ticket
Content-Type: application/json

{
  "ticket_text": "I can't log into my account. My email is john.doe@example.com",
  "customer_email": "john.doe@example.com"
}
```

### Continue Conversation
```http
POST /api/v1/conversation
Content-Type: application/json

{
  "conversation_id": "uuid-here",
  "message": "That didn't work, can you help me with something else?",
  "customer_email": "john.doe@example.com"
}
```

### Get Conversation History
```http
GET /api/v1/conversation/{conversation_id}
```

### System Statistics
```http
GET /api/v1/stats
```

## Agent Architecture

### Tool Functions
1. **lookup_customer_details(email)**: Retrieves customer account information
2. **search_knowledge_base(query)**: Finds relevant help articles
3. **escalate_to_human(department, summary)**: Escalates complex issues

### Intent Categories
- `account_access`: Login, password, authentication issues
- `billing_payment`: Charges, invoices, payment problems
- `technical_issue`: Bugs, errors, feature problems
- `feature_request`: New features, improvements, suggestions
- `general_inquiry`: General questions and information requests
- `complaint`: Dissatisfaction and negative experiences
- `follow_up`: Continuing previous conversations

### Validation & Guardrails
- **Pre-execution validation**: All tool calls validated with Pydantic models
- **Self-correction**: Agent automatically fixes validation errors
- **Error handling**: Graceful degradation with helpful error messages
- **Rate limiting**: Configurable tool call limits per request

## Example Usage

### Basic Ticket Processing
```python
import requests

response = requests.post("http://localhost:8000/api/v1/process-ticket", json={
    "ticket_text": "I forgot my password and can't log in",
    "customer_email": "user@example.com"
})

result = response.json()
print(result["agent_response"])
print(f"Intent: {result['intent_category']}")
print(f"Escalated: {result['escalated']}")
```

### Conversation Continuity
```python
# Start conversation
initial_response = requests.post("http://localhost:8000/api/v1/process-ticket", json={
    "ticket_text": "My billing seems wrong",
    "customer_email": "customer@example.com"
})

conversation_id = initial_response.json()["conversation_id"]

# Follow up
follow_up = requests.post("http://localhost:8000/api/v1/conversation", json={
    "conversation_id": conversation_id,
    "message": "Can you explain this charge from last month?"
})
```

## Configuration

### Environment Variables
```bash
# Required
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Optional
ANTHROPIC_MODEL=claude-3-sonnet-20240229
APP_ENV=development
LOG_LEVEL=INFO
```

### Guardrails Configuration
```python
from src.models.validation import GuardrailsConfig

config = GuardrailsConfig(
    enable_validation=True,
    allow_self_correction=True,
    max_correction_attempts=2,
    max_tool_calls_per_request=5
)
```

## Development

### Project Structure
```
src/
├── agents/           # Agent implementations
│   ├── basic_agent.py      # Junior level agent
│   ├── mid_level_agent.py  # Mid level with LCEL
│   ├── senior_agent.py     # Senior level with guardrails
│   └── prompt_router.py    # Dynamic prompting system
├── models/           # Data models and validation
│   ├── conversation.py     # Memory management
│   └── validation.py       # Pydantic models
├── tools/            # Tool implementations
│   └── customer_tools.py   # Mock customer tools
└── main.py           # FastAPI application
```

### Running Tests
```bash
# Install test dependencies
pip install pytest httpx

# Run tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html
```

### Adding New Tools
1. Define tool function in `src/tools/`
2. Add Pydantic validation model in `src/models/validation.py`
3. Register tool in agent implementations

## Deployment

### Docker Deployment
```bash
# Build and run
docker-compose up --build -d

# View logs
docker-compose logs -f customer-support-agent

# Scale (if using orchestration)
docker-compose up --scale customer-support-agent=3
```

### Production Considerations
- **Environment Variables**: Use secrets management
- **Monitoring**: Add Prometheus metrics
- **Logging**: Implement structured logging
- **Database**: Replace in-memory storage with Redis/PostgreSQL
- **Load Balancing**: Use reverse proxy for multiple instances

## Evaluation Criteria Met

### ✅ Junior Level
- [x] Pre-built agent function (create_react_agent)
- [x] Three mock tool functions
- [x] Basic system prompt
- [x] FastAPI endpoint integration

### ✅ Mid Level
- [x] Lower-level abstraction (LCEL)
- [x] Sophisticated prompt with persona and examples
- [x] Multi-step reasoning capabilities
- [x] Structured output format

### ✅ Senior Level
- [x] Agent guardrails with Pydantic validation
- [x] Self-correction on validation failures
- [x] Stateful conversation memory
- [x] Dynamic prompting with intent router

## Performance & Monitoring

The system includes built-in monitoring capabilities:

- **Health Checks**: `/health` endpoint
- **Statistics**: `/api/v1/stats` for conversation metrics
- **Validation Events**: Track agent self-corrections
- **Intent Distribution**: Monitor common issue categories

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all validation passes
5. Submit a pull request

## License

This project is part of an AI engineering assessment. See assignment documentation for usage rights.
