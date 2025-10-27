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

For more details, see [CLAUDE.md](CLAUDE.md) for architecture and development information.
