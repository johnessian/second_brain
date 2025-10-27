# Setup Guide for Transcriber Application

This guide will help you set up and run the Transcriber application on a fresh system.

## Prerequisites

- **Python 3.12+** with pip
- **Node.js 18+** with npm
- **CUDA-capable GPU** (optional, for faster transcription)
- **Git** (to clone the repository)

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd 16-transcripter
```

### 2. Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and add your API keys:
# - HF_TOKEN: Your Hugging Face token (required for speaker diarization)
# - OPENAI_API_KEY: Your OpenAI API key (required for summarization)
# - DATABASE_URL: Database path (default is fine for SQLite)

cd ..
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

cd ..
```

### 4. Start the Application

From the project root directory:

```bash
./start
```

This will start both the backend (port 8000) and frontend (port 3000).

Access the application at: **http://localhost:3000**

Press `Ctrl+C` to stop both servers.

## Manual Startup

If you prefer to start services individually:

### Start Backend Only
```bash
./be_start
```

### Start Frontend Only
```bash
cd frontend
npm start
```

## Configuration

### Required API Keys

1. **Hugging Face Token** - Required for Pyannote speaker diarization
   - Get token at: https://huggingface.co/settings/tokens
   - Add to `backend/.env` as `HF_TOKEN=your_token_here`

2. **OpenAI API Key** - Required for conversation summarization and title generation
   - Get key at: https://platform.openai.com/api-keys
   - Add to `backend/.env` as `OPENAI_API_KEY=your_key_here`

### Google Drive Integration (Optional)

The application can save transcripts directly to Google Drive. This section guides you through setting up Google Drive integration.

#### Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click on the project dropdown at the top and select **"New Project"**
3. Enter a project name (e.g., "Transcriber App") and click **Create**
4. Wait for the project to be created (this may take a few moments)
5. Ensure your new project is selected in the project dropdown

#### Step 2: Enable Google Drive API

1. In your Google Cloud project, navigate to **APIs & Services** → **Library**
2. Search for "Google Drive API"
3. Click on "Google Drive API" from the results
4. Click the **Enable** button
5. Wait for the API to be enabled

#### Step 3: Create OAuth 2.0 Credentials

1. Navigate to **APIs & Services** → **Credentials**
2. Click **Create Credentials** at the top
3. Select **OAuth client ID**
4. If prompted to configure the OAuth consent screen:
   - Click **Configure Consent Screen**
   - Select **External** user type (unless you have a Google Workspace)
   - Click **Create**
   - Fill in the required fields:
     - App name: "Transcriber Application"
     - User support email: your email
     - Developer contact email: your email
   - Click **Save and Continue**
   - Skip the Scopes section (click **Save and Continue**)
   - Skip the Test users section (click **Save and Continue**)
   - Click **Back to Dashboard**
5. Go back to **Credentials** and click **Create Credentials** → **OAuth client ID** again
6. Select **Desktop app** as the application type
7. Enter a name (e.g., "Transcriber Desktop Client")
8. Click **Create**
9. A dialog will appear with your client ID and secret - click **OK**
10. Click the **Download** icon (⬇) next to your newly created OAuth 2.0 Client ID
11. Save the downloaded JSON file

#### Step 4: Configure the Application

1. Rename the downloaded JSON file to `google_credentials.json`
2. Move the file to the `backend/` directory:
   ```bash
   mv ~/Downloads/client_secret_*.json backend/google_credentials.json
   ```
3. The file paths are already configured in `backend/.env` (if you used `.env.example` as a template)

#### Step 5: First-Time Authentication

1. Start the application (backend and frontend)
2. Open a conversation with transcripts
3. Click the **"Save to GDrive"** button (green button next to Download Transcript)
4. Enter or confirm the date and time
5. Click **"Save to Google Drive"**
6. A browser window will open automatically asking you to:
   - Select your Google account
   - Review the permissions (the app will request access to create and manage files in Google Drive)
   - Click **Continue** or **Allow**
7. If you see a warning that "Google hasn't verified this app":
   - Click **"Advanced"**
   - Click **"Go to Transcriber Application (unsafe)"**
   - This is safe because it's your own app
8. Grant the requested permissions
9. The browser will show "The authentication flow has completed"
10. Return to the application - the file should now be uploading

#### Step 6: Verify Success

1. Check the application for a success message
2. Open [Google Drive](https://drive.google.com/)
3. You should see a folder named **"Recordings"** containing your transcript file
4. The filename will be in the format: `YYYY-MM-DD_HH:MM_ConversationTitle.srt.txt`

#### Troubleshooting Google Drive Integration

**"Credentials file not found" error:**
- Ensure `google_credentials.json` is in the `backend/` directory
- Check the file permissions: `chmod 644 backend/google_credentials.json`
- Verify the path in `backend/.env` matches the actual location

**Authentication window doesn't open:**
- In WSL/headless environments, the browser may not open automatically (this is expected)
- The OAuth URL will be printed in the backend console/logs - look for a line starting with "Please visit this URL"
- Copy the entire URL from the logs and paste it into your browser manually
- After authorizing, the browser will show "The authentication flow has completed" and you can close it

**"Access denied" or permission errors:**
- Make sure you completed the OAuth consent screen configuration
- Verify that the Google Drive API is enabled in your project
- Try deleting `backend/google_token.json` and authenticating again

**"Token has expired" errors:**
- The application should automatically refresh tokens
- If issues persist, delete `backend/google_token.json` and re-authenticate
- Check that your Google Cloud project hasn't been suspended

**File not appearing in Google Drive:**
- Check the backend logs for error messages
- Verify you're signed in to the correct Google account
- Look in the "Recordings" folder specifically
- Check Google Drive trash/bin

#### Re-authentication

If you need to re-authenticate (e.g., to use a different Google account):

1. Stop the application
2. Delete the token file:
   ```bash
   rm backend/google_token.json
   ```
3. Restart the application
4. Click "Save to GDrive" again and follow the authentication flow

#### Security Notes

- The `google_credentials.json` file contains your OAuth client ID and secret - keep it secure
- The `google_token.json` file contains your access token - it's automatically excluded from git
- Never commit these files to a public repository
- The application only requests permission to manage files it creates (not access to your entire Drive)
- You can revoke access anytime at: https://myaccount.google.com/permissions

### Database Setup

The application uses SQLite by default. The database file will be created automatically on first run at:
```
/path/to/16-transcripter/transcriber-main.db
```

To use PostgreSQL instead, update `DATABASE_URL` in `backend/.env`:
```
DATABASE_URL=postgresql://user:password@host:port/dbname
```

### CUDA Configuration (Optional)

For GPU-accelerated transcription, ensure CUDA and cuDNN are installed. The `be_start` script includes the necessary library path configuration.

If you encounter CUDA issues, modify the path in `be_start` to match your system's CUDA installation.

## Verification

After starting the application:

1. Backend health check: http://localhost:8000/
   - Should return: `{"message":"Welcome to the Transcriber API"}`

2. Frontend: http://localhost:3000/
   - Should display the Transcriber application interface

## Troubleshooting

### Backend won't start
- Verify Python version: `python --version` (should be 3.12+)
- Check if virtual environment is activated
- Verify all dependencies are installed: `pip list`
- Check `.env` file exists with required API keys

### Frontend won't start
- Verify Node.js version: `node --version` (should be 18+)
- Delete `node_modules` and reinstall: `rm -rf node_modules && npm install`
- Clear npm cache: `npm cache clean --force`

### CORS errors
- Ensure backend is running on port 8000
- Ensure frontend is running on port 3000
- Check browser console for specific error messages

### Transcription fails
- Verify `HF_TOKEN` is set in `backend/.env`
- Check backend logs for specific errors
- Ensure sufficient disk space for model downloads

### Summarization fails
- Verify `OPENAI_API_KEY` is set in `backend/.env`
- Check API key has sufficient credits
- Verify internet connectivity

## Project Structure

```
16-transcripter/
├── backend/              # FastAPI backend
│   ├── main.py          # Main application & API endpoints
│   ├── models.py        # Database models
│   ├── transcription.py # WhisperX integration
│   ├── summarization.py # OpenAI integration
│   ├── requirements.txt # Python dependencies
│   └── .env.example     # Environment variables template
├── frontend/            # React frontend
│   ├── src/
│   │   ├── App.js      # Main React component
│   │   └── components/ # React components
│   └── package.json    # Node dependencies
├── start               # Start both servers
├── be_start           # Start backend only
├── README.md          # Project overview
├── CLAUDE.md          # Development guide for AI assistants
└── SETUP.md           # This file
```

## Next Steps

After successful setup:

1. Upload an audio file through the web interface
2. Wait for transcription and diarization to complete
3. Rename speakers for better readability
4. Generate summaries for your conversations
5. Organize conversations with hierarchical tags
6. (Optional) Set up Google Drive integration to save transcripts automatically
7. Use "Copy Transcript", "Download Transcript", or "Save to GDrive" buttons to export your transcripts in SRT format

For more details, see [CLAUDE.md](CLAUDE.md) for architecture and development information.
