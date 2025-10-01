#!/usr/bin/env python3
"""
Basic test script for the customer support triage agent.
Run this to verify the system is working correctly.
"""

import os
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_basic_agent():
    """Test the basic agent functionality."""
    print("🧪 Testing Basic Agent...")

    try:
        from src.agents.basic_agent import process_ticket_with_basic_agent

        # Test with a simple ticket
        ticket = "I can't log into my account with email john.doe@example.com"
        response = process_ticket_with_basic_agent(ticket)

        print(f"✅ Basic agent response: {response[:100]}...")
        return True
    except Exception as e:
        print(f"❌ Basic agent test failed: {e}")
        return False

def test_prompt_router():
    """Test the prompt routing system."""
    print("🧪 Testing Prompt Router...")

    try:
        from src.agents.prompt_router import PromptRouter, IntentCategory

        router = PromptRouter()
        intent, prompt = router.route_request(
            "I have a billing question about my recent charge"
        )

        print(f"✅ Intent classified as: {intent.value}")
        print(f"✅ Prompt template loaded: {type(prompt).__name__}")
        return True
    except Exception as e:
        print(f"❌ Prompt router test failed: {e}")
        return False

def test_validation():
    """Test the validation system."""
    print("🧪 Testing Validation System...")

    try:
        from src.models.validation import validate_tool_call, CustomerLookupRequest

        # Test valid request
        valid_result = validate_tool_call("lookup_customer_details", {"email": "test@example.com"})
        assert valid_result is None, "Valid request should pass validation"

        # Test invalid request
        invalid_result = validate_tool_call("lookup_customer_details", {"email": "invalid-email"})
        assert invalid_result is not None, "Invalid request should fail validation"

        print("✅ Validation system working correctly")
        return True
    except Exception as e:
        print(f"❌ Validation test failed: {e}")
        return False

def test_conversation_memory():
    """Test the conversation memory system."""
    print("🧪 Testing Conversation Memory...")

    try:
        from src.models.conversation import conversation_memory

        # Create a conversation
        conv_id = conversation_memory.create_conversation("Test message")

        # Add a response
        conversation_memory.add_message(conv_id, "assistant", "Test response")

        # Retrieve messages
        messages = conversation_memory.get_messages(conv_id)

        assert len(messages) == 2, "Should have 2 messages"
        assert messages[0].role == "human", "First message should be human"
        assert messages[1].role == "assistant", "Second message should be assistant"

        print("✅ Conversation memory working correctly")
        return True
    except Exception as e:
        print(f"❌ Conversation memory test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("🚀 Starting Customer Support Agent Tests\n")

    # Check for OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  Warning: OPENAI_API_KEY not set. Some tests may fail.")
        print("   Set your API key in .env file or environment variables.\n")

    tests = [
        ("Basic Agent", test_basic_agent),
        ("Prompt Router", test_prompt_router),
        ("Validation System", test_validation),
        ("Conversation Memory", test_conversation_memory),
    ]

    passed = 0
    total = len(tests)

    for test_name, test_func in tests:
        print(f"Running {test_name}...")
        try:
            if test_func():
                passed += 1
                print("✅ PASSED\n")
            else:
                print("❌ FAILED\n")
        except Exception as e:
            print(f"❌ FAILED with exception: {e}\n")

    print(f"📊 Test Results: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All tests passed! The system is ready to use.")
        print("\nTo start the API server:")
        print("  python -m src.main")
        print("\nTo use with Docker:")
        print("  docker-compose up --build")
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
        print("   Make sure you have set OPENAI_API_KEY in your environment.")

    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
