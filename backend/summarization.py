import os
import logging
from openai import OpenAI, OpenAIError
from typing import Optional, Tuple
from backend.prompts import Prompts
from backend.config import settings
from backend.services.metrics_service import calculate_cost, MetricsService
from backend.database import SessionLocal

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Configuration ---
# NOTE: Using centralized config from settings instead of os.getenv
OPENAI_API_KEY = settings.OPENAI_API_KEY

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

def generate_summary(
    full_transcript_text: str,
    model: Optional[str] = None,
    max_tokens: Optional[int] = None
) -> Tuple[Optional[str], float]:
    """
    Generates an executive summary for the given transcript text using OpenAI API.

    Args:
        full_transcript_text: The complete transcript text.
        model: Optional model override (uses settings.SUMMARY_MODEL if None)
        max_tokens: Optional max_tokens override (uses settings.MAX_SUMMARY_TOKENS if None)

    Returns:
        Tuple of (summary_text, cost_usd):
        - summary_text: The generated summary string, or None if summarization fails
        - cost_usd: The cost in USD (0.0 if failed)
    """
    if not _openai_client:
        logger.error("OpenAI client is not available. Cannot generate summary.")
        return None, 0.0

    if not full_transcript_text:
        logger.warning("Cannot generate summary for empty transcript.")
        return None, 0.0

    # Use provided model or fall back to config default
    selected_model = model or settings.SUMMARY_MODEL
    selected_max_tokens = max_tokens or settings.MAX_SUMMARY_TOKENS

    try:
        logger.info(f"Requesting summary from OpenAI model '{selected_model}'...")

        # Get messages from the centralized prompts
        messages = Prompts.get_summarization_messages(full_transcript_text)

        # Create base parameters for all models
        params = {
            "model": selected_model,
            "messages": messages
        }

        # Add model-specific parameters based on OpenAI's model families
        if selected_model in ["o1", "o1-mini", "o1-preview", "o3", "o3-mini", "o4-mini"]:
            # OpenAI's o-series models use max_completion_tokens and don't support temperature
            params["max_completion_tokens"] = selected_max_tokens
        else:
            # GPT-3.5, GPT-4, and other models use max_tokens and support temperature
            params["max_tokens"] = selected_max_tokens
            params["temperature"] = 0.5
            params["n"] = 1
            params["stop"] = None

        logger.info(f"Using parameters for OpenAI model {selected_model}: {params}")
        response = _openai_client.chat.completions.create(**params)

        # Extract summary
        summary = response.choices[0].message.content.strip()

        # Calculate cost from token usage
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = calculate_cost(selected_model, input_tokens, output_tokens)

        # Record API usage metrics (Phase 8)
        db = None
        try:
            db = SessionLocal()
            metrics_service = MetricsService(db)
            metrics_service.record_api_usage(
                service="openai",
                endpoint=f"chat/{selected_model}",
                tokens=input_tokens + output_tokens,
                cost=cost,
                metadata={
                    "model": selected_model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "operation": "summary"
                }
            )
        except Exception as e:
            if db:
                db.rollback()
            logger.error(f"Failed to record API usage metrics: {e}")
        finally:
            if db:
                db.close()

        logger.info(f"Summary generated successfully. Cost: ${cost:.6f}")
        return summary, cost

    except OpenAIError as e:
        logger.error(f"OpenAI API error during summarization: {e}", exc_info=True)
        return None, 0.0
    except Exception as e:
        logger.error(f"An unexpected error occurred during summarization: {e}", exc_info=True)
        return None, 0.0

def generate_title(
    full_transcript_text: str,
    model: Optional[str] = None
) -> Tuple[Optional[str], float]:
    """
    Generates a descriptive title for the given transcript text using OpenAI API.

    Args:
        full_transcript_text: The complete transcript text.
        model: Optional model override (uses settings.TITLE_MODEL or settings.SUMMARY_MODEL if None)

    Returns:
        Tuple of (title_text, cost_usd):
        - title_text: The generated title string, or None if title generation fails
        - cost_usd: The cost in USD (0.0 if failed)
    """
    if not _openai_client:
        logger.error("OpenAI client is not available. Cannot generate title.")
        return None, 0.0

    if not full_transcript_text:
        logger.warning("Cannot generate title for empty transcript.")
        return None, 0.0

    # If transcript is too short, it might not have enough content for a meaningful title
    if len(full_transcript_text.split()) < 10:
        logger.warning("Transcript too short for meaningful title generation.")
        return None, 0.0

    # Use provided model, or TITLE_MODEL from config, or fall back to SUMMARY_MODEL
    selected_model = model or settings.TITLE_MODEL or settings.SUMMARY_MODEL

    try:
        logger.info(f"Requesting title generation from OpenAI model '{selected_model}'...")

        # Get messages from the centralized prompts
        messages = Prompts.get_title_generation_messages(full_transcript_text)

        # Create base parameters for all models
        params = {
            "model": selected_model,
            "messages": messages
        }

        # Add model-specific parameters based on OpenAI's model families
        if selected_model in ["o1", "o1-mini", "o1-preview", "o3", "o3-mini", "o4-mini"]:
            # OpenAI's o-series models use max_completion_tokens and don't support temperature
            params["max_completion_tokens"] = settings.MAX_SUMMARY_TOKENS  # Shorter for titles
        else:
            # GPT-3.5, GPT-4, and other models use max_tokens and support temperature
            params["max_tokens"] = settings.MAX_SUMMARY_TOKENS  # Shorter for titles
            params["temperature"] = 0.7  # Slightly more creative for titles
            params["n"] = 1
            params["stop"] = None

        logger.info(f"Using parameters for OpenAI model {selected_model}: {params}")
        response = _openai_client.chat.completions.create(**params)

        # Extract title
        title = response.choices[0].message.content.strip()
        # Remove any quotes that might be in the response
        title = title.strip('"\'')

        # Check if title is empty or just whitespace
        if not title or title.strip() == "":
            logger.warning("OpenAI returned an empty title.")
            return None, 0.0

        # Calculate cost from token usage
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = calculate_cost(selected_model, input_tokens, output_tokens)

        # Record API usage metrics (Phase 8)
        db = None
        try:
            db = SessionLocal()
            metrics_service = MetricsService(db)
            metrics_service.record_api_usage(
                service="openai",
                endpoint=f"chat/{selected_model}",
                tokens=input_tokens + output_tokens,
                cost=cost,
                metadata={
                    "model": selected_model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "operation": "title"
                }
            )
        except Exception as e:
            if db:
                db.rollback()
            logger.error(f"Failed to record API usage metrics: {e}")
        finally:
            if db:
                db.close()

        logger.info(f"Title generated successfully: {title}. Cost: ${cost:.6f}")
        return title, cost

    except OpenAIError as e:
        logger.error(f"OpenAI API error during title generation: {e}", exc_info=True)
        return None, 0.0
    except Exception as e:
        logger.error(f"An unexpected error occurred during title generation: {e}", exc_info=True)
        return None, 0.0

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
        summary, cost = generate_summary(test_transcript)
        if summary:
            print("\nGenerated Summary:")
            print(summary)
            print(f"Cost: ${cost:.6f}")
        else:
            print("\nSummary generation failed.")

        print("\nGenerating title for test transcript...")
        title, cost = generate_title(test_transcript)
        if title:
            print("\nGenerated Title:")
            print(title)
            print(f"Cost: ${cost:.6f}")
        else:
            print("\nTitle generation failed.")
