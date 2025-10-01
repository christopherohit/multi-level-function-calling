"""
Configuration settings for the customer support triage agent.
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Anthropic Configuration
ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

# Application Configuration
APP_ENV: str = os.getenv("APP_ENV", "development")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

# Validate required configuration
if not ANTHROPIC_API_KEY and APP_ENV != "test":
    raise ValueError("ANTHROPIC_API_KEY environment variable is required")
