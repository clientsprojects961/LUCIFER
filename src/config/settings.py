"""
Settings - Configuration
Application configuration and settings.
"""

# Default settings
DEFAULT_SETTINGS = {
    "llm_model": "llama2",
    "temperature": 0.7,
    "max_tokens": 2048,
}

# Load settings
def load_settings():
    """Load application settings."""
    return DEFAULT_SETTINGS.copy()

