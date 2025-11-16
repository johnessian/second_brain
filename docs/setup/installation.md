# Installation Guide

**Last Updated:** 2025-10-30
**Estimated Time:** 30-60 minutes

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Detailed Installation](#detailed-installation)
- [Configuration](#configuration)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)
- [Next Steps](#next-steps)

---

## Prerequisites

### System Requirements

**Operating System:**
- Linux (Ubuntu 20.04+ recommended)
- macOS 11+
- Windows 10/11 with WSL2

**Hardware:**
- **CPU:** 4+ cores (8+ recommended)
- **RAM:** 16 GB minimum (32 GB recommended)
- **Disk:** 50 GB free space (200 GB for models and data)
- **GPU:** Optional but highly recommended
  - NVIDIA GPU with 6+ GB VRAM (RTX 3060 or better)
  - CUDA 11.8+ and cuDNN 8.6+

### Software Requirements

| Software | Version | Purpose |
|----------|---------|---------|
| **Python** | 3.12 | Backend runtime |
| **pip** | Latest | Python package manager |
| **Node.js** | 18+ | Frontend build tool |
| **npm** | 9+ | JavaScript package manager |
| **Git** | 2.0+ | Version control |
| **CUDA** | 11.8+ | GPU acceleration (optional) |
| **cuDNN** | 8.6+ | Deep learning library (optional) |

### API Keys Required

1. **Hugging Face Token** (Required)
   - Get from: https://huggingface.co/settings/tokens
   - Purpose: Speaker diarization models

2. **OpenAI API Key** (Required)
   - Get from: https://platform.openai.com/api-keys
   - Purpose: Title generation and summarization

3. **Google Drive Credentials** (Optional)
   - Get from: https://console.cloud.google.com/
   - Purpose: Export transcripts to Google Drive

---

## Quick Start

For experienced users who want to get running immediately:

```bash
# 1. Clone repository
git clone <repository-url>
cd 16-transcripter

# 2. Setup backend
cd backend
python3.12 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 4. Setup frontend
cd ../frontend
npm install

# 5. Start application
cd ..
./start  # Starts both backend and frontend
```

Access application at: http://localhost:3000

---

## Detailed Installation

### Step 1: Install System Dependencies

#### Ubuntu/Debian

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.12
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3.12-dev

# Install Node.js 18+
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt install -y nodejs

# Install build essentials
sudo apt install -y build-essential git ffmpeg

# Install CUDA (Optional - for GPU acceleration)
# Follow: https://developer.nvidia.com/cuda-downloads
```

#### macOS

```bash
# Install Homebrew (if not installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Python 3.12
brew install python@3.12

# Install Node.js
brew install node

# Install ffmpeg
brew install ffmpeg
```

#### Windows (WSL2)

```powershell
# Install WSL2
wsl --install -d Ubuntu-22.04

# Inside WSL2, follow Ubuntu instructions above
```

### Step 2: Clone Repository

```bash
# Navigate to desired directory
cd ~/projects  # or wherever you want

# Clone repository
git clone <repository-url> transcriber-app
cd transcriber-app

# Verify repository structure
ls -la
# Should see: backend/, frontend/, start, be_start, etc.
```

### Step 3: Setup Backend (Python)

#### 3.1 Create Virtual Environment

```bash
cd backend

# Create virtual environment
python3.12 -m venv venv

# Activate virtual environment
source venv/bin/activate  # Linux/macOS
# On Windows WSL: source venv/bin/activate
# On Windows CMD: venv\Scripts\activate.bat
# On Windows PowerShell: venv\Scripts\Activate.ps1

# Verify Python version
python --version  # Should show Python 3.12.x
```

#### 3.2 Install Python Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Install requirements
pip install -r requirements.txt

# This will install:
# - FastAPI, Uvicorn
# - SQLAlchemy, Pydantic
# - PyTorch, TorchAudio
# - WhisperX (from GitHub)
# - OpenAI API client
# - Google API clients
# - And all dependencies (~2-5 GB download)

# Wait 10-30 minutes depending on internet speed
```

**Note:** WhisperX will download ML models on first use (~2-3 GB additional)

#### 3.3 Configure Environment Variables

```bash
# Create .env file from template
cp .env.example .env

# Edit .env file
nano .env  # or use your preferred editor
```

**Required Configuration:**

```bash
# Database
DATABASE_URL=sqlite:///../../transcriber-main.db

# Hugging Face (Required for speaker diarization)
HF_TOKEN=hf_your_token_here

# OpenAI (Required for summarization)
OPENAI_API_KEY=sk-your_key_here

# Optional Settings
SUMMARY_MODEL=gpt-3.5-turbo
MAX_SUMMARY_TOKENS=500

# Google Drive (Optional)
GOOGLE_CREDENTIALS_FILE=./google_credentials.json
```

**Get API Keys:**
1. **HF_TOKEN:** Visit https://huggingface.co/settings/tokens
   - Click "New token"
   - Select "read" permissions
   - Copy token
2. **OPENAI_API_KEY:** Visit https://platform.openai.com/api-keys
   - Click "Create new secret key"
   - Copy key immediately (won't be shown again)

#### 3.4 Initialize Database

```bash
# Run Alembic migrations
alembic upgrade head

# This creates transcriber-main.db in project root
# and initializes all tables
```

#### 3.5 Test Backend

```bash
# Start backend server
uvicorn main:app --host 0.0.0.0 --port 8000

# Open another terminal and test
curl http://localhost:8000/
# Should return: {"message":"Welcome to the Transcriber API"}

# Stop server with Ctrl+C
```

### Step 4: Setup Frontend (React)

```bash
# Navigate to frontend directory
cd ../frontend

# Install dependencies
npm install

# This installs:
# - React 19
# - axios
# - react-markdown
# - react-complex-tree
# - And all dependencies (~200-500 MB)

# Wait 2-5 minutes
```

#### 4.1 Configure Frontend (Optional)

Frontend configuration is minimal. API endpoint is hardcoded:

```javascript
// frontend/src/App.js
const API_BASE_URL = 'http://localhost:8000';
```

For production, update this to your backend URL.

#### 4.2 Test Frontend

```bash
# Start development server
npm start

# Browser should open automatically at http://localhost:3000
# If not, open manually

# You should see the application UI
# But it won't work until backend is running
```

---

## Configuration

### Backend Configuration

**File:** `backend/.env`

**Required Variables:**

| Variable | Example | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///../../transcriber-main.db` | Database connection |
| `HF_TOKEN` | `hf_xxxxxxxxxxxx` | Hugging Face token |
| `OPENAI_API_KEY` | `sk-xxxxxxxxxxxx` | OpenAI API key |

**Optional Variables:**

| Variable | Default | Description |
|----------|---------|-------------|
| `SUMMARY_MODEL` | `gpt-3.5-turbo` | OpenAI model for summaries |
| `MAX_SUMMARY_TOKENS` | `500` | Summary length limit |
| `GOOGLE_CREDENTIALS_FILE` | `./google_credentials.json` | Google Drive OAuth |

**Full Reference:** [Environment Variables](../reference/environment-variables.md)

### Frontend Configuration

Frontend has no `.env` file. Configuration is in code:

```javascript
// frontend/src/App.js
const API_BASE_URL = 'http://localhost:8000';
```

**For Production:**
Update this to your backend domain.

### GPU Configuration (Optional)

If you have an NVIDIA GPU:

**1. Install CUDA:**
```bash
# Ubuntu
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2204/x86_64/cuda-ubuntu2204.pin
sudo mv cuda-ubuntu2204.pin /etc/apt/preferences.d/cuda-repository-pin-600
wget https://developer.download.nvidia.com/compute/cuda/12.2.0/local_installers/cuda-repo-ubuntu2204-12-2-local_12.2.0-535.54.03-1_amd64.deb
sudo dpkg -i cuda-repo-ubuntu2204-12-2-local_12.2.0-535.54.03-1_amd64.deb
sudo cp /var/cuda-repo-ubuntu2204-12-2-local/cuda-*-keyring.gpg /usr/share/keyrings/
sudo apt-get update
sudo apt-get -y install cuda
```

**2. Install cuDNN:**
Follow: https://developer.nvidia.com/cudnn

**3. Set Environment:**
```bash
export LD_LIBRARY_PATH=/path/to/cudnn/lib:$LD_LIBRARY_PATH
```

**For Convenience:** The `./be_start` script already sets this.

**Full Guide:** [GPU Setup](gpu-setup.md)

---

## Verification

### Verify Backend

```bash
# Start backend
cd backend
source venv/bin/activate
./be_start  # or uvicorn main:app --reload

# In another terminal:
# 1. Test health endpoint
curl http://localhost:8000/
# Expected: {"message":"Welcome to the Transcriber API"}

# 2. Test conversations endpoint
curl http://localhost:8000/conversations/
# Expected: [] (empty array if no conversations yet)

# 3. Check logs
# Should see:
# - "Attempting to preload transcription models..."
# - "Transcription models loaded successfully."
```

### Verify Frontend

```bash
# Start frontend
cd frontend
npm start

# Browser opens at http://localhost:3000

# Check:
# ✓ Page loads without errors
# ✓ "Transcription Application" title visible
# ✓ Upload form visible
# ✓ No console errors in browser DevTools
```

### End-to-End Test

**Test full pipeline:**

1. **Start both servers:**
   ```bash
   # Terminal 1: Backend
   cd backend && ./be_start

   # Terminal 2: Frontend
   cd frontend && npm start
   ```

2. **Upload test file:**
   - Open http://localhost:3000
   - Click upload button
   - Select a short audio file (< 1 minute for testing)
   - Wait for transcription (may take 1-5 minutes)

3. **Verify results:**
   - ✓ Conversation appears in list
   - ✓ Transcript shows speaker-attributed text
   - ✓ Title was auto-generated
   - ✓ Can rename speakers
   - ✓ Can generate summary

**If all checks pass:** ✅ Installation successful!

---

## Troubleshooting

### Common Issues

#### Issue 1: Python Version Incorrect

**Error:**
```
python: command not found
# or
Python 3.8.x (too old)
```

**Solution:**
```bash
# Verify Python 3.12 is installed
python3.12 --version

# If not installed, reinstall Python 3.12 (see Step 1)

# Use python3.12 explicitly
python3.12 -m venv venv
```

#### Issue 2: Pip Install Fails

**Error:**
```
ERROR: Could not find a version that satisfies the requirement torch
```

**Solution:**
```bash
# Ensure pip is up to date
pip install --upgrade pip

# Install PyTorch first (it's a large dependency)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# Then install rest
pip install -r requirements.txt
```

#### Issue 3: WhisperX Install Fails

**Error:**
```
ERROR: Could not build wheels for whisperx
```

**Solution:**
```bash
# Install build dependencies
sudo apt install -y build-essential python3-dev

# Try again
pip install git+https://github.com/m-bain/whisperx.git
```

#### Issue 4: Database Error

**Error:**
```
sqlalchemy.exc.OperationalError: (sqlite3.OperationalError) unable to open database file
```

**Solution:**
```bash
# Check DATABASE_URL in .env
# Should be relative to backend/ directory
DATABASE_URL=sqlite:///../../transcriber-main.db

# Or use absolute path
DATABASE_URL=sqlite:////home/user/transcriber-app/transcriber-main.db

# Run migrations
alembic upgrade head
```

#### Issue 5: Models Won't Load

**Error:**
```
Failed to load transcription models
```

**Causes & Solutions:**

**Cause 1: Missing HF_TOKEN**
```bash
# Check .env has HF_TOKEN
grep HF_TOKEN backend/.env

# If missing, add it
echo "HF_TOKEN=hf_your_token" >> backend/.env
```

**Cause 2: GPU Issues**
```bash
# Check if CUDA is available
python -c "import torch; print(torch.cuda.is_available())"

# If False, will use CPU (slower but works)
```

**Cause 3: Insufficient Memory**
- Requires 6+ GB RAM for CPU-only
- Requires 4+ GB VRAM for GPU
- Solution: Close other applications or use smaller model

#### Issue 6: Frontend Won't Start

**Error:**
```
npm ERR! code ELIFECYCLE
```

**Solution:**
```bash
# Delete node_modules and reinstall
rm -rf node_modules package-lock.json
npm install

# Try again
npm start
```

#### Issue 7: CORS Errors

**Error in browser console:**
```
Access to XMLHttpRequest has been blocked by CORS policy
```

**Solution:**
```python
# Check backend/main.py has correct CORS origins
origins = [
    "http://localhost:3000",
    # Add your frontend URL if different
]
```

### Getting Help

If issues persist:

1. **Check logs:**
   - Backend: Terminal output or log file
   - Frontend: Browser DevTools console

2. **Verify prerequisites:**
   - All software installed and correct versions
   - API keys are valid

3. **Check documentation:**
   - [Troubleshooting Guide](../guides/troubleshooting.md)
   - [GPU Setup Guide](gpu-setup.md)

4. **Report issues:**
   - GitHub Issues with full error messages
   - Include: OS, Python version, GPU info

---

## Next Steps

### For Users

1. **Upload your first audio file**
   - Try a short file (< 5 minutes) first
   - Supported formats: MP3, WAV, M4A, OGG, etc.

2. **Explore features:**
   - Rename speakers
   - Generate summary
   - Add tags
   - Export to Google Drive

3. **Read User Guide:**
   - [User Guide](../guides/user-guide.md)

### For Developers

1. **Explore codebase:**
   - [Backend Guide](../development/backend-guide.md)
   - [Frontend Guide](../development/frontend-guide.md)

2. **Set up development workflow:**
   - [Getting Started for Developers](../development/getting-started.md)

3. **Run tests:**
   ```bash
   # Backend tests (if available)
   pytest

   # Frontend tests
   cd frontend && npm test
   ```

### For Production Deployment

1. **Review security:**
   - [Security Best Practices](../guides/security.md)

2. **Deploy to production:**
   - [Production Deployment Guide](../deployment/production.md)
   - [Docker Deployment](../deployment/docker.md)
   - [Systemd Service](../deployment/systemd.md)

---

## Quick Reference

### Start Application

```bash
# Both servers (recommended)
./start

# Backend only
./be_start
# or
cd backend && source venv/bin/activate && uvicorn main:app --reload

# Frontend only
cd frontend && npm start
```

### Stop Application

- Press `Ctrl+C` in terminal(s)

### Update Dependencies

```bash
# Backend
cd backend
source venv/bin/activate
pip install --upgrade -r requirements.txt

# Frontend
cd frontend
npm update
```

### Database Management

```bash
# Create migration
cd backend
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Backup Data

```bash
# Backup database
cp transcriber-main.db transcriber-main.db.backup

# Backup uploads
tar -czf uploads-backup.tar.gz backend/uploads/
```

---

## Installation Checklist

Use this to track your progress:

- [ ] Prerequisites verified
  - [ ] Python 3.12 installed
  - [ ] Node.js 18+ installed
  - [ ] Git installed
  - [ ] API keys obtained

- [ ] Repository cloned

- [ ] Backend setup
  - [ ] Virtual environment created
  - [ ] Dependencies installed
  - [ ] `.env` configured
  - [ ] Database initialized
  - [ ] Backend starts successfully

- [ ] Frontend setup
  - [ ] Dependencies installed
  - [ ] Frontend starts successfully

- [ ] Verification
  - [ ] Backend health check passes
  - [ ] Frontend loads in browser
  - [ ] End-to-end test completes

- [ ] Optional
  - [ ] GPU/CUDA configured
  - [ ] Google Drive setup

✅ **Installation Complete!** Welcome to the Transcription Application!

---

**Estimated Time:** 30-60 minutes (longer if GPU setup required)

**Questions?** See [Troubleshooting Guide](../guides/troubleshooting.md) or report an issue.

**Last Updated:** 2025-10-30
