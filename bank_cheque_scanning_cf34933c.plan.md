---
name: Bank Cheque Scanning
overview: Build a full-stack India CTS-compliant cheque deposit system with React Native mobile capture, React web ops dashboard, and Python (FastAPI) backend — covering scan, OCR/MICR extraction, validation, approval workflow, and ledger posting.
todos:
  - id: setup-monorepo
    content: Create cheque-scan monorepo with backend (FastAPI), web (React), mobile (Expo), Docker Compose
    status: in_progress
  - id: auth-rbac
    content: Implement JWT auth, roles (customer/teller/approver/admin), and account linkage
    status: pending
  - id: deposit-upload-api
    content: Build deposit CRUD, presigned image upload, and submit-to-queue flow
    status: pending
  - id: mobile-capture
    content: React Native dual-sided capture with quality hints and deposit status screens
    status: pending
  - id: ocr-pipeline
    content: "Async OCR worker: OpenCV preprocess, MICR parse, field extraction, confidence scoring"
    status: pending
  - id: validation-engine
    content: "India-specific rules: MICR master, amount words/figures, date, duplicate detection"
    status: pending
  - id: web-dashboard
    content: Review queue, field correction UI, approval/reject with audit trail
    status: pending
  - id: ledger-adapter
    content: Ledger port interface + mock double-entry posting on approval
    status: pending
  - id: hardening
    content: Security, observability, integration tests, and labeled cheque test dataset
    status: pending
isProject: false
---

# Bank Cheque Scanning — Development Plan

## Goals

Deliver an MVP that supports the full deposit lifecycle for **India (CTS)** cheques:

```mermaid
flowchart LR
  scan[MobileScan] --> upload[UploadImages]
  upload --> ocr[OCR_MICR_Extract]
  ocr --> validate[AutoValidate]
  validate -->|pass| approve[ApproverReview]
  validate -->|fail_or_low_confidence| review[ManualReview_Web]
  review --> approve
  approve --> ledger[PostToLedger]
  ledger --> notify[NotifyCustomer]
```

**Users and roles**

| Role | Platform | Primary actions |
|------|----------|-----------------|
| Customer | Mobile | Scan front/back, submit deposit, track status |
| Teller / Ops | Web | Review low-confidence extractions, correct fields |
| Approver | Web | Approve/reject deposits, override with audit reason |
| Admin | Web | Manage limits, users, bank/MICR master data |

---

## Recommended Architecture

```mermaid
flowchart TB
  subgraph clients [Clients]
    mobile[ReactNative_Mobile]
    web[React_WebDashboard]
  end

  subgraph api [Python Backend]
    gateway[FastAPI_API]
    workflow[DepositWorkflowService]
    validation[ValidationEngine]
    auth[Auth_RBAC]
  end

  subgraph processing [Processing]
    queue[Redis_JobQueue]
    ocr[OCR_MICR_Pipeline]
  end

  subgraph data [Data]
    pg[(PostgreSQL)]
    storage[(ObjectStorage_S3_or_MinIO)]
  end

  mobile --> gateway
  web --> gateway
  gateway --> auth
  gateway --> workflow
  workflow --> queue
  queue --> ocr
  ocr --> validation
  workflow --> pg
  gateway --> storage
  validation --> pg
```

**Stack (per your choices)**

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy, Alembic, Celery (or RQ) + Redis
- **Web:** React 18 + Vite, TypeScript, TanStack Query, shadcn/ui
- **Mobile:** React Native (Expo recommended for faster camera MVP), TypeScript
- **OCR/CV:** OpenCV + Tesseract (MICR/font tuning) initially; optional upgrade path to PaddleOCR or a dedicated MICR model
- **DB:** PostgreSQL
- **Storage:** MinIO locally, S3-compatible in production
- **Auth:** JWT + refresh tokens; role-based access control (RBAC)

---

## Project Structure

Create a monorepo at `~/Projects/cheque-scan/` (or similar):

```
cheque-scan/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # deposits, cheques, auth, admin
│   │   ├── models/            # User, Cheque, Deposit, AuditLog
│   │   ├── services/          # workflow, validation, ledger
│   │   ├── workers/           # async OCR jobs
│   │   └── ocr/               # preprocess, micr, field extractors
│   ├── alembic/
│   └── tests/
├── web/
│   └── src/
│       ├── pages/             # queue, deposit detail, admin
│       └── components/
├── mobile/
│   └── src/
│       ├── screens/           # scan, preview, deposit status
│       └── camera/            # edge detect, quality checks
├── shared/
│   └── types/                 # shared TS types (optional codegen from OpenAPI)
├── docker-compose.yml         # postgres, redis, minio, api, worker
└── docs/
    ├── cts-image-spec.md
    └── field-validation-rules.md
```

---

## India CTS — MVP Requirements to Encode

These drive validation rules and image-quality gates:

1. **Dual-sided capture** — front and back images per cheque
2. **Image quality** — minimum ~200 DPI equivalent, no heavy blur/glare, full cheque in frame; reject early on mobile when possible
3. **MICR line** — parse 6-digit cheque number, 9-digit MICR code, transaction code; validate MICR against a bank/branch master table
4. **Field extraction** — date, payee, amount in figures, amount in words (Indian numbering), optional signature presence flag
5. **Cross-field checks** — figures vs words amount match; date not stale/post-dated beyond policy; duplicate cheque detection (same MICR + cheque number + amount)
6. **IFSC / account linkage** — customer account must belong to authenticated user; credit target account validated server-side
7. **Audit trail** — immutable log of every state change, field correction, and approval action (regulatory expectation)

---

## Deposit Workflow (State Machine)

```mermaid
stateDiagram-v2
  [*] --> Draft: customer_starts
  Draft --> Submitted: upload_complete
  Submitted --> Processing: ocr_job_queued
  Processing --> PendingReview: low_confidence_or_validation_flag
  Processing --> PendingApproval: auto_validation_pass
  PendingReview --> PendingApproval: ops_corrects_fields
  PendingReview --> Rejected: ops_rejects
  PendingApproval --> Posted: approver_approves
  PendingApproval --> Rejected: approver_rejects
  Posted --> [*]
  Rejected --> [*]
```

Each transition stores: actor, timestamp, reason (required on reject/override), before/after field snapshots.

---

## Phase-by-Phase Implementation

### Phase 1 — Foundation (Week 1)

- Initialize monorepo, git, Docker Compose (Postgres, Redis, MinIO)
- Scaffold FastAPI with OpenAPI docs, health checks, structured logging
- Define core schema:
  - `users`, `accounts`, `deposits`, `cheque_images`, `extracted_fields`, `audit_logs`
  - `bank_master` / `micr_master` (seed with sample Indian bank MICR codes)
- Implement auth + RBAC middleware (customer, teller, approver, admin)
- Add presigned upload flow for front/back images

**Exit criteria:** Mobile/web can authenticate and upload two images tied to a deposit record.

### Phase 2 — Mobile Capture UX (Week 2)

- React Native camera screen with:
  - Document edge overlay and perspective guidance
  - Live quality hints (blur/glare/cropping — start with simple heuristics)
  - Front then back capture flow with retake
- Preview screen showing both sides before submit
- Deposit list + status timeline screen

**Exit criteria:** Customer can submit a deposit with acceptable images from a real device.

### Phase 3 — OCR / MICR Pipeline (Weeks 3–4)

Build as an async worker job triggered on `Submitted`:

1. **Preprocess** — grayscale, denoise, deskew, crop to cheque bounds (OpenCV)
2. **MICR extraction** — bottom-band crop; Tesseract with MICR/E-13B tuning or a dedicated MICR model; parse into structured fields
3. **Field OCR** — date, payee, amount figures/words using region-of-interest templates first (CTS cheques are relatively structured), then general OCR fallback
4. **Confidence scoring** — per-field 0–1 score; overall deposit confidence = weighted minimum

Store raw OCR output + normalized fields + confidence in `extracted_fields`.

**Exit criteria:** ≥80% accuracy on a curated test set of 50+ sample Indian cheques (you will need a labeled dataset — scan anonymized samples or use synthetic cheque generators for dev).

### Phase 4 — Validation Engine (Week 5)

Implement rule modules (pure Python, unit-tested):

- MICR exists in master data
- Cheque number format valid
- Amount figures/words match (Indian word parser for lakh/crore)
- Date policy (e.g., not >6 months old, post-date within N days)
- Duplicate cheque check
- Per-user daily amount/count limits
- Image metadata checks (dimensions, file size)

Output: `validation_result` with pass/fail flags and human-readable reasons routed to review queue.

**Exit criteria:** Deposits auto-route to `PendingApproval` or `PendingReview` deterministically.

### Phase 5 — Web Ops Dashboard (Week 6)

React pages:

- **Review queue** — filters by status, confidence, amount, date
- **Deposit detail** — side-by-side images + editable extracted fields + validation flags + audit history
- **Approval screen** — approve/reject with mandatory comment on reject
- **Admin** — user management, limits, MICR master CRUD

Use optimistic UI sparingly; always confirm destructive actions.

**Exit criteria:** Teller can correct fields and approver can post/reject end-to-end.

### Phase 6 — Ledger Integration (Week 7)

Start with a **ledger adapter interface** so real core-banking can be swapped in later:

```python
class LedgerPort(Protocol):
    async def post_deposit(self, deposit: Deposit) -> LedgerEntry: ...
    async def reverse_deposit(self, deposit_id: str, reason: str) -> None: ...
```

MVP implementation: internal `ledger_entries` table simulating double-entry (credit customer account, debit clearing suspense). Include idempotency keys to prevent duplicate posts.

**Exit criteria:** Approved deposit creates a ledger entry; customer sees `Posted` with reference number.

### Phase 7 — Hardening (Week 8)

- Encryption at rest for images (storage-side) and TLS in transit
- PII minimization in logs; no cheque images in application logs
- Rate limiting on upload and auth endpoints
- Background retry + dead-letter queue for failed OCR jobs
- Integration tests for full workflow; load test upload path
- Basic observability: request IDs, worker metrics, failed OCR alerts

---

## Key API Endpoints (MVP)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/auth/login` | Issue tokens |
| POST | `/deposits` | Create draft deposit |
| POST | `/deposits/{id}/images` | Upload front/back |
| POST | `/deposits/{id}/submit` | Queue OCR |
| GET | `/deposits` | List (scoped by role) |
| GET | `/deposits/{id}` | Detail + OCR + validation |
| PATCH | `/deposits/{id}/fields` | Ops correction |
| POST | `/deposits/{id}/approve` | Approver action |
| POST | `/deposits/{id}/reject` | Reject with reason |
| GET | `/admin/micr-master` | MICR reference data |

Generate TypeScript client from OpenAPI for web/mobile consistency.

---

## Data Model (Essential Tables)

- **users** — role, linked customer id
- **accounts** — account number, IFSC, user_id, status
- **deposits** — status, submitted_at, approved_at, amount, currency INR
- **cheque_images** — side (front/back), storage_key, quality_score
- **extracted_fields** — JSONB per field + confidence
- **validation_results** — rule_id, passed, message
- **audit_logs** — entity, action, actor, payload diff
- **ledger_entries** — deposit_id, entry_type, amount, reference, idempotency_key
- **micr_master** — micr_code, bank_name, branch, ifsc

---

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| MICR OCR accuracy on phone photos | Strict capture UX; bottom-band re-crop; collect training set early |
| Amount-in-words parsing (Indian formats) | Dedicated parser + fuzzy match tolerance; always flag mismatch for review |
| CTS compliance gaps | Document spec assumptions in `docs/cts-image-spec.md`; plan external audit before production |
| Scope creep on mobile camera | Ship heuristic quality checks first; defer ML-based quality model |
| Real core-banking integration unknown | Ledger adapter + mock implementation for MVP |

---

## What This MVP Deliberately Excludes (Post-MVP)

- NFCN / actual RBI CTS network integration
- Hardware scanner support (branch flatbed scanners)
- ML fraud models (signature verification, counterfeit detection)
- Multi-tenant bank SaaS billing
- Offline-first mobile sync

---

## Suggested First Sprint (Concrete Next Steps)

Once you approve this plan, implementation begins with:

1. Create `~/Projects/cheque-scan/` monorepo and call `move_agent_to_root`
2. Docker Compose: Postgres + Redis + MinIO + FastAPI skeleton
3. Auth + RBAC + deposit/image upload APIs
4. Expo mobile app: login + dual-sided capture + submit
5. Seed 10–20 sample MICR records and 5 test cheques for OCR iteration

This gives you a working vertical slice in ~1 week before investing heavily in OCR tuning.
