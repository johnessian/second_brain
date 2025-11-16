# Transcription Application Documentation

**Version:** 0.1.0
**Last Updated:** 2025-10-30

---

## Welcome

This is the comprehensive documentation for the Transcription Application - a self-hosted audio/video transcription system with AI-powered speaker diarization, intelligent summarization, and hierarchical organization.

---

## 📚 Documentation Index

### Getting Started

- **[Installation Guide](setup/installation.md)** - Set up the application from scratch
- **[Configuration Guide](setup/configuration.md)** - Environment variables and settings
- **[GPU Setup Guide](setup/gpu-setup.md)** - CUDA/cuDNN configuration for acceleration

### Architecture

- **[System Architecture](architecture/overview.md)** - High-level system design and components
- **[Data Models](architecture/data-models.md)** - Database schema and relationships
- **[AI/ML Pipeline](architecture/ai-ml-pipeline.md)** - Audio processing flow with WhisperX and OpenAI

### API Reference

- **[API Overview](api/README.md)** - API introduction and conventions
- **[Conversations API](api/conversations.md)** - Conversation management endpoints
- **[Speakers API](api/speakers.md)** - Speaker management endpoints
- **[Segments API](api/segments.md)** - Transcript segment endpoints
- **[Tags API](api/tags.md)** - Hierarchical tagging system
- **[Summarization API](api/summarization.md)** - AI summarization endpoints
- **[API Examples](api/examples.md)** - Common workflows and code examples

### Deployment

- **[Production Deployment](deployment/production.md)** - Deploy to production servers
- **[Docker Setup](deployment/docker.md)** - Containerized deployment
- **[Systemd Service](deployment/systemd.md)** - Run as a system service
- **[Monitoring & Logging](deployment/monitoring.md)** - Observability setup

### Development

- **[Getting Started](development/getting-started.md)** - Developer onboarding
- **[Backend Guide](development/backend-guide.md)** - FastAPI/Python development patterns
- **[Frontend Guide](development/frontend-guide.md)** - React/JavaScript development patterns
- **[Testing Guide](development/testing.md)** - Testing strategies and examples
- **[Contributing](development/contributing.md)** - How to contribute to the project

### Guides

- **[User Guide](guides/user-guide.md)** - End-user documentation
- **[Troubleshooting](guides/troubleshooting.md)** - Common issues and solutions
- **[Performance Tuning](guides/performance-tuning.md)** - Optimization strategies
- **[Security Best Practices](guides/security.md)** - Security recommendations

### Reference

- **[Environment Variables](reference/environment-variables.md)** - Complete variable reference
- **[Database Schema](reference/database-schema.md)** - Database table specifications
- **[Error Codes](reference/error-codes.md)** - API error responses
- **[Changelog](reference/changelog.md)** - Version history

---

## 🚀 Quick Start

### For Users
1. Follow the [Installation Guide](setup/installation.md)
2. Configure environment variables (see [Configuration Guide](setup/configuration.md))
3. Start the application: `./start`
4. Access the UI at http://localhost:3000

### For Developers
1. Clone the repository
2. Read [Getting Started for Developers](development/getting-started.md)
3. Review [Backend](development/backend-guide.md) and [Frontend](development/frontend-guide.md) guides
4. Set up your development environment
5. Start contributing!

### For Production Deployment
1. Follow the [Production Deployment Guide](deployment/production.md)
2. Set up [systemd services](deployment/systemd.md) or [Docker](deployment/docker.md)
3. Configure monitoring and logging
4. Deploy with confidence!

---

## 🎯 What is This Application?

### Overview

A **self-hosted transcription application** that processes audio/video files to generate accurate, speaker-attributed transcripts with AI-powered summaries and flexible organization.

### Key Features

- **🎙️ AI Transcription** - WhisperX provides state-of-the-art speech-to-text
- **👥 Speaker Diarization** - Automatic speaker identification (who said what)
- **✏️ Speaker Management** - Rename, merge, and manage speakers
- **📝 AI Summarization** - OpenAI generates intelligent summaries and titles
- **🏷️ Hierarchical Tags** - Organize conversations with flexible tag trees
- **🌐 Multi-Language** - English, Romanian, Czech support
- **☁️ Google Drive Integration** - Export transcripts to Google Drive
- **📥 Multiple Input Sources** - Upload files, URLs, or YouTube videos
- **💾 Self-Hosted** - Full data control, no external dependencies

### Technology Stack

**Backend:**
- FastAPI (Python 3.12)
- SQLAlchemy ORM
- SQLite database
- WhisperX (speech recognition)
- OpenAI API (summarization)

**Frontend:**
- React 19 (JavaScript)
- axios for API calls
- Custom CSS styling

**Infrastructure:**
- CUDA/cuDNN for GPU acceleration
- Uvicorn ASGI server
- Local file storage

---

## 📖 Documentation Status

| Section | Status | Completeness |
|---------|--------|--------------|
| Getting Started | ✅ Complete | 100% |
| Architecture | ✅ Complete | 100% |
| API Reference | 🚧 In Progress | 60% |
| Deployment | 📝 Planned | 0% |
| Development | 📝 Planned | 0% |
| Guides | 📝 Planned | 0% |
| Reference | 📝 Planned | 0% |

**Legend:**
- ✅ Complete
- 🚧 In Progress
- 📝 Planned

---

## 🤝 Contributing to Documentation

Found an error or want to improve the docs?

1. Check our [Contributing Guide](development/contributing.md)
2. Make your changes
3. Submit a pull request
4. Help us keep docs up to date!

**Documentation Guidelines:**
- Use clear, concise language
- Include code examples
- Add diagrams where helpful
- Keep it up to date with code changes

---

## 📞 Support

- **Issues:** Report bugs and request features via GitHub Issues
- **Discussions:** Ask questions in GitHub Discussions
- **Documentation:** Check the relevant guide in this documentation

---

## 📄 License

[Add your license information here]

---

## 🙏 Acknowledgments

- **WhisperX** - Speech recognition and diarization
- **OpenAI** - GPT models for summarization
- **FastAPI** - Modern Python web framework
- **React** - Frontend framework

---

**Need help?** Start with the [Installation Guide](setup/installation.md) or [Troubleshooting](guides/troubleshooting.md).
