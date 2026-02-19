# 🌏 Auto Itin — Intelligent Travel Itinerary Generation System

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Multi-agent AI system that generates professional **Thai-language travel itineraries** from quotation documents. Powered by **Google Gemini**, delivered via **LINE Messaging API**.

**Repository:** [github.com/SSaksit23/auto-itin](https://github.com/SSaksit23/auto-itin)

## Architecture

```
LINE User → LINE API → FastAPI Webhook
  → Orchestrator Agent
    → Extraction Agent  (Gemini Vision → JSON)
    → [Manual Override via LINE Flex Message]
    → Travel Planning Agent
    → Content Creator Agent  (Thai storytelling)
    → Writer Agent  (python-docx → GO1XNN template)
    → Export Agent  (n8n → DOCX + PDF → LINE)
```

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | Google Gemini 1.5 Pro / Flash |
| Messaging | LINE Messaging API |
| API | FastAPI (Python) |
| Database | PostgreSQL + pgvector |
| Workflow | n8n (self-hosted) |
| Cache | Redis |
| Container | Docker Compose |

## Quick Start

### 1. Prerequisites
- Docker Desktop
- Gemini API key
- LINE Messaging API channel

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env — fill in GEMINI_API_KEY, LINE_CHANNEL_SECRET, LINE_ACCESS_TOKEN
```

### 3. Copy template
```bash
# Copy your quotation template DOCX
cp "ref/GO1XNN-VZ004up17.02.26.docx" templates/
```

### 4. Start services
```bash
docker compose up -d
```

### 5. Expose webhook (local dev)
```bash
# Install ngrok then:
ngrok http 8000
# Set your ngrok URL as the LINE webhook: https://<ngrok-url>/webhook/line
```

### 6. Verify
- API health: http://localhost:8000/health
- DB health: http://localhost:8000/health/db
- n8n UI: http://localhost:5678

## Project Structure

```
├── app/
│   ├── agents/
│   │   ├── base.py           # Base Gemini agent
│   │   ├── orchestrator.py   # Master coordinator
│   │   ├── extractor.py      # Document parser
│   │   ├── planner.py        # Itinerary planner
│   │   ├── content_creator.py # Thai content writer
│   │   ├── writer.py         # DOCX assembler
│   │   └── exporter.py       # n8n + LINE delivery
│   ├── routers/
│   │   ├── webhook.py        # LINE webhook handler
│   │   ├── trips.py          # Trip REST API
│   │   └── health.py         # Health checks
│   ├── services/
│   │   ├── line_service.py   # LINE SDK wrapper
│   │   └── session_service.py # Session management
│   ├── config.py             # Settings (pydantic)
│   ├── database.py           # SQLAlchemy async engine
│   ├── models.py             # ORM models
│   └── main.py               # FastAPI app
├── db/
│   └── init/
│       ├── 00_extensions.sql # pgvector extension
│       ├── 01_travel_schema.sql
│       └── 02_agent_memory.sql
├── templates/                # DOCX templates
├── data/
│   ├── uploads/              # Incoming quotation docs
│   └── outputs/              # Generated DOCX/PDF
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Development Phases

| Phase | Status | Description |
|---|---|---|
| 1. Setup & Configuration | ✅ Done | Docker, DB, FastAPI skeleton |
| 2. Agent Development | ✅ Done | All 6 agents implemented |
| 3. Database & Memory | 🔲 Next | ORM, pgvector, Redis caching |
| 4. Integration | 🔲 Planned | End-to-end pipeline testing |
| 5. Testing & Deployment | 🔲 Planned | QA, GCP Cloud Run |
