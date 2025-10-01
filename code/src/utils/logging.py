"""
Logging utility for saving agent interactions as proof for assignment submission.
Saves detailed logs of agent reasoning, tool usage, and responses.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
import os


class AgentLogger:
    """
    Logs agent interactions for assignment submission proof.
    Saves to dialogue_logs directory with timestamped filenames.
    """

    def __init__(self, log_type: str = "agent_interaction", base_dir: str = None):
        """
        Initialize the logger.

        Args:
            log_type: Type of log (e.g., "junior_agent", "mid_level_agent", "senior_agent")
            base_dir: Base directory for logs (defaults to dialogue_logs relative to project root)
        """
        if base_dir is None:
            # Find the project root (where dialogue_logs is located)
            current_path = Path(__file__).resolve()
            project_root = current_path.parent.parent.parent.parent  # Go up to Repository Structure
            self.base_dir = project_root / "dialogue_logs"
        else:
            self.base_dir = Path(base_dir)

        self.log_type = log_type
        self.interaction_data = []
        self.session_start = datetime.now()

        # Ensure directory exists
        self.base_dir.mkdir(exist_ok=True)

    def start_interaction(self, agent_level: str, user_input: str, metadata: Optional[Dict[str, Any]] = None):
        """Start logging a new interaction."""
        interaction = {
            "timestamp": self.session_start.isoformat(),
            "agent_level": agent_level,
            "user_input": user_input,
            "metadata": metadata or {},
            "steps": [],
            "final_response": None,
            "duration_seconds": None,
            "status": "in_progress"
        }

        self.interaction_data.append(interaction)
        return len(self.interaction_data) - 1  # Return interaction index

    def log_step(self, interaction_idx: int, step_type: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        """Log a step in the agent interaction."""
        if interaction_idx >= len(self.interaction_data):
            return

        step = {
            "timestamp": datetime.now().isoformat(),
            "step_type": step_type,  # "thought", "action", "observation", "tool_call", etc.
            "content": content,
            "metadata": metadata or {}
        }

        self.interaction_data[interaction_idx]["steps"].append(step)

    def log_tool_usage(self, interaction_idx: int, tool_name: str, tool_input: Dict[str, Any], tool_output: str):
        """Log tool usage with input and output."""
        self.log_step(
            interaction_idx,
            "tool_usage",
            f"Tool: {tool_name}, Input: {tool_input}, Output: {tool_output}",
            {
                "tool_name": tool_name,
                "tool_input": tool_input,
                "tool_output": tool_output
            }
        )

    def log_final_response(self, interaction_idx: int, response: str, status: str = "completed"):
        """Log the final agent response."""
        if interaction_idx >= len(self.interaction_data):
            return

        end_time = datetime.now()
        duration = (end_time - self.session_start).total_seconds()

        self.interaction_data[interaction_idx].update({
            "final_response": response,
            "status": status,
            "duration_seconds": duration,
            "end_timestamp": end_time.isoformat()
        })

    def save_log(self, interaction_idx: int = 0, custom_filename: Optional[str] = None) -> str:
        """Save the interaction log to file."""
        if interaction_idx >= len(self.interaction_data):
            return ""

        interaction = self.interaction_data[interaction_idx]

        # Generate filename
        if custom_filename:
            filename = custom_filename
        else:
            timestamp = self.session_start.strftime("%Y%m%d_%H%M%S")
            level = interaction["agent_level"].replace("_", "").lower()
            filename = f"{timestamp}_{level}_agent_interaction.md"

        filepath = self.base_dir / filename

        # Create markdown content
        content = self._generate_markdown_log(interaction, filename)

        # Save to file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"📝 Log saved to: {filepath}")
        return str(filepath)

    def _generate_markdown_log(self, interaction: Dict[str, Any], filename: str) -> str:
        """Generate markdown formatted log."""
        lines = []
        lines.append(f"# Agent Interaction Log: {filename}")
        lines.append("")

        # Header info
        lines.append("## Session Information")
        lines.append(f"- **Timestamp**: {interaction['timestamp']}")
        lines.append(f"- **Agent Level**: {interaction['agent_level']}")
        lines.append(f"- **Status**: {interaction['status']}")
        if interaction.get('duration_seconds'):
            lines.append(f"- **Duration**: {interaction['duration_seconds']:.1f} seconds")
        lines.append("")

        # User input
        lines.append("## User Input")
        lines.append(f"```\n{interaction['user_input']}\n```")
        lines.append("")

        # Metadata
        if interaction.get('metadata'):
            lines.append("## Metadata")
            for key, value in interaction['metadata'].items():
                lines.append(f"- **{key}**: {value}")
            lines.append("")

        # Interaction steps
        if interaction.get('steps'):
            lines.append("## Agent Reasoning Steps")
            lines.append("")

            for i, step in enumerate(interaction['steps'], 1):
                lines.append(f"### Step {i}: {step['step_type'].title()}")
                lines.append(f"**Timestamp**: {step['timestamp']}")
                lines.append("")

                # Format content based on step type
                if step['step_type'] == 'tool_usage':
                    metadata = step.get('metadata', {})
                    lines.append(f"**Tool**: {metadata.get('tool_name', 'Unknown')}")
                    lines.append(f"**Input**: {metadata.get('tool_input', {})}")
                    lines.append("**Output**:")
                    lines.append(f"```\n{metadata.get('tool_output', 'No output')}\n```")
                else:
                    lines.append(f"```\n{step['content']}\n```")

                lines.append("")

        # Final response
        if interaction.get('final_response'):
            lines.append("## Final Response")
            lines.append(f"```\n{interaction['final_response']}\n```")
            lines.append("")

        # Footer
        lines.append("---")
        lines.append("*This log was automatically generated for assignment submission proof.*")
        lines.append(f"*Generated on: {datetime.now().isoformat()}*")

        return "\n".join(lines)


# Global logger instances
junior_logger = AgentLogger("junior_agent")
mid_logger = AgentLogger("mid_level_agent")
senior_logger = AgentLogger("senior_agent")


def log_junior_interaction(user_input: str, response: str, metadata: Optional[Dict[str, Any]] = None) -> str:
    """Log a junior level agent interaction."""
    idx = junior_logger.start_interaction("junior", user_input, metadata)
    junior_logger.log_final_response(idx, response)
    return junior_logger.save_log(idx)


def log_mid_interaction(user_input: str, steps: List[Dict[str, Any]], response: str, metadata: Optional[Dict[str, Any]] = None) -> str:
    """Log a mid-level agent interaction with steps."""
    idx = mid_logger.start_interaction("mid_level", user_input, metadata)

    for step in steps:
        mid_logger.log_step(idx, step.get('type', 'step'), step.get('content', ''), step.get('metadata'))

    mid_logger.log_final_response(idx, response)
    return mid_logger.save_log(idx)


def log_senior_interaction(user_input: str, steps: List[Dict[str, Any]], response: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None) -> str:
    """Log a senior-level agent interaction."""
    idx = senior_logger.start_interaction("senior", user_input, metadata)

    for step in steps:
        senior_logger.log_step(idx, step.get('type', 'step'), step.get('content', ''), step.get('metadata'))

    # Convert response dict to string for logging
    response_str = json.dumps(response, indent=2) if isinstance(response, dict) else str(response)
    senior_logger.log_final_response(idx, response_str)
    return senior_logger.save_log(idx)


# Test the logging system
if __name__ == "__main__":
    # Test logging
    test_logger = AgentLogger("test")
    idx = test_logger.start_interaction("test_agent", "Test user input", {"test": True})
    test_logger.log_step(idx, "thought", "I am thinking about how to help")
    test_logger.log_tool_usage(idx, "lookup_customer_details", {"email": "test@example.com"}, "Customer found")
    test_logger.log_final_response(idx, "Here is your help!")
    filepath = test_logger.save_log(idx, "test_agent_interaction.md")
    print(f"Test log saved to: {filepath}")
