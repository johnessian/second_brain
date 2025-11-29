# Deployment Guide

This guide covers deploying the Transcriber application for local/self-hosted use.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start with Docker](#quick-start-with-docker)
3. [Manual Installation](#manual-installation)
4. [Configuration](#configuration)
5. [Database Migration](#database-migration)
6. [Reverse Proxy Setup](#reverse-proxy-setup)
7. [SSL/TLS Configuration](#ssltls-configuration)
8. [Monitoring](#monitoring)
9. [Backup & Recovery](#backup--recovery)
10. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| GPU | NVIDIA GTX 1080 (8GB VRAM) | NVIDIA RTX 3090/4090 (16GB+ VRAM) |
| RAM | 16GB | 32GB |
| Storage | 50GB SSD | 100GB+ NVMe SSD |
| CPU | 4 cores | 8+ cores |

### Software Requirements

- **Operating System**: Ubuntu 22.04 LTS or Windows 11 with WSL2
- **NVIDIA Driver**: 525.x or newer
- **CUDA**: 12.1 or newer
- **Docker**: 24.0+ with Docker Compose v2
- **NVIDIA Container Toolkit**: For GPU passthrough to containers

### Required API Keys

1. **Hugging Face Token**: For Pyannote speaker diarization models
   - Create account at [huggingface.co](https://huggingface.co)
   - Accept terms for Pyannote models
   - Generate token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)

2. **OpenAI API Key**: For summarization and title generation
   - Create account at [platform.openai.com](https://platform.openai.com)
   - Generate API key at [platform.openai.com/api-keys](https://platform.openai.com/api-keys)

---

## Quick Start with Docker

### 1. Install NVIDIA Container Toolkit

```bash
# Add NVIDIA repository
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list

# Install toolkit
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit

# Configure Docker
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker

# Verify GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi
```

### 2. Clone and Configure

```bash
# Clone repository
git clone https://github.com/your-repo/transcriber.git
cd transcriber

# Create environment file
cp .env.docker.example .env

# Edit .env with your API keys
nano .env
```

### 3. Build and Run

```bash
# Build images
docker-compose build

# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Check status
docker-compose ps
```

### 4. Access Application

- **Frontend**: http://localhost:3000
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

---

## Manual Installation

### Backend Setup

```bash
# Create virtual environment
cd backend
python3.12 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env with your configuration

# Run migrations
alembic upgrade head

# Start server
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm start

# OR build for production
npm run build
```

---

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | Yes | - | SQLite connection string |
| `HF_TOKEN` | Yes | - | Hugging Face API token |
| `OPENAI_API_KEY` | Yes | - | OpenAI API key |
| `UPLOAD_DIRECTORY` | No | `./uploads` | Audio file storage path |
| `WHISPER_MODEL_SIZE` | No | `large-v3-turbo` | Whisper model to use |
| `SUMMARY_MODEL` | No | `gpt-3.5-turbo` | OpenAI model for summaries |
| `HYBRIDRAG_ENABLED` | No | `false` | Enable semantic search |

### Model Selection

| Model | VRAM | Speed | Quality |
|-------|------|-------|---------|
| `base` | ~1GB | Fastest | Basic |
| `small` | ~2GB | Fast | Good |
| `medium` | ~5GB | Medium | Better |
| `large-v2` | ~10GB | Slow | Best |
| `large-v3-turbo` | ~6GB | Fast | Near-best |

---

## Database Migration

### Initial Setup

```bash
cd backend
source venv/bin/activate

# Create initial tables
alembic upgrade head

# Verify
python scripts/verify_database.py
```

### Upgrading

```bash
# Check for pending migrations
alembic history

# Apply migrations
alembic upgrade head

# Rollback if needed
alembic downgrade -1
```

---

## Reverse Proxy Setup

### Nginx Configuration

```nginx
upstream transcriber_backend {
    server 127.0.0.1:8000;
}

upstream transcriber_frontend {
    server 127.0.0.1:3000;
}

server {
    listen 80;
    server_name transcriber.example.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name transcriber.example.com;

    ssl_certificate /etc/letsencrypt/live/transcriber.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/transcriber.example.com/privkey.pem;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;

    # Frontend
    location / {
        proxy_pass http://transcriber_frontend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # API
    location /api/ {
        rewrite ^/api/(.*) /$1 break;
        proxy_pass http://transcriber_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 300s;
    }

    # WebSocket
    location /queue/ws {
        proxy_pass http://transcriber_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 86400s;
    }

    # Large file uploads
    client_max_body_size 500M;
}
```

---

## SSL/TLS Configuration

### Let's Encrypt with Certbot

```bash
# Install certbot
sudo apt install certbot python3-certbot-nginx

# Obtain certificate
sudo certbot --nginx -d transcriber.example.com

# Auto-renewal is configured automatically
# Test with:
sudo certbot renew --dry-run
```

---

## Monitoring

### Health Checks

```bash
# Liveness check
curl http://localhost:8000/health

# Readiness check
curl http://localhost:8000/health/ready
```

### Docker Container Logs

```bash
# View all logs
docker-compose logs -f

# View specific service
docker-compose logs -f backend

# Last 100 lines
docker-compose logs --tail=100 backend
```

### Resource Monitoring

```bash
# GPU usage
nvidia-smi -l 1

# Container stats
docker stats

# Disk usage
docker system df
```

---

## Backup & Recovery

### Database Backup

```bash
# Stop the application
docker-compose stop

# Backup database
cp /path/to/transcriber.db /backup/transcriber-$(date +%Y%m%d).db

# Restart
docker-compose start
```

### Full Backup Script

```bash
#!/bin/bash
BACKUP_DIR="/backup/transcriber/$(date +%Y%m%d)"
mkdir -p $BACKUP_DIR

# Database
docker-compose exec backend cp /app/data/transcriber.db /app/backup.db
docker cp transcriber-backend:/app/backup.db $BACKUP_DIR/

# Uploads
docker cp transcriber-backend:/app/uploads $BACKUP_DIR/

# Configuration
cp .env $BACKUP_DIR/

echo "Backup complete: $BACKUP_DIR"
```

### Recovery

```bash
# Stop services
docker-compose down

# Restore database
cp /backup/transcriber-20250101/transcriber.db /path/to/data/

# Restore uploads
cp -r /backup/transcriber-20250101/uploads/* /path/to/uploads/

# Start services
docker-compose up -d
```

---

## Troubleshooting

### Common Issues

#### GPU Not Detected

```bash
# Check NVIDIA driver
nvidia-smi

# Check Docker GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# Restart Docker if needed
sudo systemctl restart docker
```

#### Out of Memory

```bash
# Reduce model size in .env
WHISPER_MODEL_SIZE=medium

# Clear GPU memory
nvidia-smi --gpu-reset

# Restart services
docker-compose restart backend
```

#### Database Locked

```bash
# Check for running processes
lsof /path/to/transcriber.db

# Restart backend
docker-compose restart backend
```

#### Model Download Failed

```bash
# Check HF token
echo $HF_TOKEN

# Clear cache and retry
docker-compose exec backend rm -rf /root/.cache/huggingface
docker-compose restart backend
```

### Getting Help

1. Check logs: `docker-compose logs backend`
2. Verify configuration: `/health/ready` endpoint
3. Review [ADR documents](./adr/) for architecture decisions

---

## Performance Tuning

### Recommended Settings for RTX 4090

```bash
# In .env
WHISPER_MODEL_SIZE=large-v3-turbo
COMPUTE_TYPE=int8

# Expected performance:
# - Audio processing: ~6x real-time (1 hour audio in ~10 minutes)
# - VRAM usage: ~6GB
```

### For Lower-End GPUs (8GB VRAM)

```bash
WHISPER_MODEL_SIZE=medium
COMPUTE_TYPE=int8

# Expected performance:
# - Audio processing: ~3x real-time
# - VRAM usage: ~5GB
```
