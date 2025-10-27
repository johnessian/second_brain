import os
import logging
from openai import OpenAI, OpenAIError
from typing import Optional
from backend.prompts import Prompts

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Configuration ---
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SUMMARY_MODEL = os.getenv("SUMMARY_MODEL", "gpt-3.5-turbo")
MAX_SUMMARY_TOKENS = int(os.getenv("MAX_SUMMARY_TOKENS", "150"))

# --- OpenAI Client Initialization ---
_openai_client = None
if OPENAI_API_KEY:
    try:
        _openai_client = OpenAI(api_key=OPENAI_API_KEY)
        logger.info("OpenAI client initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize OpenAI client: {e}", exc_info=True)
        _openai_client = None
else:
    logger.warning("OPENAI_API_KEY environment variable not set. Summarization feature will be disabled.")

def generate_summary(full_transcript_text: str) -> Optional[str]:
    """
    Generates an executive summary for the given transcript text using OpenAI API.

    Args:
        full_transcript_text: The complete transcript text.

    Returns:
        The generated summary string, or None if summarization fails or is disabled.
    """
    if not _openai_client:
        logger.error("OpenAI client is not available. Cannot generate summary.")
        return None

    if not full_transcript_text:
        logger.warning("Cannot generate summary for empty transcript.")
        return None

    try:
        logger.info(f"Requesting summary from OpenAI model '{SUMMARY_MODEL}'...")
        
        # Get messages from the centralized prompts
        messages = Prompts.get_summarization_messages(full_transcript_text)
        
        # Create base parameters for all models
        params = {
            "model": SUMMARY_MODEL,
            "messages": messages
        }

        # Add model-specific parameters based on OpenAI's model families
        if SUMMARY_MODEL in ["o1", "o1-mini", "o1-preview"]:
            # OpenAI's o1 models use max_completion_tokens and don't support temperature
            params["max_completion_tokens"] = MAX_SUMMARY_TOKENS
        else:
            # GPT-3.5, GPT-4, and other models use max_tokens and support temperature
            params["max_tokens"] = MAX_SUMMARY_TOKENS
            params["temperature"] = 0.5
            params["n"] = 1
            params["stop"] = None

        logger.info(f"Using parameters for OpenAI model {SUMMARY_MODEL}: {params}")
        response = _openai_client.chat.completions.create(**params)
        summary = response.choices[0].message.content.strip()
        logger.info("Summary generated successfully.")
        return summary

    except OpenAIError as e:
        logger.error(f"OpenAI API error during summarization: {e}", exc_info=True)
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred during summarization: {e}", exc_info=True)
        return None

def generate_title(full_transcript_text: str) -> Optional[str]:
    """
    Generates a descriptive title for the given transcript text using OpenAI API.

    Args:
        full_transcript_text: The complete transcript text.

    Returns:
        The generated title string, or None if title generation fails or is disabled.
    """
    if not _openai_client:
        logger.error("OpenAI client is not available. Cannot generate title.")
        return None

    if not full_transcript_text:
        logger.warning("Cannot generate title for empty transcript.")
        return None

    # If transcript is too short, it might not have enough content for a meaningful title
    if len(full_transcript_text.split()) < 10:
        logger.warning("Transcript too short for meaningful title generation.")
        return None

    try:
        logger.info(f"Requesting title generation from OpenAI model '{SUMMARY_MODEL}'...")
        
        # Get messages from the centralized prompts
        messages = Prompts.get_title_generation_messages(full_transcript_text)
        
        # Create base parameters for all models
        params = {
            "model": SUMMARY_MODEL,
            "messages": messages
        }

        # Add model-specific parameters based on OpenAI's model families
        if SUMMARY_MODEL in ["o1", "o1-mini", "o1-preview"]:
            # OpenAI's o1 models use max_completion_tokens and don't support temperature
            params["max_completion_tokens"] = MAX_SUMMARY_TOKENS  # Shorter for titles
        else:
            # GPT-3.5, GPT-4, and other models use max_tokens and support temperature
            params["max_tokens"] = MAX_SUMMARY_TOKENS  # Shorter for titles
            params["temperature"] = 0.7  # Slightly more creative for titles
            params["n"] = 1
            params["stop"] = None

        logger.info(f"Using parameters for OpenAI model {SUMMARY_MODEL}: {params}")
        response = _openai_client.chat.completions.create(**params)
        title = response.choices[0].message.content.strip()
        # Remove any quotes that might be in the response
        title = title.strip('"\'')
        
        # Check if title is empty or just whitespace
        if not title or title.strip() == "":
            logger.warning("OpenAI returned an empty title.")
            return None
            
        logger.info(f"Title generated successfully: {title}")
        return title

    except OpenAIError as e:
        logger.error(f"OpenAI API error during title generation: {e}", exc_info=True)
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred during title generation: {e}", exc_info=True)
        return None

# Example Usage (for testing - requires OPENAI_API_KEY env var)
if __name__ == '__main__':
    if not OPENAI_API_KEY:
        print("Skipping summarization example: OPENAI_API_KEY not set.")
    else:
        test_transcript = """
        Speaker A: Good morning everyone. Let's kick off the project update meeting.
        Speaker B: Morning. First item, the UI design is almost complete. We need final sign-off by Wednesday.
        Speaker A: Okay, I'll review it this afternoon. What about the backend integration?
        Speaker C: We hit a snag with the authentication API. It's taking longer than expected.
        Speaker B: Can we get an estimate for the delay?
        Speaker C: Probably 2-3 days extra work.
        Speaker A: Alright, let's factor that in. Thanks for the update.
        """
        print("Generating summary for test transcript...")
        summary = generate_summary(test_transcript)
        if summary:
            print("\nGenerated Summary:")
            print(summary)
        else:
            print("\nSummary generation failed.")
            
        print("\nGenerating title for test transcript...")
        title = generate_title(test_transcript)
        if title:
            print("\nGenerated Title:")
            print(title)
        else:
            print("\nTitle generation failed.")
