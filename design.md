# AI Scholarship Agent — System Design

## 1. High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                          Browser (Student)                            │
│                    Next.js 15 / React / TypeScript                   │
│          Profile UI · Scholarship List · Application Review          │
│               Activity Feed · Approval Gate · Log Viewer             │
└────────────────────────────┬─────────────────────────────────────────┘
                             │  REST + SSE
┌────────────────────────────▼─────────────────────────────────────────┐
│                       FastAPI Backend                                 │
│                                                                       │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────────────────┐ │
│  │ Profile API  │  │ Scholarship  │  │      Agent Execution API    │ │
│  │ /profiles    │  │ API          │  │  /runs  /runs/{id}/approve  │ │
│  └──────────────┘  │ /scholarships│  └────────────┬────────────────┘ │
│                    └──────────────┘               │                  │
│  ┌──────────────────────────────────────────────────────────────────┐ │
│  │                    Agent Orchestrator                            │ │
│  │  DiscoveryAgent · ApplicationAgent · RecoveryAgent              │ │
│  └──────────┬────────────────────────┬─────────────────────────────┘ │
│             │                        │                               │
│  ┌──────────▼───────┐     ┌──────────▼───────────────────────────┐  │
│  │  LLM Provider    │     │         BrowserService               │  │
│  │  Abstraction     │     │    (webcmd CLI Adapter)              │  │
│  │  (OpenAI/        │     │  session · snapshot · run · fetch    │  │
│  │  Anthropic/etc.) │     └──────────────────────────────────────┘  │
│  └──────────────────┘                │                               │
│                                      │ subprocess / CLI              │
│  ┌───────────────────────────────────▼──────────────────────────┐   │
│  │                    SQLite Database                            │   │
│  │  profiles · documents · scholarships · workflow_memories     │   │
│  │  agent_runs · run_steps · submission_evidence                │   │
│  └───────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
                             │ webcmd CLI
┌────────────────────────────▼─────────────────────────────────────────┐
│                      webcmd (local daemon)                            │
│               Browser Sessions · Site Memory · Profiles              │
│                   Live Playwright-style browser control              │
└──────────────────────────────────────────────────────────────────────┘
                             │
                    Scholarship Portals
                 (live websites on the internet)
```

---

## 2. Repository / Folder Structure

```
ai-scholarship-agent/
│
├── frontend/                        # Next.js app
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx                 # Home / dashboard
│   │   ├── profile/
│   │   │   ├── page.tsx             # Create / edit student profile
│   │   │   └── [id]/page.tsx
│   │   ├── scholarships/
│   │   │   ├── page.tsx             # Matched scholarship list
│   │   │   └── [id]/page.tsx        # Scholarship detail
│   │   └── runs/
│   │       ├── [id]/page.tsx        # Live run view (activity feed)
│   │       └── [id]/review/page.tsx # Pre-submission review + approval
│   ├── components/
│   │   ├── ui/                      # shadcn/ui components
│   │   ├── ProfileForm.tsx
│   │   ├── ScholarshipCard.tsx
│   │   ├── ActivityFeed.tsx
│   │   ├── ApprovalGate.tsx
│   │   └── FormPreview.tsx
│   ├── lib/
│   │   ├── api.ts                   # Typed API client (fetch wrappers)
│   │   └── types.ts                 # Shared TypeScript types
│   ├── components.json              # shadcn config
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   └── package.json
│
├── backend/                         # FastAPI app
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory
│   │   ├── config.py                # Settings (env vars, Pydantic BaseSettings)
│   │   ├── database.py              # SQLAlchemy async engine + session
│   │   │
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── profile.py
│   │   │   ├── scholarship.py
│   │   │   ├── workflow_memory.py
│   │   │   ├── agent_run.py
│   │   │   └── document.py
│   │   │
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   │   ├── profile.py
│   │   │   ├── scholarship.py
│   │   │   ├── agent_run.py
│   │   │   └── workflow_memory.py
│   │   │
│   │   ├── routers/                 # FastAPI routers
│   │   │   ├── profiles.py
│   │   │   ├── scholarships.py
│   │   │   ├── documents.py
│   │   │   ├── runs.py              # start run, stream steps, approve
│   │   │   └── workflows.py         # inspect / delete workflow memories
│   │   │
│   │   ├── agent/                   # Agent orchestration
│   │   │   ├── orchestrator.py      # Top-level run controller
│   │   │   ├── discovery_agent.py   # Scholarship matching (LLM)
│   │   │   ├── application_agent.py # Form filling orchestration
│   │   │   ├── recovery_agent.py    # Failure detection and re-learn
│   │   │   └── prompts/             # System and task prompt templates
│   │   │       ├── match.txt
│   │   │       ├── explore.txt
│   │   │       ├── fill.txt
│   │   │       └── recover.txt
│   │   │
│   │   ├── browser/                 # Browser abstraction layer
│   │   │   ├── service.py           # BrowserService interface
│   │   │   └── webcmd_adapter.py    # webcmd CLI implementation
│   │   │
│   │   ├── llm/                     # LLM provider abstraction
│   │   │   ├── provider.py          # Abstract base + factory
│   │   │   ├── openai_provider.py
│   │   │   ├── anthropic_provider.py
│   │   │   └── openai_compat.py     # Generic OpenAI-compatible provider
│   │   │
│   │   └── services/
│   │       ├── profile_service.py
│   │       ├── scholarship_service.py
│   │       ├── workflow_service.py
│   │       └── document_service.py
│   │
│   ├── migrations/                  # Alembic migrations
│   ├── data/
│   │   └── scholarships_seed.json   # Initial scholarship dataset
│   ├── uploads/                     # Student document uploads (local)
│   ├── requirements.txt
│   ├── .env.example
│   └── alembic.ini
│
├── requirements.md
├── design.md
├── tasks.md
└── README.md
```

---

## 3. Component Descriptions

### 3.1 Frontend Components

**ProfileForm** — Multi-step form for student profile creation and editing. Sections: personal info, academic background, financial info, essays, documents. Built with shadcn/ui Form, Input, Select, Textarea, and file upload.

**ScholarshipCard** — Displays scholarship name, deadline, amount, provider, and an eligibility badge. Used in the scholarship list and detail pages.

**ActivityFeed** — Real-time feed of agent steps, consuming a Server-Sent Events (SSE) stream from `GET /runs/{id}/stream`. Each step shows: icon (spinner / check / error), step name, timestamp, and optional detail text.

**ApprovalGate** — Shown when the agent has filled the form and is waiting for student approval. Displays a read-only snapshot of all filled fields and documents. Contains the "Approve and Submit" button and a "Cancel" button. The approval call is `POST /runs/{id}/approve`.

**FormPreview** — Read-only table of field name → filled value, shown inside ApprovalGate and also after submission as the confirmation receipt.

### 3.2 Backend Routers

**`/profiles`** — CRUD for student profiles. `POST /profiles` · `GET /profiles/{id}` · `PUT /profiles/{id}` · `DELETE /profiles/{id}`.

**`/scholarships`** — Read scholarship list. `GET /scholarships` (with query params for filters) · `POST /scholarships/match` (triggers LLM matching for a profile).

**`/documents`** — Upload and list documents for a profile. `POST /profiles/{id}/documents` (multipart) · `GET /profiles/{id}/documents`.

**`/runs`** — Agent execution lifecycle. `POST /runs` (start a run) · `GET /runs/{id}` · `GET /runs/{id}/stream` (SSE) · `POST /runs/{id}/approve` · `POST /runs/{id}/cancel`.

**`/workflows`** — Inspect learned workflow memories. `GET /workflows?domain=...` · `DELETE /workflows/{id}`.

### 3.3 Agent Layer

**Orchestrator** (`orchestrator.py`) — Coordinates the full run lifecycle. Accepts a `RunRequest` (profile ID + scholarship ID), creates a `AgentRun` record, and drives the state machine:

```
CREATED → EXPLORING → FILLING → AWAITING_APPROVAL → SUBMITTING → COMPLETED
                                                   ↘ CANCELLED
Any state → FAILED → (optional) RECOVERING → back to FILLING
```

Each state transition emits a `RunStep` event persisted to the DB and pushed to the SSE stream.

**DiscoveryAgent** — Uses the LLM provider to rank and explain scholarship matches. Input: profile fields. Output: ranked scholarship list with eligibility rationale per item.

**ApplicationAgent** — Drives form filling using BrowserService. Steps: open portal, load workflow memory, verify live page, map profile fields to form fields (LLM-assisted), fill fields, attach documents, capture snapshot for review.

**RecoveryAgent** — Invoked when a workflow step fails. Captures the live snapshot, asks the LLM to identify the equivalent interactive element or navigation path, executes the recovered action, and returns the updated step definition.

### 3.4 BrowserService (webcmd Adapter)

The `BrowserService` abstract interface exposes these operations:

```python
class BrowserService(Protocol):
    async def create_session(self, profile: str, label: str) -> str
    async def close_session(self, session_id: str) -> None
    async def navigate(self, session_id: str, url: str) -> SnapshotResult
    async def snapshot(self, session_id: str, mode: str = "act") -> SnapshotResult
    async def run_program(self, session_id: str, js: str, timeout: int = 45) -> RunResult
    async def fetch_url(self, url: str) -> FetchResult
```

`WebcmdAdapter` implements this interface by invoking the `webcmd` CLI as a subprocess and parsing its JSON output.

```python
# Example internal call — never exposed outside the adapter
result = await self._run_cli([
    "webcmd", "--profile", profile,
    "--session", session_id,
    "browser", "snapshot",
    "--snapshot-mode", "act",
    "-f", "json"
])
```

The agent code always calls `BrowserService` methods, never webcmd CLI commands directly. This keeps the webcmd contract isolated to one file.

### 3.5 LLM Provider Abstraction

```python
class LLMProvider(Protocol):
    async def complete(self, messages: list[Message], **kwargs) -> str: ...
    async def complete_structured(self, messages: list[Message], schema: type[T]) -> T: ...
```

Provider is selected at startup by reading `LLM_PROVIDER` from the environment:

| `LLM_PROVIDER` value | Implementation class |
|---|---|
| `openai` | `OpenAIProvider` (uses `openai` SDK) |
| `anthropic` | `AnthropicProvider` (uses `anthropic` SDK) |
| `openai_compat` | `OpenAICompatProvider` (custom base URL, any OpenAI-compatible API) |

### 3.6 Database Schema

```sql
-- Student profile
CREATE TABLE profiles (
    id          TEXT PRIMARY KEY,
    created_at  DATETIME,
    updated_at  DATETIME,
    full_name   TEXT,
    dob         TEXT,
    nationality TEXT,
    gpa         REAL,
    field       TEXT,
    degree      TEXT,
    languages   TEXT,     -- JSON array
    activities  TEXT,     -- JSON array
    essays      TEXT,     -- JSON object keyed by essay prompt
    financial   TEXT      -- JSON object
);

-- Uploaded documents
CREATE TABLE documents (
    id          TEXT PRIMARY KEY,
    profile_id  TEXT REFERENCES profiles(id),
    name        TEXT,
    type        TEXT,       -- "transcript", "recommendation", "essay", "other"
    file_path   TEXT,       -- local path under uploads/
    created_at  DATETIME
);

-- Scholarship catalog
CREATE TABLE scholarships (
    id          TEXT PRIMARY KEY,
    name        TEXT,
    provider    TEXT,
    url         TEXT,
    deadline    TEXT,
    amount      TEXT,
    currency    TEXT,
    criteria    TEXT        -- JSON: {gpa_min, degree, nationality, field, ...}
);

-- Learned portal workflows
CREATE TABLE workflow_memories (
    id          TEXT PRIMARY KEY,
    domain      TEXT,           -- e.g. "apply.fundingbody.org"
    scholarship_id TEXT REFERENCES scholarships(id),
    version     INTEGER,
    steps       TEXT,           -- JSON array of WorkflowStep
    created_at  DATETIME,
    updated_at  DATETIME
);

-- Agent run lifecycle
CREATE TABLE agent_runs (
    id              TEXT PRIMARY KEY,
    profile_id      TEXT REFERENCES profiles(id),
    scholarship_id  TEXT REFERENCES scholarships(id),
    status          TEXT,   -- CREATED|EXPLORING|FILLING|AWAITING_APPROVAL|SUBMITTING|COMPLETED|FAILED|CANCELLED|RECOVERING
    started_at      DATETIME,
    completed_at    DATETIME,
    error           TEXT
);

-- Individual steps within a run
CREATE TABLE run_steps (
    id          TEXT PRIMARY KEY,
    run_id      TEXT REFERENCES agent_runs(id),
    step_name   TEXT,
    status      TEXT,       -- RUNNING|SUCCESS|FAILED|SKIPPED
    detail      TEXT,       -- JSON detail payload
    snapshot    TEXT,       -- URL or base64 of browser screenshot
    created_at  DATETIME
);

-- Submission evidence
CREATE TABLE submission_evidence (
    id              TEXT PRIMARY KEY,
    run_id          TEXT REFERENCES agent_runs(id),
    confirmation    TEXT,   -- extracted confirmation text
    screenshot_path TEXT,
    captured_at     DATETIME
);
```

---

## 4. How webcmd Fits into the Architecture

webcmd is a self-learning browser CLI. It provides:

1. **`webcmd session create`** — Creates a named browser workspace (Session) inside a Profile. The agent uses a dedicated session per scholarship run.
2. **`webcmd browser snapshot --snapshot-mode act`** — Returns a structured representation of the current page's interactive elements, which the agent reads to understand form fields and navigation controls.
3. **`webcmd browser run --stdin`** — Executes a small Playwright-style JS program inside the session: `page.goto`, `page.fill`, `page.click`, `page.locator`, network inspection. The agent sends these programs to fill fields, upload documents, and navigate.
4. **`webcmd web fetch --url`** — Fetches a public URL without opening a browser. Used for scholarship portals that render server-side HTML to extract basic page info before opening a full session.
5. **`webcmd session close`** — Releases the browser session after the run.

The webcmd site-memory layer automatically captures navigational context as the agent uses the browser. This is transparent to the agent code; the agent always invokes `BrowserService` methods, and the adapter handles CLI construction and JSON output parsing.

---

## 5. Self-Learning Workflow

```
Run starts
    │
    ▼
Load WorkflowMemory for (domain, scholarship_id) from DB
    │
    ├── Found? ── Yes ──► Use memory steps as hints (soft plan)
    │                         │
    └── Not found? ──────────►│
                              │
                              ▼
                    Open webcmd session
                    Navigate to portal URL
                    Snapshot page (act mode)
                              │
                              ▼
                    LLM: "Given this page snapshot, what
                    are the steps to start an application?"
                    → structured WorkflowStep[] response
                              │
                              ▼
                    Execute each step via browser run program
                    After each step: snapshot → verify
                              │
                              ▼
                    Persist learned WorkflowMemory to DB
                              │
                              ▼
                    Continue to form filling
```

**WorkflowStep** structure:
```json
{
  "step_id": "step_1",
  "type": "navigate | click | fill | select | upload | wait | verify",
  "selector_hint": "CSS/text description of the target element",
  "value": "value to fill (if type=fill)",
  "field_key": "profile field key (if type=fill)",
  "description": "human-readable step description"
}
```

The memory is guidance, not a script. On each run, the agent verifies the live page before relying on a remembered step. If a step fails, the `RecoveryAgent` takes over.

---

## 6. Recovery Mechanism

```
Step N fails (element not found / unexpected page state)
    │
    ▼
RecoveryAgent invoked
    │
    ▼
browser snapshot (act mode) — capture current page state
    │
    ▼
LLM prompt: "The workflow expected [step description] but
the page looks like [snapshot]. Identify the equivalent
action on the current page and return an updated WorkflowStep."
    │
    ├── LLM returns updated step
    │       │
    │       ▼
    │   Execute updated step
    │       │
    │       ├── Success ──► Replace failed step in WorkflowMemory
    │       │               Log recovery event (before/after diff)
    │       │               Resume run from recovered step
    │       │
    │       └── Failure ──► Escalate (see below)
    │
    └── LLM cannot identify equivalent action
            │
            ▼
        Mark run status = FAILED
        Return structured error to student:
          - Step that failed
          - Current page snapshot
          - Suggested manual action
        Agent stops. No partial submission.
```

Key invariants:
- Recovery is attempted at most **3 times per step** to prevent infinite loops.
- The agent never guesses values for form fields; it only recovers navigation/interaction steps.
- After recovery, the full workflow memory is updated atomically (new `version` number).
- Recovery events are stored in `run_steps` with `step_name = "recovery"` and a detail payload containing the before/after workflow diff.

---

## 7. Submission Approval Flow

```
ApplicationAgent fills form
    │
    ▼
Capture final form snapshot (all visible fields + values)
    │
    ▼
Run validation (required fields, file acceptance)
    │
    ├── Validation errors ──► Return errors to student
    │                         Student corrects → re-validate
    │
    └── Validation passes
            │
            ▼
        AgentRun status = AWAITING_APPROVAL
        Push SSE event: { type: "awaiting_approval", snapshot: ... }
            │
            ▼
        Frontend shows ApprovalGate
        Student reviews all fields and documents
            │
            ├── Student clicks "Cancel"
            │       │
            │       ▼
            │   POST /runs/{id}/cancel
            │   AgentRun status = CANCELLED
            │   Session closed
            │
            └── Student clicks "Approve and Submit"
                    │
                    ▼
                POST /runs/{id}/approve
                AgentRun status = SUBMITTING
                    │
                    ▼
                Agent executes submit action in browser
                    │
                    ▼
                Capture confirmation page text + screenshot
                Store in submission_evidence
                    │
                    ▼
                AgentRun status = COMPLETED
                SSE event: { type: "completed", evidence: ... }
```

The approval gate is enforced at **two levels**:
1. The backend `AgentRun` state machine rejects any submit action unless `status == AWAITING_APPROVAL`.
2. The agent code checks the run status before executing the submit browser program.

---

## 8. API Summary

| Method | Path | Description |
|---|---|---|
| POST | `/profiles` | Create student profile |
| GET | `/profiles/{id}` | Get profile |
| PUT | `/profiles/{id}` | Update profile |
| POST | `/profiles/{id}/documents` | Upload document |
| GET | `/profiles/{id}/documents` | List documents |
| GET | `/scholarships` | List/filter scholarships |
| POST | `/scholarships/match` | Match scholarships to profile |
| POST | `/runs` | Start an agent run |
| GET | `/runs/{id}` | Get run status and steps |
| GET | `/runs/{id}/stream` | SSE stream of run events |
| POST | `/runs/{id}/approve` | Student approves final submission |
| POST | `/runs/{id}/cancel` | Student cancels |
| GET | `/workflows` | List learned workflow memories |
| DELETE | `/workflows/{id}` | Delete a workflow memory |

---

## 9. Environment Variables

```
# LLM
LLM_PROVIDER=openai           # openai | anthropic | openai_compat
LLM_MODEL=gpt-4o
LLM_API_KEY=sk-...
LLM_BASE_URL=                 # only for openai_compat

# App
DATABASE_URL=sqlite+aiosqlite:///./data/scholarship_agent.db
UPLOADS_DIR=./uploads
SECRET_KEY=...                # for signing session tokens (future)

# webcmd
WEBCMD_PROFILE=default        # default webcmd profile name
WEBCMD_CLI_PATH=webcmd        # path to the webcmd binary

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000
```
