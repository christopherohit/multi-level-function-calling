"""
Multi-Tool Agent Implementation
AI Engineer Take-Home Assignment - Part 2
"""

import json
import re
import subprocess
import os
import sys
from typing import Dict, List, Any, Optional
from datetime import datetime


class Tool:
    """Base class for tools that the agent can use."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute the tool with given parameters."""
        raise NotImplementedError("Subclasses must implement execute method")

    def get_schema(self) -> Dict[str, Any]:
        """Return the tool schema for function calling."""
        raise NotImplementedError("Subclasses must implement get_schema method")


class FileOperationsTool(Tool):
    """Tool for file operations like reading, writing, and searching."""

    def __init__(self):
        super().__init__(
            "file_operations",
            "Perform file operations including reading, writing, and searching files"
        )

    def execute(self, operation: str, file_path: str, **kwargs) -> Dict[str, Any]:
        """Execute file operations."""
        try:
            if operation == "read":
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                return {"success": True, "content": content}

            elif operation == "write":
                content = kwargs.get("content", "")
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return {"success": True, "message": f"File written to {file_path}"}

            elif operation == "search":
                pattern = kwargs.get("pattern", "")
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                matches = re.findall(pattern, content)
                return {"success": True, "matches": matches}

            else:
                return {"success": False, "error": f"Unknown operation: {operation}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": ["read", "write", "search"],
                        "description": "The file operation to perform"
                    },
                    "file_path": {
                        "type": "string",
                        "description": "Path to the file"
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write (for write operation)"
                    },
                    "pattern": {
                        "type": "string",
                        "description": "Search pattern (for search operation)"
                    }
                },
                "required": ["operation", "file_path"]
            }
        }


class TerminalCommandTool(Tool):
    """Tool for executing terminal commands."""

    def __init__(self):
        super().__init__(
            "terminal_command",
            "Execute terminal commands on the system"
        )

    def execute(self, command: str, **kwargs) -> Dict[str, Any]:
        """Execute a terminal command."""
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            return {
                "success": True,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Command timed out"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The terminal command to execute"
                    }
                },
                "required": ["command"]
            }
        }


class SearchTool(Tool):
    """Tool for searching files and directories."""

    def __init__(self):
        super().__init__(
            "search",
            "Search for files and patterns in the codebase"
        )

    def execute(self, pattern: str, path: str = ".", **kwargs) -> Dict[str, Any]:
        """Search for patterns in files."""
        try:
            result = subprocess.run(
                ["grep", "-r", pattern, path],
                capture_output=True,
                text=True
            )
            return {
                "success": True,
                "matches": result.stdout.strip().split('\n') if result.stdout else []
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "The search pattern to look for"
                    },
                    "path": {
                        "type": "string",
                        "description": "Path to search in (defaults to current directory)"
                    }
                },
                "required": ["pattern"]
            }
        }


class MultiToolAgent:
    """A multi-tool agent that can use various tools to accomplish tasks."""

    def __init__(self):
        self.tools = {
            "file_operations": FileOperationsTool(),
            "terminal_command": TerminalCommandTool(),
            "search": SearchTool()
        }
        self.conversation_history = []
        self.max_iterations = 10

    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Get schemas for all available tools."""
        return [tool.get_schema() for tool in self.tools.values()]

    def parse_tool_call(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse tool call from agent response."""
        # Look for function call format in the response
        tool_call_pattern = r'<xai:function_call name="([^"]+)">(.*?)</xai:function_call'
        match = re.search(tool_call_pattern, response, re.DOTALL)

        if match:
            tool_name = match.group(1)
            params_str = match.group(2)

            # Parse parameters
            params = {}
            param_pattern = r'<parameter name="([^"]+)">(.*?)</parameter'
            param_matches = re.findall(param_pattern, params_str, re.DOTALL)

            for param_name, param_value in param_matches:
                params[param_name] = param_value.strip()

            return {
                "tool_name": tool_name,
                "parameters": params
            }

        return None

    def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool with given parameters."""
        if tool_name not in self.tools:
            return {"success": False, "error": f"Tool {tool_name} not found"}

        tool = self.tools[tool_name]
        return tool.execute(**parameters)

    def generate_response(self, user_query: str, context: str = "") -> str:
        """Generate a response to the user query using available tools."""

        # Add user query to conversation history
        self.conversation_history.append({"role": "user", "content": user_query})

        # Simple reasoning loop
        iteration = 0
        current_context = context

        while iteration < self.max_iterations:
            iteration += 1

            # Create prompt for the agent
            prompt = self._create_agent_prompt(user_query, current_context)

            # In a real implementation, this would call an LLM
            # For now, we'll use a simple rule-based approach
            response = self._simple_agent_response(prompt)

            # Check if response contains a tool call
            tool_call = self.parse_tool_call(response)

            if tool_call:
                # Execute the tool
                result = self.execute_tool(tool_call["tool_name"], tool_call["parameters"])

                # Add tool result to context
                current_context += f"\nTool result: {json.dumps(result, indent=2)}"

                # If tool execution was successful and we have enough information, break
                if result.get("success", False):
                    if self._should_stop_iteration(result, user_query):
                        break
            else:
                # No tool call, treat as final answer
                break

        # Generate final response
        final_response = self._generate_final_response(user_query, current_context)

        # Add to conversation history
        self.conversation_history.append({"role": "assistant", "content": final_response})

        return final_response

    def _create_agent_prompt(self, user_query: str, context: str) -> str:
        """Create a prompt for the agent."""
        tools_info = "\n".join([
            f"- {tool['name']}: {tool['description']}"
            for tool in self.get_available_tools()
        ])

        return f"""You are a multi-tool AI agent. You have access to the following tools:

{tools_info}

Current context: {context}

User query: {user_query}

Think step by step about what tools you need to use to answer this query. If you need to use a tool, respond with a tool call in the exact format:
<xai:function_call name="tool_name">
<parameter name="param1">value1</parameter>
</xai:function_call>"""
