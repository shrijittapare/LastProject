# ChequeShield — Full Project Analysis

> **Project Name:** ChequeShield (CTS-2010 AI Forensic Verification & Clearing System)  
> **Type:** AI/ML-powered Bank Cheque Fraud Detection Desktop Application  
> **Stack:** Python FastAPI + React (Vite) + Electron  

---

## 1. High-Level Architecture

```mermaid
graph TD
    A["Electron Desktop App (main.js)"] -->|loads| B["React Frontend (Vite/React 18)"]
    B -->|HTTP REST via Axios| C["FastAPI Backend (port 5000)"]
    C --> D["OCR Service (PaddleOCR)"]
    C --> E["Fraud Service (Multi-Modal)"]
    C --> F["Signature Service (6-Metric)"]
    C --> G["Forensics Service (ELA/pHash)"]
    C --> H["MICR Service (CTS-2010)"]
    C --> I["Amount Validator (NLP)"]
    C --> J["Template Anchor Service"]
    C --> K["SQLite / MySQL DB"]
```

The system is a **three-tier architecture**:

| Tier | Technology | Role |
|---|---|---|
| Desktop Shell | Electron | Native file I/O, scanner bridge, offline queue |
| Frontend | React 18 + Vite + TailwindCSS | UI, visualization, audit review |
| Backend | FastAPI (Python) + SQLAlchemy | REST API, ML pipeline, DB access |

---

## 2. Backend — Deep Dive

### 2.1 Entry Point & Startup ([`main.py`](file:///f:/Project/LastProject/backend/app/main.py))

- Uses **FastAPI lifespan** context manager for ordered startup/shutdown.
- On startup:
  1. `StorageService.ensure_directories()` — creates upload directories.
  2. `Base.metadata.create_all()` + `migrate_database()` — schema creation + auto-migration.
  3. Pre-warms **OCR** and **Fraud** service singletons (loads PaddleOCR models into memory).
- CORS is fully open (`*`) — intended for local bank teller deployments.
- Mounts `/uploads` as a static file server for serving cheque images.
- Runs on **port 5000**.

---

### 2.2 Database Layer ([`models/`](file:///f:/Project/LastProject/backend/app/models/))

**Engine:** SQLAlchemy with MySQL primary, automatic SQLite fallback.

```python
# database.py — Resilient connection
try:
    engine = create_engine(MYSQL_URL, pool_pre_ping=True)
except:
    engine = create_engine("sqlite:///./cheque_fraud_db.sqlite3")
```

**Tables (6 models):**

| Model | Table | Purpose |
|---|---|---|
| `Cheque` | `cheques` | Core cheque record with extracted metadata |
| `OCRResult` | `ocr_results` | Raw OCR text + bounding boxes + fields JSON |
| `FraudAnalysis` | `fraud_analysis` | Fraud score, risk level, decision, ELA score |
| `SpecimenSignature` | `specimen_signatures` | Reference signatures per account |
| `AuditLog` | `audit_logs` | Immutable action trail |
| `Customer` | `customers` | Account holder + chequebook issuance status |

**Key design:** The `Cheque` model denormalizes key fields (`cheque_number`, `account_number`, `payee`, `amount_figures`, etc.) directly onto the row for fast dashboard queries without joins.

---

### 2.3 API Routes

#### Cheques Router ([`api/cheques.py`](file:///f:/Project/LastProject/backend/app/api/cheques.py))

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/cheques/upload` | Upload image, compute pHash, auto-trigger analysis pipeline |
| `GET` | `/api/cheques/` | List all cheques (filterable by status) |
| `GET` | `/api/cheques/stats` | Dashboard KPIs, risk breakdown, daily volume |
| `GET` | `/api/cheques/{id}` | Full detail: cheque + OCR + fraud analysis |
| `POST` | `/api/cheques/{id}/analyze` | Re-run analysis (sync or async via `BackgroundTasks`) |
| `POST` | `/api/cheques/{id}/extract-fields` | Debug-only OCR extraction without fraud score |
| `POST` | `/api/cheques/extract-direct` | Stateless upload-and-extract (no DB write) |
| `POST` | `/api/cheques/specimens` | Upload reference specimen signature |
| `GET` | `/api/cheques/specimens/{acct}` | Get specimens for an account |
| `POST` | `/api/cheques/{id}/review-decision` | Manual auditor override + field corrections |

#### Customers Router ([`api/customers.py`](file:///f:/Project/LastProject/backend/app/api/customers.py))

Full CRUD for customer management:  
- `GET /api/customers` — search by name or account number  
- `POST /api/customers` — create with optional signature upload  
- `PUT /api/customers/{id}` — update name, chequebook status, signature  
- `DELETE /api/customers/{id}` — remove customer and specimen record  
- Creating/updating a customer **auto-syncs** the `SpecimenSignature` table, so the fraud pipeline immediately has an up-to-date reference.

#### Audit Router ([`api/audit.py`](file:///f:/Project/LastProject/backend/app/api/audit.py))

- `GET /api/audit-logs` — paginated full log  
- `GET /api/audit-logs/recent?hours=N` — recent N hours window

---

### 2.4 The Analysis Pipeline ([`run_analysis_pipeline`](file:///f:/Project/LastProject/backend/app/api/cheques.py#L35-L178))

This is the **core pipeline function** executed synchronously or as a background task:

```
Step 1: OCR  →  Step 2: Customer/Specimen Lookup  →  Step 3: Existing Hash Query
     →  Step 4: Fraud Analysis  →  Step 5: Chequebook Check  →  Step 6: DB Write
```

1. **Status → `processing`**, commit.
2. Run `OCRService.process_cheque()` → extract all text, bounding boxes, structured fields.
3. Fetch customer record by extracted `account_number`; resolve reference signature path (customer table first, specimen table as fallback).
4. Gather all existing `perceptual_hash` values for duplicate detection.
5. Run `FraudService.analyze_fraud()` with OCR result, image path, reference signature, existing hashes.
6. **Business rule override:** If `customer.chequebook_issued == False`, force score ≥ 85, risk = `high`, decision = `reject`.
7. Write `OCRResult` and `FraudAnalysis` rows; update denormalized `Cheque` metadata; status → `completed`.
8. Write audit log entry.
9. On any exception: rollback, set status → `failed`, write failure audit log.

---

## 3. ML/AI Services — Deep Dive

### 3.1 OCR Service ([`ocr_service.py`](file:///f:/Project/LastProject/backend/app/services/ocr_service.py) — 1,176 lines)

**Technology:** PaddleOCR 2.7 (CPU mode, English model) with PPStructure for layout.  
**Pattern:** Thread-safe **Singleton** (prevents loading 2GB model multiple times).

**Processing pipeline:**
1. **Preprocessing:** Deskew (detect skew angle via Hough lines) → CLAHE/shadow removal → color-preserving enhancement.
2. **Pass 1 — Full image OCR:** Extract all text blocks with bounding boxes → identify bank name, IFSC, MICR, initial field estimation.
3. **Template Identification:** Call `TemplateAnchorService` with bank name / IFSC prefix / MICR bank code → get bank-specific ROI crop coordinates.
4. **Pass 2 — Targeted Zone OCR:** Crop each field zone (date, payee, amount words, amount figures, account number, MICR band) → run specialized preprocessing for each field type (handwritten, printed, MICR) → re-OCR each zone independently for higher accuracy.
5. **Regex Ensemble:** `RegexEnsembleService` applies multi-pattern regex matching to extract structured values from raw zone text.
6. **MICR Extraction:** `MICRService` parses the bottom band for `⑆` CTS-2010 delimiters, extracts cheque number, sort code, account number, transaction code.
7. **Amount Parsing:** `AmountValidator` fuzzy-parses words-to-number conversion (Indian lakh/crore + international million/billion) + OCR typo correction.
8. **Per-field confidence scoring:** Each extracted field gets a 0–1 confidence score based on regex match quality and OCR raw confidence.

**Supports 30+ Indian banks** in the `INDIAN_BANKS` list for bank header identification.

---

### 3.2 Fraud Detection Service ([`fraud_service.py`](file:///f:/Project/LastProject/backend/app/services/fraud_service.py) — 320 lines)

**6 independent fraud scoring modules** combined into a single `fraud_score` (0–100):

| # | Module | Score Contribution | Technology |
|---|---|---|---|
| 1 | **Duplicate Cheque Detection** | +50 if exact duplicate | pHash (DCT) + dHash + Hamming distance ≤ 4 |
| 2 | **Amount Words vs Figures** | +15–40 depending on severity | NLP parsing + fuzzy matching |
| 3 | **MICR / CTS-2010 Validation** | +15 if invalid | Regex pattern + checksum + city/bank code lookup |
| 4 | **Digital Forensics (ELA)** | +20–40 based on tampering % | Error Level Analysis (PIL re-save diff) |
| 5 | **Signature Verification** | +15–35 based on similarity | 6-metric engine + optional Siamese CNN |
| 6 | **Keyword & Field Integrity** | +5 per flag | Regex for "void", "specimen", "sample", missing required fields |

**Decision thresholds:**
- Score ≥ 70 → `reject` + risk `high`
- Score 40–69 → `flag` + risk `medium`  
- Score < 40 → `approve` + risk `low`

---

### 3.3 Forensics Service ([`forensics_service.py`](file:///f:/Project/LastProject/backend/app/services/forensics_service.py) — 323 lines)

| Method | Purpose |
|---|---|
| `compute_phash()` | DCT-based perceptual hash (64-bit hex) for duplicate detection |
| `compute_dhash()` | Difference hash tracking horizontal intensity gradients |
| `hamming_distance()` | Bit-level comparison of two hash strings |
| `perform_error_level_analysis()` | Re-save at JPEG quality 90, compute pixel difference → tampering score 0–100 |
| `detect_erasure_whitening()` | Detect white-out/inpainting patches in suspicious regions |
| `detect_ink_discrepancy()` | Multi-pen/overwriting detection via color clustering |
| `deskew_image()` | Compute skew angle via `minAreaRect` on binary edges; rotate to correct |
| `enhance_for_ocr()` | Shadow removal + CLAHE adaptive histogram equalization |

---

### 3.4 Signature Service ([`signature_service.py`](file:///f:/Project/LastProject/backend/app/services/signature_service.py) — 572 lines)

**6 complementary metrics** with weighted fusion:

| Metric | Weight | Description |
|---|---|---|
| SSIM | 15% | Structural Similarity Index on aligned crops |
| ORB Keypoints | 15% | Hamming BFMatcher keypoint correspondence ratio |
| Hu Moments | 10% | Shape moment correlation (rotation-invariant) |
| HOG + Cosine | 25% | Histogram of Oriented Gradients stroke direction |
| Skeleton Topology | 20% | Branch/endpoint count via skeletonization |
| Stroke Width Variance | 15% | Pen pressure / ink width consistency |

**Additional features:**
- Bank-template-aware **Signature ROI extraction** (uses normalized coordinates from `bank_templates.json`).
- **Horizontal guideline suppression** — removes printed "sign here" lines before comparison.
- Tight **ink bounding-box auto-crop** to normalize signature size/position.
- Outputs Base64-encoded crops + **colorized difference heatmap** for the frontend visualization.
- **Optional Siamese CNN** (Phase 3): `SiameseService` loads ONNX model from `models/signet.onnx` if present; falls back to a deterministic multi-scale filter-bank CNN backbone.

---

### 3.5 MICR Service ([`micr_service.py`](file:///f:/Project/LastProject/backend/app/services/micr_service.py) — 299 lines)

- Parses Indian CTS-2010 MICR band (bottom ~22% of cheque image).
- Extracts: **cheque number** (6 digits), **MICR code** (9 digits = city + bank + branch), **account number**, **transaction code**.
- Validates city code (27 major cities), bank code (20 major banks), transaction type (10 CTS types).
- Crops the MICR band with 3 different slice strategies for robustness.

---

### 3.6 Amount Validator ([`amount_validator.py`](file:///f:/Project/LastProject/backend/app/services/amount_validator.py) — 357 lines)

- Converts legal amount words to numbers (Indian: lakh, crore; International: million, billion).
- Handles fuzzy OCR typos via `difflib.SequenceMatcher` (e.g., "thousend" → "thousand").
- Handles concatenated words, paise decimals ("Five Hundred and Fifty Paise").
- Cross-validates legal amount words vs. courtesy figures with configurable tolerance (2%).
- Returns `fraud_penalty` (0, 15, 30, or 40 points) depending on match result.

---

### 3.7 Template Anchor Service ([`template_anchor_service.py`](file:///f:/Project/LastProject/backend/app/services/template_anchor_service.py) — 210 lines)

- Loads [`bank_templates.json`](file:///f:/Project/LastProject/backend/app/services/bank_templates.json) (normalized ROI coordinates for each bank).
- Identifies bank template from: bank name string → IFSC prefix → MICR bank code (priority order).
- Returns zone coordinates for: `bank_header`, `date`, `payee`, `amount_words`, `amount_figures`, `account_number`, `signature`, `micr`.
- **Banks supported:** SBI, Axis Bank, Citibank, IOB, Union Bank, HDFC, ICICI + generic `_fallback`.
- Falls back to `_fallback` generic template if bank is unidentified.

---

## 4. Frontend — Deep Dive

### 4.1 Tech Stack

| Package | Version | Role |
|---|---|---|
| React | 18.2 | UI framework |
| Vite | 5.0 | Dev server + bundler |
| TailwindCSS | 3.3 | Utility CSS |
| Axios | 1.6 | HTTP client |
| lucide-react | 0.294 | Icon library |

### 4.2 Application Structure ([`App.jsx`](file:///f:/Project/LastProject/frontend/src/App.jsx))

Single-page app with **5 tabs** managed via `useState('dashboard')`:

| Tab | Component | Description |
|---|---|---|
| `dashboard` | `Dashboard` | KPI cards, risk breakdown, recent alerts, daily chart |
| `upload` | `ChequeUploader` | Drag-and-drop + file picker, Electron native dialog |
| `view` | `ChequeViewer` | Full forensic inspector (main component) |
| `customers` | `CustomerManagement` | CRUD for bank customers + signature management |
| `audit` | `AuditLogViewer` | Chronological audit trail |

**Global state:**
- `cheques[]` — queue of all cheques shown in sidebar
- `selectedCheque` / `chequeDetails` — currently inspected cheque data
- `dashboardStats` — KPI aggregates from `/api/cheques/stats`
- `auditLogs` — all audit records

**Important guard:** When switching cheques, `setChequeDetails(null)` is called immediately to prevent stale OCR overlays/fraud scores from a previous cheque "bleeding" into the next one's view.

---

### 4.3 ChequeViewer ([`ChequeViewer.jsx`](file:///f:/Project/LastProject/frontend/src/components/ChequeViewer.jsx) — 1,106 lines)

The most complex component. Displays:

1. **Cheque image** with **interactive zone overlays** (toggle on/off via eye icon):
   - Overlays drawn using bank-color-coded rectangles matching `bank_templates.json` zones.
   - Hovering a field highlights both the zone and the extracted value.
   - Template key and bank label shown (e.g., "State Bank of India" in brand blue).

2. **OCR Extracted Fields panel:** payee, date, amounts, account number, MICR code, bank name, IFSC.

3. **Fraud Analysis Score card:**
   - Large numeric score with color coding (green/amber/red).
   - Risk level badge + decision badge (APPROVE / FLAG / REJECT).
   - `ELA Score` and `Signature Similarity %` sub-metrics.

4. **Suspicious Regions list:** Sorted by severity; each flag shows type, description, severity badge.

5. **Signature Comparison panel:** Shows Base64-encoded reference crop, cheque signature crop, and difference heatmap side-by-side.

6. **MICR Data panel:** Parsed cheque number, MICR code, city, bank, branch, transaction type.

7. **Auditor Review Form:** Select decision (approve/flag/reject), enter reason, optionally correct extracted field values, submit via `POST /api/cheques/{id}/review-decision`.

**Strict ID guard:** `ocrResult.cheque_id === cheque.id` check prevents any cross-contamination between cheques.

---

### 4.4 Dashboard ([`Dashboard.jsx`](file:///f:/Project/LastProject/frontend/src/components/Dashboard.jsx) — 323 lines)

- **4 KPI cards:** Total Cheques, Processed %, Total Amount, Flagged Amount.
- **Risk distribution bar:** Percentage breakdown of low/medium/high.
- **Decision distribution:** Approve / Flag / Reject counts with progress bars.
- **Recent alerts table:** Top 5 highest-scoring fraud detections (clickable → opens in inspector).
- **Daily volume chart:** Last 7 days bar chart (pure CSS/div-based rendering).
- Animated loading skeleton while stats are fetching.

---

### 4.5 Customer Management ([`CustomerManagement.jsx`](file:///f:/Project/LastProject/frontend/src/components/CustomerManagement.jsx) — 23,826 bytes)

- Search by name or account number.
- Create customer with name, account number, chequebook issued toggle, signature image upload.
- Edit existing customer details inline.
- Delete with confirmation.
- Shows signature preview if specimen is on file.
- Syncs with `SpecimenSignature` table via the backend on every create/update.

---

### 4.6 API Service ([`services/api.js`](file:///f:/Project/LastProject/frontend/src/services/api.js))

Three exported API objects:
- `chequeAPI` — upload, list, details, analyze, stats, review decision
- `auditAPI` — full log, recent log
- `customerAPI` — full CRUD

Base URL: `http://localhost:5000` (hardcoded for local deployment).

---

## 5. Electron Shell ([`electron/main.js`](file:///f:/Project/LastProject/electron/main.js))

The Electron layer wraps the React app as a desktop application.

**IPC Handlers exposed to renderer via `contextBridge`:**

| IPC Channel | Purpose |
|---|---|
| `select-file` | Native OS file picker dialog (cheque images only) |
| `read-file` | Read local file → Base64 + MIME type (with path validation) |
| `save-file` | Save dialog for PDF/JSON report export |
| `scan-cheque` | Hardware scanner bridge (TWAIN, 300 DPI) — currently a stub/simulator |
| `cache-cheque-offline` | Add cheque to offline JSON queue (app data dir) |
| `get-offline-queue` | Retrieve pending offline queue |
| `sync-offline-queue` | Push queued items to backend when online |
| `show-notification` | Native desktop push notification |

**Window config:** 1440×920, min 1024×700, context isolation ON, node integration OFF (security-hardened).

**Dev mode:** Loads from `http://localhost:5173` (Vite dev server); production loads from `../frontend/dist/index.html`.

---

## 6. Data Flow — End-to-End

```
[User drops cheque image]
        ↓
ChequeUploader → POST /api/cheques/upload
        ↓
StorageService saves file to uploads/
pHash computed immediately
Cheque row created (status=pending)
        ↓
auto_analyze=True → run_analysis_pipeline() called synchronously
        ↓
  ┌─ OCRService.process_cheque()
  │   ├── deskew + enhance
  │   ├── Pass 1: full image PaddleOCR
  │   ├── Template identification (SBI / Axis / HDFC / etc.)
  │   ├── Pass 2: per-zone targeted OCR
  │   ├── MICR band parsing
  │   ├── Amount NLP parsing
  │   └── Confidence scoring per field
  │
  ├─ Customer lookup → resolve reference signature path
  ├─ Existing hashes query for duplicate detection
  │
  └─ FraudService.analyze_fraud()
      ├── pHash duplicate check
      ├── Amount words vs figures validation
      ├── MICR CTS-2010 validation
      ├── ELA + erasure + ink forensics
      ├── 6-metric signature comparison
      └── Keyword / field integrity rules
        ↓
Status → completed
OCRResult row + FraudAnalysis row written
Cheque metadata denormalized
Audit log written
        ↓
Frontend polls getChequeDetails()
ChequeViewer renders overlays + scores + heatmap
Auditor submits manual override if needed
```

---

## 7. Key Implementation Patterns

| Pattern | Where Used | Rationale |
|---|---|---|
| **Singleton + Lock** | `OCRService` | PaddleOCR model is ~2GB; must not be loaded twice |
| **Resilient DB fallback** | `database.py` | MySQL primary, SQLite fallback for offline use |
| **Schema denormalization** | `Cheque` model | Store key fields directly for fast dashboard queries |
| **Strict ID guard** | `ChequeViewer` | Prevent forensic overlay "bleed" between cheques |
| **Template-anchored dual-pass OCR** | `OCRService` | Bank-specific ROI zones dramatically improve accuracy |
| **Weighted multi-metric fusion** | `SignatureService` | No single metric is reliable alone |
| **Business rule override** | Pipeline step 5 | Chequebook not issued → force high risk regardless of ML score |
| **Offline queue** | Electron | Teller can scan cheques even without backend connectivity |
| **Auto-sync SpecimenSignature** | Customers API | Ensures fraud pipeline always has the latest reference signature |

---

## 8. What's Working vs. What's Stubbed

### ✅ Fully Implemented
- PaddleOCR dual-pass extraction with bank templates
- All 6 fraud scoring modules
- 6-metric signature comparison engine
- ELA digital forensics
- pHash/dHash duplicate detection
- MICR CTS-2010 parsing with city/bank validation
- Amount words NLP parser (Indian + International)
- Full CRUD for cheques, customers, specimens, audit logs
- Dashboard KPIs and daily volume stats
- Manual auditor review with field corrections
- Electron IPC: file picker, read file, notifications, offline queue

### ⚠️ Partially / Stub Implemented
- **Siamese CNN** (`siamese_service.py`): Architecture is complete, falls back to filter-bank CNN because `signet.onnx` model file is not present — no trained weights.
- **Hardware Scanner** (`scan-cheque` IPC): Returns a simulator response; actual TWAIN/scanner SDK integration is not connected.
- **Offline sync** (`sync-offline-queue`): Queue management is implemented; the HTTP POST to backend inside the sync loop is commented out with a `synced++` placeholder.
- **PPStructure layout analysis**: Imported with try/except fallback; may not be active depending on paddleocr version.

---

## 9. Configuration & Environment

| Config | Location | Default |
|---|---|---|
| Database URL | `backend/.env` → `DATABASE_URL` | `mysql://root:2005@localhost:3306/cheque_fraud_db` |
| SQLite fallback | auto | `./cheque_fraud_db.sqlite3` |
| Backend port | `main.py` | `5000` |
| Frontend dev port | Vite default | `5173` |
| Upload directory | `StorageService` | `./uploads/` |
| Specimen signatures | `StorageService` | `./uploads/specimens/` |
| Customer signatures | `customers.py` | `./uploads/signatures/` |

---

## 10. Dependencies Summary

**Backend (Python):**
```
fastapi 0.104  uvicorn  sqlalchemy 2.0  pymysql  
paddleocr 2.7  paddlepaddle 2.6  opencv-python ≤4.6  
pillow  pydantic 2.5  python-dotenv  scikit-image  scipy
```

**Frontend (Node):**
```
react 18  react-dom  axios  lucide-react  
vite 5  tailwindcss 3  autoprefixer  postcss
```

**Electron:**
```
electron (desktop shell, version in electron/package.json)
```
