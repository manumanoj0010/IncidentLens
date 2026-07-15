# IncidentLens

**AI-powered production incident investigation platform.**

IncidentLens helps software engineers analyze production failures using Retrieval-Augmented Generation (RAG), hybrid retrieval, semantic search, and LLMs. It is designed to feel like a real investigation tool — not a chatbot.

## Key Features

- **Incident Management** — Create, track, and manage production incidents with severity and status
- **Evidence Upload** — Upload logs (.log, .txt, .json, .csv, .md, .pdf) with automatic parsing
- **Log Parsing** — Extracts structured events (timestamp, severity, service, message, trace ID, host)
- **Timeline Generation** — Chronological view of all events merged from multiple sources
- **Document Chunking + Embeddings** — Runbooks, architecture docs, and incident reports chunked and embedded via OpenAI
- **Hybrid Retrieval (RAG)** — Combines SQL keyword search + severity filtering + pgvector semantic search
- **Similar Incident Search** — Finds historical incidents with similar patterns using embedding similarity
- **AI Assistant** — Ask investigation questions; responses cite specific evidence with confidence scoring
- **Confidence Engine** — Explains WHY a confidence level is assigned based on evidence type coverage
- **Root-Cause Hypotheses** — AI-generated hypotheses scored and ranked with evidence gaps identified
- **Incident Reports** — Full postmortem generation (executive summary, timeline, impact, resolution, lessons learned)
- **Incident Replay** — Animated step-by-step timeline replay for memorable demos
- **Security** — Redacts API keys, tokens, passwords, connection strings before sending to LLM

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        React Frontend                         │
│  (TypeScript, Vite, TailwindCSS, TanStack Query, Router)     │
└─────────────────────────────┬────────────────────────────────┘
                              │ REST API
┌─────────────────────────────▼────────────────────────────────┐
│                       FastAPI Backend                          │
│  ┌─────────┐ ┌──────────┐ ┌───────────┐ ┌────────────────┐  │
│  │ Incident│ │File Upload│ │Log Parser │ │Embedding Service│  │
│  │ Service │ │  Service  │ │  Service  │ │  (OpenAI)      │  │
│  └─────────┘ └──────────┘ └───────────┘ └────────────────┘  │
│  ┌─────────┐ ┌──────────┐ ┌───────────┐ ┌────────────────┐  │
│  │Retrieval│ │  LLM     │ │Confidence │ │  Report        │  │
│  │ Engine  │ │ Service  │ │  Engine   │ │  Generator     │  │
│  └─────────┘ └──────────┘ └───────────┘ └────────────────┘  │
└─────────────────────────────┬────────────────────────────────┘
                              │
┌─────────────────────────────▼────────────────────────────────┐
│              PostgreSQL 16 + pgvector (HNSW)                   │
│  Tables: users, incidents, sources, events, document_chunks,  │
│          investigation_queries, hypotheses, incident_reports   │
└──────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Docker & Docker Compose

### Run (Development)
```bash
git clone <repo-url> && cd IncidentLens
cp .env.example .env
docker compose up --build
```

The app auto-seeds with demo data on first run.

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **API Docs (OpenAPI):** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health
- **Demo Login:** `demo@incidentlens.dev` / `demo1234`

### Run (Production)
```bash
cp .env.production .env
# Edit .env with real secrets
docker compose -f docker-compose.prod.yml up --build -d
```

## Tech Stack

| Layer      | Technology |
|------------|------------|
| Frontend   | React 19, TypeScript (strict), Vite, TailwindCSS, TanStack Query, React Router 7 |
| Backend    | Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2 |
| Database   | PostgreSQL 16 + pgvector (HNSW indexes) |
| AI         | OpenAI text-embedding-3-small (1536d), gpt-4o-mini |
| Deploy     | Docker (multi-stage), Docker Compose, Render |

## Project Structure

```
IncidentLens/
├── frontend/                 # React + TypeScript + Vite
│   ├── src/
│   │   ├── components/       # Reusable UI (TimelineView, IncidentReplay)
│   │   ├── contexts/         # Auth context
│   │   ├── hooks/            # React Query hooks (incidents, sources, events, etc.)
│   │   ├── lib/              # API client
│   │   ├── pages/            # Route pages
│   │   └── types/            # TypeScript interfaces
│   ├── Dockerfile            # Multi-stage (dev + nginx production)
│   └── nginx.conf            # Production reverse proxy config
├── backend/                  # FastAPI + SQLAlchemy
│   ├── app/
│   │   ├── api/              # Route handlers (auth, incidents, sources, events, assistant, hypotheses, reports, search)
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Business logic (log_parser, chunking, embedding, retrieval, llm, confidence, hypothesis, report, redaction)
│   │   ├── config.py         # Settings (env vars)
│   │   ├── database.py       # Connection pool
│   │   ├── main.py           # App factory
│   │   └── seed.py           # Demo data seeder
│   ├── alembic/              # Database migrations (001-006)
│   └── Dockerfile            # Multi-stage (dev + production with workers)
├── demo-data/                # Sample incident scenario files
├── docker-compose.yml        # Development
├── docker-compose.prod.yml   # Production
├── render.yaml               # Render.com deployment config
└── README.md
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Login (returns JWT) |
| GET | `/api/v1/dashboard` | Dashboard stats + recent incidents |
| CRUD | `/api/v1/incidents` | Create, list, get, update, delete incidents |
| POST | `/api/v1/incidents/:id/sources` | Upload evidence file |
| GET | `/api/v1/incidents/:id/sources` | List sources |
| GET | `/api/v1/incidents/:id/events` | List parsed timeline events |
| POST | `/api/v1/incidents/:id/assistant/ask` | Ask AI investigation question |
| GET | `/api/v1/incidents/:id/assistant/history` | Query history |
| POST | `/api/v1/incidents/:id/hypotheses/generate` | Generate root-cause hypotheses |
| GET | `/api/v1/incidents/:id/hypotheses` | List hypotheses |
| POST | `/api/v1/incidents/:id/reports/generate` | Generate postmortem report |
| POST | `/api/v1/search` | Semantic search across documents |
| POST | `/api/v1/search/retrieve` | Hybrid retrieval (events + chunks) |
| GET | `/api/v1/search/similar/:id` | Find similar incidents |
| GET | `/health` | Health check |

## Demo Scenario

The seed data demonstrates a **"Payroll Export Failure"** incident:

1. `mongo-connector` deployed at 08:38 (rolling update resets all DB connections)
2. Payroll worker starts at 08:41 (3 min later, pool not yet warmed)
3. Database connection timeout → worker fails after 3 retries
4. Alert fires, service goes unhealthy
5. Connection restores at 08:43 after pool warms up

The platform identifies that the **worker started before database connection pool readiness** with Medium-High confidence.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | (docker default) |
| `SECRET_KEY` | JWT signing key | `change-me-in-production` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:5173` |
| `OPENAI_API_KEY` | OpenAI API key (optional — app works without it) | empty |
| `DEBUG` | Enable debug mode | `false` |

## Development Phases

- [x] Phase 1 — Scaffolding, Docker, PostgreSQL + pgvector, Auth, Base Layout
- [x] Phase 2 — Incident CRUD, Dashboard, Incident Detail
- [x] Phase 3 — File Upload, Source Management, Background Processing
- [x] Phase 4 — Log Parsing, Timeline Generation, Structured Events
- [x] Phase 5 — Chunking, Embeddings, pgvector Indexing
- [x] Phase 6 — Hybrid Retrieval, Similar Incident Search
- [x] Phase 7 — AI Assistant, Citations, Context Assembly
- [x] Phase 8 — Confidence Engine, Root-Cause Hypotheses
- [x] Phase 9 — Incident Report Generation
- [x] Phase 10 — Demo Data, Seed Script, Performance Indexes
- [x] Phase 11 — Deployment, Documentation, Incident Replay, Polish

## License

Private — Portfolio Project
