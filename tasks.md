# AI Scholarship Agent — Implementation Tasks

Status key: ✅ Complete · 🔲 Pending · 🚧 Partial

---

## Phase 0 — Project Scaffolding ✅

| Task | Status |
|---|---|
| 0.1 Repository structure, README, .gitignore | ✅ |
| 0.2 Backend project setup (FastAPI, uvicorn, config, health endpoint) | ✅ |
| 0.3 Frontend project setup (Next.js, Tailwind, shadcn) | ✅ |

---

## Phase 1 — Data Layer ✅

| Task | Status |
|---|---|
| 1.1 ORM models: Profile, Document, Scholarship, WorkflowMemory, AgentRun, RunStep, SubmissionEvidence | ✅ |
| 1.2 Pydantic schemas for all models | ✅ |
| 1.3 Scholarship seed data (8 records: 3 verified, 5 demo) + seed script | ✅ |

---

## Phase 2 — Backend API — Profiles and Documents ✅

| Task | Status |
|---|---|
| 2.1 ProfileService + /profiles CRUD endpoints with full validation | ✅ |
| 2.2 DocumentService + /profiles/{id}/documents (upload, list) — PDF/DOCX/PNG/JPG, 10 MB limit | ✅ |

---

## Phase 3 — Backend API — Scholarships ✅

| Task | Status |
|---|---|
| 3.1 ScholarshipService + GET /scholarships (filter: category, state, education_level, search) + GET /scholarships/{id} | ✅ |

---

## Phase 4 — LLM Provider Abstraction ✅

| Task | Status |
|---|---|
| 4.1 LLMProvider protocol + OpenAI, Anthropic, OpenAI-compat implementations + factory | ✅ |

---

## Phase 5 — Scholarship Discovery / Eligibility ✅

| Task | Status |
|---|---|
| 5.1 Deterministic eligibility engine (13 criteria, weighted scoring, no LLM) | ✅ |
| 5.2 GET /scholarships/eligible/{profile_id} — runs engine for all scholarships | ✅ |

---

## Phase 6 — Browser Service Layer ✅

| Task | Status |
|---|---|
| 6.1 BrowserService Protocol (create_session, close_session, navigate, snapshot, run_program, fetch_url) | ✅ |
| 6.2 WebcmdAdapter (asyncio subprocess, JSON parsing, typed exceptions) | ✅ |

---

## Phase 7 — Agent Orchestration 🚧

| Task | Status | Notes |
|---|---|---|
| 7.1 AgentRun state machine + /runs endpoints + SSE stream | ✅ | Stub orchestrator; state machine wired |
| 7.2 WorkflowService + /workflows endpoints | ✅ | |
| 7.3 ApplicationAgent.explore() — portal exploration + workflow learning | 🔲 | Requires webcmd installed |
| 7.4 ApplicationAgent.fill() — form filling | 🔲 | |
| 7.5 RecoveryAgent — failure detection, re-learn, update memory | 🔲 | |
| 7.6 ApplicationAgent.submit() — submission after approval | 🔲 | |
| 7.7 Orchestrator full wiring | 🔲 | |

---

## Phase 8 — Frontend ✅ (all pages implemented)

| Task | Status |
|---|---|
| 8.1 lib/api.ts typed client + SSE helper | ✅ |
| 8.2 Profile pages: list, create, edit + document upload | ✅ |
| 8.3 Scholarships page: list, filter, sort, eligibility check | ✅ |
| 8.4 Scholarship detail page: criteria table, eligibility breakdown, start application | ✅ |
| 8.5 Run view: SSE activity feed, status, cancel | ✅ |
| 8.6 Approval gate page: form preview, approve/cancel | ✅ |
| 8.7 Root layout: sidebar navigation, toast provider, responsive | ✅ |

---

## Phase 9 — Integration and Polish 🔲

| Task | Status | Notes |
|---|---|---|
| 9.1 End-to-end happy path test | 🔲 | Blocked on Phase 7 (webcmd) |
| 9.2 Recovery path test | 🔲 | Blocked on 7.5 |
| 9.3 Error and edge case hardening | 🔲 | |
| 9.4 Final README + environment docs | ✅ | Updated with profile and scholarship modules |

---

## What works right now (no webcmd required)

1. **Create student profiles** — all fields, full validation, document upload
2. **Browse scholarships** — 8 seed records with full criteria
3. **Check eligibility** — deterministic engine, instant results, match score + reasons
4. **Filter and sort** scholarships by category, education level, search term, amount, deadline
5. **View eligibility breakdown** per scholarship — matched/failed/missing criteria
6. **Dashboard** with live stats and guided workflow

## What requires webcmd (Phase 7)

- Opening a scholarship portal in a browser session
- Learning the application workflow
- Filling the form fields
- The approval gate and submission flow

---

## Next implementation steps (in order)

1. **Task 7.3** — `ApplicationAgent.explore()` — fetch portal, create webcmd session, snapshot, LLM-guided step discovery, persist WorkflowMemory
2. **Task 7.4** — `ApplicationAgent.fill()` — map profile fields → form fields, execute fill programs, capture snapshot, set AWAITING_APPROVAL
3. **Task 7.5** — `RecoveryAgent.recover()` — snapshot diff, LLM step recovery, workflow update
4. **Task 7.6** — `ApplicationAgent.submit()` — submit program, capture confirmation
5. **Task 7.7** — `Orchestrator` full state machine wiring
6. **Task 9.1** — End-to-end test

