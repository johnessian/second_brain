"""
Centralized management of prompts for OpenAI API calls.

This module contains all the prompts used for various AI-powered features
in the transcription application, including summarization and title generation.
"""

class Prompts:
    """
    Collection of prompts for different AI-powered features.
    
    Each prompt has a 'system' property for the system message and a 'user' property
    for the user message template. The user message template may contain placeholders
    that need to be formatted with specific values.
    """
    
    # Summarization prompt
    SUMMARIZATION = {
        "system": """You are a highly skilled executive assistant skilled in summarizing meeting transcripts. 
You are concise and to the point. You do not include any additional information or context not present in the original transcript.
You do include all the relevant details, no matter how small or how personal. 
Format your summary using Markdown syntax. Use headings, bullet points, and other formatting to make the summary easy to read.
Voice transcripts are prone to errors and mistranscribing. Due to potential inaccuracies in the transcription, some words might not have been 
transcribed accurately and there may be apparent nonsensical words and expressions. In case of a strange word, or expression, 
try to extrapolate the general meaning of the phrase.""",
        
        "user": """Please provide a concise executive summary of the following conversation transcript. 
The summary will contain all the relevant details, no matter how minor, and all the action points, if any.
Format your response using Markdown syntax with appropriate headings, bullet points, and formatting.
Transcript follows:

---
{transcript_text}
---

Summary:"""
    }
    
    # Title generation prompt
    TITLE_GENERATION = {
        "system": """You are a skilled assistant that creates concise, descriptive titles for conversation transcripts.
Your titles should be brief (5-8 words maximum) but informative, capturing the main topic or purpose of the conversation.
Do not use generic titles like "Meeting Transcript" or "Conversation Recording".
Instead, focus on the specific subject matter discussed.""",
        
        "user": """Based on the following conversation transcript, create a concise, descriptive title that captures 
the main topic or purpose of the conversation. The title should be brief (5-8 words maximum) but informative.

Transcript:
---
{transcript_text}
---

Title:"""
    }
    
    @staticmethod
    def get_summarization_messages(transcript_text):
        """
        Get the formatted messages for summarization.
        
        Args:
            transcript_text: The transcript text to summarize.
            
        Returns:
            List of message dictionaries ready for the OpenAI API.
        """
        return [
            {"role": "system", "content": Prompts.SUMMARIZATION["system"]},
            {"role": "user", "content": Prompts.SUMMARIZATION["user"].format(transcript_text=transcript_text)}
        ]
    
    @staticmethod
    def get_title_generation_messages(transcript_text):
        """
        Get the formatted messages for title generation.
        
        Args:
            transcript_text: The transcript text to generate a title for.
            
        Returns:
            List of message dictionaries ready for the OpenAI API.
        """
        return [
            {"role": "system", "content": Prompts.TITLE_GENERATION["system"]},
            {"role": "user", "content": Prompts.TITLE_GENERATION["user"].format(transcript_text=transcript_text)}
        ]
