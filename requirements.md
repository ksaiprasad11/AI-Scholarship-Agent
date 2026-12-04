# AI Scholarship Agent — Requirements

## Overview

AI Scholarship Agent is a hackathon MVP that helps students discover scholarships they are eligible for and guides them through completing scholarship applications on web portals. A self-learning browser agent explores unfamiliar portals, learns their workflow, and can reuse that knowledge on future visits. The student always approves the final submission before anything is sent.

---

## Actors

| Actor | Description |
|---|---|
| Student | Creates a profile, browses matched scholarships, selects one, reviews the prefilled application, and approves final submission. |
| Browser Agent | Explores the scholarship portal, fills the application, detects and recovers from website changes, and stops before submitting. |
| AI Orchestrator | Matches scholarships to the student profile, explains eligibility, drives the agent through tasks, and produces structured logs. |
| Admin (optional, post-MVP) | Manages the scholarship database and monitors agent executions. |

---

## Functional Requirements

### FR-01 Student Profile
- FR-01-1 A student can create a profile containing: full name, date of birth, nationality, GPA, field of study, degree level, languages, extracurricular activities, awards, financial information, and essay text blocks.
- FR-01-2 The student can upload supporting documents (PDF, DOCX, images) associated with the profile.
- FR-01-3 Profile data is stored locally in SQLite and never transmitted to external services without the student's knowledge.
- FR-01-4 The student can edit or delete the profile at any time.

### FR-02 Scholarship Discovery
- FR-02-1 The system maintains a database of scholarships with fields: name, provider, URL, deadline, amount, eligibility criteria (GPA, degree, nationality, field, language, income), and description.
- FR-02-2 The AI agent matches the student profile against scholarship eligibility criteria and returns a ranked list of matching scholarships.
- FR-02-3 For each match, the agent provides a plain-language eligibility explanation.
- FR-02-4 The student can filter and sort the scholarship list.

### FR-03 Scholarship Selection
- FR-03-1 The student can select a scholarship from the matched list to proceed.
- FR-03-2 The system displays the scholarship details and the eligibility explanation before the agent opens the portal.

### FR-04 Portal Exploration and Workflow Learning
- FR-04-1 The agent opens the scholarship portal URL in a webcmd browser session.
- FR-04-2 If no workflow has been learned for this portal, the agent uses live browser exploration to discover the application workflow: navigation paths, form fields, required documents, and submission controls.
- FR-04-3 The discovered workflow is stored as a structured `WorkflowMemory` record in the database, keyed by portal domain and scholarship ID.
- FR-04-4 If a stored workflow exists, the agent uses it as a starting hint but always verifies against the live page before acting.

### FR-05 Application Filling
- FR-05-1 Using the student profile and uploaded documents, the agent maps profile fields to portal form fields.
- FR-05-2 The agent fills the form in the live browser session using only data provided by the student; no information is fabricated.
- FR-05-3 After filling, the agent captures a snapshot of the filled form and returns it for student review.
- FR-05-4 The student can edit any field value before proceeding.

### FR-06 Application Validation
- FR-06-1 The agent checks that all required fields are filled, file attachments are accepted, and the form passes client-side validation.
- FR-06-2 The agent reports any validation errors and waits for the student to resolve them.

### FR-07 Submission Approval Gate
- FR-07-1 **The agent MUST stop before final submission.** Submitting the application without explicit student approval is prohibited.
- FR-07-2 The system presents the student with a final review screen that shows all filled fields, attached documents, and a summary of what will be submitted.
- FR-07-3 The student must click an explicit "Approve and Submit" button to proceed. Any other action cancels submission.
- FR-07-4 Once the student approves, the agent completes the submission action in the browser.
- FR-07-5 The agent captures evidence of successful submission (confirmation page text, screenshot) and stores it.

### FR-08 Recovery from Workflow Failures
- FR-08-1 If a stored workflow step fails (element not found, unexpected page state, navigation error), the agent detects the failure.
- FR-08-2 The agent switches to live exploration mode to rediscover the failed step.
- FR-08-3 After successful recovery, the updated workflow is saved, replacing the failed steps.
- FR-08-4 Recovery events are logged with before/after workflow diffs.
- FR-08-5 If recovery is not possible, the agent stops, reports the failure, and returns actionable context to the student.

### FR-09 Structured Results and Logs
- FR-09-1 Every agent run produces a structured execution log: step name, status, timestamp, browser snapshot URL (if any), and error details.
- FR-09-2 The frontend displays the execution log as a real-time activity feed.
- FR-09-3 Logs are persisted in the database and accessible after the session ends.

---

## Non-Functional Requirements

### NFR-01 Security and Privacy
- NFR-01-1 No CAPTCHA bypassing, OTP interception, or circumvention of any website security mechanism.
- NFR-01-2 No credentials (username/password for portals) are stored or transmitted; if a portal requires sign-in, the agent pauses and lets the student authenticate directly.
- NFR-01-3 All student PII remains in local SQLite; no profile data is sent to external services other than the configured LLM provider (for matching and field mapping only, with minimal data).
- NFR-01-4 Documents are stored locally; the agent references them by path and uploads them through the live browser session.

### NFR-02 LLM Provider Abstraction
- NFR-02-1 The LLM provider (OpenAI, Anthropic, Gemini, or any OpenAI-compatible endpoint) is configured through environment variables: `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`.
- NFR-02-2 All AI calls go through a single provider abstraction layer; no provider SDK is imported outside that layer.

### NFR-03 Webcmd Abstraction
- NFR-03-1 All webcmd CLI interactions are wrapped in a `BrowserService` adapter; the agent logic never calls webcmd directly.
- NFR-03-2 The adapter can be swapped for a different browser backend without changing the agent.

### NFR-04 Reliability
- NFR-04-1 Workflow memory failures must not crash the agent; live exploration is the fallback.
- NFR-04-2 Every browser action must be followed by a verification step (snapshot, URL check, or field extraction) before the next action.

### NFR-05 Transparency
- NFR-05-1 The student can see every action the agent takes in near-real time through the activity feed.
- NFR-05-2 The agent never makes irreversible actions (submit, pay, delete) without explicit approval.

---

## Out of Scope for MVP

- Multi-user / multi-tenant support.
- Payment processing or fee waivers.
- Email notifications.
- Scheduled or background re-checking of deadlines.
- Admin dashboard.
- OAuth or portal account creation.
