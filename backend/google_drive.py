"""
Google Drive API integration for uploading transcript files.
"""

import os
import logging
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaInMemoryUpload
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

# If modifying these scopes, delete the token file.
SCOPES = ['https://www.googleapis.com/auth/drive.file']

# Get paths from environment or use defaults
CREDENTIALS_PATH = os.getenv('GOOGLE_DRIVE_CREDENTIALS_PATH', './google_credentials.json')
TOKEN_PATH = os.getenv('GOOGLE_DRIVE_TOKEN_PATH', './google_token.json')


def get_credentials():
    """
    Get Google Drive API credentials.
    Handles OAuth flow and token refresh automatically.

    Returns:
        Credentials object for Google API

    Raises:
        FileNotFoundError: If credentials.json not found
        Exception: If authentication fails
    """
    creds = None

    # Check if we have a saved token
    if os.path.exists(TOKEN_PATH):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
        except Exception as e:
            logger.warning(f"Error loading saved token: {e}")
            creds = None

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                logger.info("Successfully refreshed Google Drive token")
            except Exception as e:
                logger.error(f"Error refreshing token: {e}")
                creds = None

        if not creds:
            if not os.path.exists(CREDENTIALS_PATH):
                raise FileNotFoundError(
                    f"Google credentials file not found at {CREDENTIALS_PATH}. "
                    f"Please follow the setup instructions to create OAuth credentials."
                )

            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            # Disable automatic browser opening for WSL/headless environments
            # The authorization URL will be printed to the console
            logger.info("Starting OAuth flow for Google Drive...")
            logger.info("If the browser doesn't open automatically, copy and paste the URL from the console")
            creds = flow.run_local_server(port=0, open_browser=False)
            logger.info("Successfully completed OAuth flow for Google Drive")

        # Save the credentials for the next run
        with open(TOKEN_PATH, 'w') as token:
            token.write(creds.to_json())
            logger.info(f"Saved Google Drive token to {TOKEN_PATH}")

    return creds


def get_or_create_recordings_folder(service):
    """
    Find or create a 'Recordings' folder in Google Drive.

    Args:
        service: Google Drive API service instance

    Returns:
        str: Folder ID of the Recordings folder
    """
    try:
        # Search for existing 'Recordings' folder
        query = "name='Recordings' and mimeType='application/vnd.google-apps.folder' and trashed=false"
        results = service.files().list(
            q=query,
            spaces='drive',
            fields='files(id, name)',
            pageSize=1
        ).execute()

        files = results.get('files', [])

        if files:
            folder_id = files[0]['id']
            logger.info(f"Found existing 'Recordings' folder with ID: {folder_id}")
            return folder_id

        # Create folder if it doesn't exist
        file_metadata = {
            'name': 'Recordings',
            'mimeType': 'application/vnd.google-apps.folder'
        }

        folder = service.files().create(
            body=file_metadata,
            fields='id'
        ).execute()

        folder_id = folder.get('id')
        logger.info(f"Created 'Recordings' folder with ID: {folder_id}")
        return folder_id

    except HttpError as error:
        logger.error(f"An error occurred while managing Recordings folder: {error}")
        raise


def upload_to_drive(filename, content, mime_type='text/plain'):
    """
    Upload a file to Google Drive in the Recordings folder.

    Args:
        filename (str): Name of the file to create in Google Drive
        content (str or bytes): Content of the file
        mime_type (str): MIME type of the file

    Returns:
        dict: Response with file ID and web link

    Raises:
        Exception: If upload fails
    """
    try:
        # Get credentials and build service
        creds = get_credentials()
        service = build('drive', 'v3', credentials=creds)

        # Get or create Recordings folder
        folder_id = get_or_create_recordings_folder(service)

        # Prepare file metadata
        file_metadata = {
            'name': filename,
            'parents': [folder_id]
        }

        # Create media upload
        if isinstance(content, str):
            content = content.encode('utf-8')

        media = MediaInMemoryUpload(
            content,
            mimetype=mime_type,
            resumable=True
        )

        # Upload file
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, name, webViewLink'
        ).execute()

        file_id = file.get('id')
        web_link = file.get('webViewLink')

        logger.info(f"Successfully uploaded file '{filename}' to Google Drive (ID: {file_id})")

        return {
            'success': True,
            'file_id': file_id,
            'filename': filename,
            'web_link': web_link
        }

    except FileNotFoundError as e:
        logger.error(str(e))
        return {
            'success': False,
            'error': str(e)
        }
    except HttpError as error:
        logger.error(f"Google Drive API error: {error}")
        return {
            'success': False,
            'error': f"Failed to upload file: {str(error)}"
        }
    except Exception as error:
        logger.error(f"Unexpected error uploading to Google Drive: {error}")
        return {
            'success': False,
            'error': f"Unexpected error: {str(error)}"
        }
