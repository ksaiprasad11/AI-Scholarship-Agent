# AI Scholarship Agent

Self-learning browser agent that helps students discover scholarships and complete applications — with mandatory human approval before final submission.

---

## Prerequisites

| Tool | Version |
|---|---|
| Python | 3.11+ |
| Node.js | 20.6+ |
| npm | 10+ |
| webcmd CLI | `npm install -g @agentrhq/webcmd` (required for browser automation only) |

---

## Quick Start

### 1 — Backend

```bash
cd backend

# Copy and fill in environment variables (LLM_API_KEY is the only required one)
cp .env.example .env

# Install Python dependencies
pip install -r requirements.txt

# Start the API server (auto-reloads on file change)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The SQLite database is created automatically at `backend/data/scholarship_agent.db` on first startup. No migration step is needed.

### 2 — Frontend

```bash
cd frontend

# Copy environment file
cp .env.local.example .env.local

# Install dependencies
npm install

# Start the dev server
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

> **Windows note:** The dev script runs `next dev --webpack` because the native SWC binary is not available on all Windows setups. This is normal and does not affect functionality.

### 3 — webcmd (browser automation — optional for MVP)

```bash
npm install -g @agentrhq/webcmd
webcmd skills add   # configure for your agent harness
webcmd doctor       # verify setup
```

webcmd is only needed when the agent runs actual scholarship portal automation. The rest of the app works without it.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default |
|---|---|---|
| `LLM_PROVIDER` | `openai` \| `anthropic` \| `openai_compat` | `openai` |
| `LLM_MODEL` | Model name | `gpt-4o` |
| `LLM_API_KEY` | API key for the LLM provider | *(required)* |
| `LLM_BASE_URL` | Base URL — only for `openai_compat` | — |
| `DATABASE_URL` | SQLite async connection URL | `sqlite+aiosqlite:///./data/scholarship_agent.db` |
| `UPLOADS_DIR` | Local directory for student document uploads | `./uploads` |
| `WEBCMD_PROFILE` | webcmd browser profile name | `default` |
| `WEBCMD_CLI_PATH` | Path to webcmd binary | `webcmd` |
| `CORS_ORIGINS` | Comma-separated allowed CORS origins | `http://localhost:3000` |

### Frontend (`frontend/.env.local`)

| Variable | Description | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Backend base URL | `http://localhost:8000` |

---

## Student Profile Module

### What it stores

The student profile captures all information commonly required by Indian scholarship portals. Every field is optional — the student provides only what is needed.

| Section | Fields |
|---|---|
| Personal | Full name, date of birth, gender, mobile, email |
| Location | Current state, district, domicile state |
| Category | Caste/social category, religion, differently-abled status |
| Academic | Education level, college name & type, university, course, branch, current year, total years |
| Scores | Latest percentage (0–100), CGPA (0–10), GPA (0–4), 12th %, 10th % |
| Financial | Annual family income (INR) |
| Other | Languages, activities/awards, personal statement |

### API endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/profiles` | Create a profile |
| `GET` | `/profiles` | List all profiles |
| `GET` | `/profiles/{id}` | Get a single profile |
| `PUT` | `/profiles/{id}` | Update a profile (partial — only sent fields change) |
| `DELETE` | `/profiles/{id}` | Delete a profile |

### Testing the Profile API manually

With the backend running:

```bash
# Create a profile
curl -X POST http://localhost:8000/profiles \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Priya Sharma",
    "state": "Maharashtra",
    "district": "Pune",
    "category": "obc",
    "education_level": "ug",
    "college_name": "College of Engineering Pune",
    "course": "B.Tech",
    "branch": "Computer Science",
    "current_year": 2,
    "total_years": 4,
    "percentage": 84.5,
    "cgpa": 8.4,
    "annual_income": 280000
  }'

# List all profiles
curl http://localhost:8000/profiles

# Get a specific profile (replace ID)
curl http://localhost:8000/profiles/<id>

# Update specific fields only
curl -X PUT http://localhost:8000/profiles/<id> \
  -H "Content-Type: application/json" \
  -d '{"current_year": 3, "percentage": 87.2}'

# Delete
curl -X DELETE http://localhost:8000/profiles/<id>
```

Interactive API docs are available at [http://localhost:8000/docs](http://localhost:8000/docs).

### Validation rules (server-side, enforced by Pydantic)

| Rule | Error |
|---|---|
| `dob` must be `YYYY-MM-DD` | 422 |
| `percentage` must be 0–100 | 422 |
| `cgpa` must be 0–10 | 422 |
| `gpa` must be 0–4 | 422 |
| `annual_income` must be ≥ 0 | 422 |
| `current_year` must not exceed `total_years` | 422 |
| `phone` must contain 7–15 digits | 422 |
| `email` must contain `@` | 422 |
| `full_name` must be at least 2 characters | 422 |

The same rules are also enforced client-side in the form before the request is sent.

### Testing the frontend form

1. Open [http://localhost:3000/profile](http://localhost:3000/profile).
2. Click **New Profile**.
3. Fill in at least **Full Name** and **Current State** (minimum meaningful profile).
4. Submit — the card should appear in the list.
5. Click **Edit** to update any field.
6. Observe that only the changed fields are sent to the API (partial update).

---

## Project Structure

```
ai-scholarship-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, lifespan DB init
│   │   ├── config.py            # Settings loaded from environment variables
│   │   ├── database.py          # Async SQLAlchemy engine + session factory
│   │   ├── models/
│   │   │   ├── profile.py       # Student profile ORM model (all scholarship fields)
│   │   │   ├── document.py      # Uploaded documents
│   │   │   ├── scholarship.py   # Scholarship catalog
│   │   │   ├── workflow_memory.py
│   │   │   └── agent_run.py     # AgentRun, RunStep, SubmissionEvidence
│   │   ├── schemas/
│   │   │   └── profile.py       # Pydantic schemas with full validation
│   │   ├── routers/
│   │   │   └── profiles.py      # CRUD endpoints
│   │   ├── services/
│   │   │   └── profile_service.py  # Business logic
│   │   ├── agent/               # Orchestrator + agents (stubs for future tasks)
│   │   ├── browser/             # BrowserService interface + webcmd adapter
│   │   └── llm/                 # LLM provider abstraction (OpenAI/Anthropic/compat)
│   ├── data/                    # SQLite database (auto-created)
│   ├── uploads/                 # Student document uploads (local)
│   └── requirements.txt
│
└── frontend/
    ├── app/
    │   ├── page.tsx             # Dashboard
    │   ├── profile/             # Profile list + create
    │   ├── profile/[id]/        # Edit profile
    │   ├── scholarships/        # Scholarship list + match
    │   ├── runs/[id]/           # Live run view (activity feed)
    │   ├── runs/[id]/review/    # Approval gate
    │   └── workflows/           # Learned workflow memories
    ├── components/
    │   ├── ProfileForm.tsx      # Multi-section scholarship profile form
    │   ├── ProfileListPage.tsx  # Profile cards with summary
    │   └── ui/                  # shadcn/ui components
    └── lib/
        ├── api.ts               # Typed API client
        └── types.ts             # TypeScript types (mirror backend schemas)
```

---

## Safety Model

- The agent **never submits** an application without explicit student approval.
- `POST /runs/{id}/approve` is rejected unless `status == AWAITING_APPROVAL`.
- No CAPTCHA bypassing, OTP interception, or security circumvention.
- All student data stays in local SQLite — nothing is sent externally except to the configured LLM provider for matching/filling.
- Documents are stored locally and referenced by path only.

---

## API Docs

With the backend running:
- Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
- ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## Scholarship Discovery & Eligibility Module

### Seed data

8 scholarships are pre-loaded. Run the seed script any time to reset them:

```bash
cd backend
python scripts/seed_scholarships.py
```

Scholarships marked `[DEMO]` are synthetic sample data for development. The 3 real records (Central Sector, Post-Matric SC, Post-Matric OBC) reference the official NSP portal at `https://scholarships.gov.in`.

### Eligibility engine

The engine is **fully deterministic — no LLM involved**. It evaluates each scholarship criterion against the student profile using hard rules:

| Criterion | Rule |
|---|---|
| Education level | Profile level must meet or exceed minimum |
| Course / branch | Case-insensitive partial match against allowed list |
| Percentage | Direct comparison; falls back to CGPA×9.5 if percentage missing |
| CGPA | Direct comparison; falls back to percentage÷9.5 if CGPA missing |
| 12th percentage | Direct comparison |
| Annual income | Must be ≤ cap |
| State / domicile | Exact match against allowed states list |
| Category | Exact match (sc, st, obc, obc_ncl, ews, general, minority) |
| Gender | Exact match |
| Differently-abled | Boolean check |

**Missing information is never a hard fail.** If a profile field needed for evaluation is absent, it's reported in `missing_information` and excluded from the score — the student may still be eligible once they complete their profile.

**Score formula:** `sum(passed weights) / sum(all applicable weights)` — missing fields are excluded from both numerator and denominator.

### Eligibility API endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/scholarships` | List all with optional filters |
| `GET` | `/scholarships?category=sc` | Filter by category |
| `GET` | `/scholarships?education_level=ug` | Filter by education level |
| `GET` | `/scholarships?state=Maharashtra` | Filter by state |
| `GET` | `/scholarships?search=women` | Text search (name + provider) |
| `GET` | `/scholarships/eligible/{profile_id}` | Run eligibility engine for a profile |
| `GET` | `/scholarships/{id}` | Get a single scholarship |

### Testing eligibility via API

```bash
# List all scholarships
curl http://localhost:8000/scholarships

# Check eligibility for a profile (replace the ID)
curl http://localhost:8000/scholarships/eligible/<profile_id>
```

Each result in the eligibility response contains:
```json
{
  "scholarship": { ... },
  "eligible": true,
  "match_score": 0.92,
  "matched_criteria": [{ "criterion": "Category", "detail": "obc is eligible" }],
  "failed_criteria": [],
  "missing_information": [{ "field": "twelfth_percentage", "criterion": "..." }]
}
```

### Frontend scholarships page

1. Open [http://localhost:3000/scholarships](http://localhost:3000/scholarships).
2. All 8 scholarships are shown sorted by deadline.
3. Select a profile and click **Check Eligibility** — results are sorted eligible-first with match scores.
4. Expand any card to see the full eligibility breakdown, required documents, and additional rules.
5. Use the **Filters** button to filter by category or education level.
6. Use the sort dropdown to reorder by deadline, match score, or amount.

---

## Orchestrator Implementation

The agent orchestrator executes a complete 10-step workflow with real-time SSE updates and user approval gating.

### Features

✅ Full workflow automation  
✅ Real-time progress tracking via SSE  
✅ User approval before submission  
✅ Cancellation support at any stage  
✅ Database persistence & audit logging  
✅ Synchronous background execution  
✅ Demo data support  

### Workflow Steps

1. Browse Scholarship Portal
2. Extract Scholarship Details
3. Validate Profile Data
4. Fill Personal Information
5. Fill Academic Details
6. Fill Financial Information
7. Prepare Submission (approval gate)
8. Submit Application
9. Capture Confirmation
10. Process Complete

### API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/runs` | Create and start a new agent run |
| `GET` | `/runs` | List all runs (sorted by recency) |
| `GET` | `/runs/{id}` | Get run details with all steps |
| `GET` | `/runs/{id}/stream` | SSE stream for real-time updates |
| `POST` | `/runs/{id}/approve` | Approve submission at approval gate |
| `POST` | `/runs/{id}/cancel` | Cancel an in-progress run |

---

| Module | Status |
|---|---|
| Backend skeleton — models, schemas, routers, services | ✅ Complete |
| **Student Profile — full CRUD + validation** | ✅ Complete |
| LLM provider abstraction (OpenAI / Anthropic / compat) | ✅ Complete |
| BrowserService interface + webcmd adapter | ✅ Complete |
| Frontend skeleton — dashboard, navigation, layout | ✅ Complete |
| Frontend Profile module — form, list, edit | ✅ Complete |
| Document upload service | ✅ Complete |
| **Scholarship matching — DiscoveryAgent** | ✅ Complete |
| **Portal exploration + workflow learning** | ✅ Complete |
| **Form filling agent** | ✅ Complete |
| **Orchestrator with approval gating** | ✅ Complete |
| **Real-time SSE streaming** | ✅ Complete |
| Recovery agent | 🔲 Future |