"""
Download utilities for audio files from URLs and YouTube.
"""
import uuid
import logging
from pathlib import Path
from typing import Optional
import aiohttp
import yt_dlp

from backend.config import settings

logger = logging.getLogger(__name__)

UPLOAD_DIRECTORY = settings.UPLOAD_DIRECTORY


async def download_audio_from_url(url: str, upload_directory: Optional[Path] = None) -> str:
    """
    Download audio file from URL.

    Args:
        url: URL to download from
        upload_directory: Directory to save file (defaults to UPLOAD_DIRECTORY)

    Returns:
        str: Path to downloaded file

    Raises:
        Exception: If download fails
    """
    if upload_directory is None:
        upload_directory = UPLOAD_DIRECTORY

    filename = f"url_download_{uuid.uuid4()}.mp3"
    file_location = Path(upload_directory) / filename

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    raise Exception(f"Failed to download from URL: HTTP {response.status}")

                with open(file_location, 'wb') as f:
                    while True:
                        chunk = await response.content.read(1024)
                        if not chunk:
                            break
                        f.write(chunk)

        logger.info(f"Downloaded audio from URL to {file_location}")
        return str(file_location)

    except Exception as e:
        logger.error(f"Error downloading from URL {url}: {e}", exc_info=True)
        if file_location.exists():
            file_location.unlink()
        raise


async def download_audio_from_youtube(url: str, upload_directory: Optional[Path] = None) -> str:
    """
    Download audio from YouTube video.

    Args:
        url: YouTube URL
        upload_directory: Directory to save file (defaults to UPLOAD_DIRECTORY)

    Returns:
        str: Path to downloaded file

    Raises:
        Exception: If download fails
    """
    if upload_directory is None:
        upload_directory = UPLOAD_DIRECTORY

    filename = f"youtube_{uuid.uuid4()}"
    file_location = Path(upload_directory) / filename

    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': str(file_location),
        'quiet': True,
        'no_warnings': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # yt-dlp adds .mp3 extension
        downloaded_file = file_location.with_suffix('.mp3')
        if not downloaded_file.exists():
            raise Exception("Downloaded file not found")

        logger.info(f"Downloaded YouTube audio to {downloaded_file}")
        return str(downloaded_file)

    except Exception as e:
        logger.error(f"Error downloading from YouTube {url}: {e}", exc_info=True)
        # Clean up any partial files
        for f in Path(upload_directory).glob(f"{filename}*"):
            f.unlink()
        raise
