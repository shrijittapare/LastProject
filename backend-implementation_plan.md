# Implementation Plan - Advanced AI/ML Cheque Fraud Detection & Desktop Hardening

Enhance the Cheque Fraud Detection System with production-grade AI/ML forensics, real signature verification, NLP words-to-figures cross-validation, MICR CTS-2010 parsing, perceptual hashing duplicate detection, backend singleton performance, async processing, database schema modernization, and Electron scanner & offline-first integration.

---

## User Review Required

> [!IMPORTANT]
> The database schema will be updated with new fields (MICR code, cheque number, perceptual hashes, amount in words, forensic scores, and a new `specimen_signatures` table). SQLite fallback is included so the application runs seamlessly out-of-the-box even without a live MySQL instance.

> [!NOTE]
> All ML services (PaddleOCR, Signature Verifier, Forensics Engine) will be initialized once at startup using a Singleton / FastAPI lifespan pattern to eliminate repeated model loading latency.

---

## Proposed Changes

```mermaid
flowchart TD
    subgraph Frontend_Electron ["Desktop & Electron Layer"]
        SCN["Scanner Bridge / Simulation"]
        OFF["Offline Cache & Sync Engine"]
        SEC["Hardened Preload IPC"]
    end

    subgraph Backend_Core ["FastAPI Backend & Architecture"]
        LIFE["Lifespan / Model Singletons"]
        ASYNC["Async Background Processing"]
        STOR["Storage Abstraction (POSIX Paths)"]
        DB["Modernized DB Schema + SQLite Fallback"]
    end

    subgraph ML_Forensics ["AI/ML & Forensics Pipeline"]
        SIG["Signature Verification (Siamese & Feature Embeddings)"]
        NLP["Amount Words vs Figures NLP Matcher"]
        MICR["MICR E-13B / CTS-2010 Parser"]
        HASH["Perceptual Hash Duplicate Detector"]
        FOR["Image Forensics (ELA & Ink Variance)"]
    end

    Frontend_Electron --> Backend_Core
    Backend_Core --> ML_Forensics
```

---

### Phase 1: AI, Machine Learning & Forensics Engine

#### [NEW] [amount_validator.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/amount_validator.py)
- Implement Western ("Twenty Five Thousand") and Indian numbering ("Three Lakh Fifty Thousand", "Crore") natural language parser.
- Extract courtesy amount (numbers) and legal amount (words) and convert words to numerical value.
- Compute discrepancy ratio and fraud severity penalty for mismatches.

#### [NEW] [signature_service.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/signature_service.py)
- Isolate signature region-of-interest (ROI) using adaptive contour and quadrant segmentation.
- Extract multi-scale feature descriptors: Structural Similarity (SSIM), ORB keypoint matching, Hu moments, and normalized contour density.
- Compute visual cosine similarity against reference specimen signatures stored for the account.
- Return similarity score (0.0 to 1.0), verdict (`match`, `suspicious`, `mismatch`), and confidence metrics.

#### [NEW] [micr_service.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/micr_service.py)
- Crop bottom 15-20% MICR band of the cheque.
- Parse E-13B / CTS-2010 format: Cheque Number (6 digits), MICR Code (9 digits: City/Bank/Branch), Account Number, Transaction Code.
- Perform checksum and validity checks on MICR codes.

#### [NEW] [forensics_service.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/forensics_service.py)
- **Error Level Analysis (ELA)**: Detect digitally spliced, modified, or pasted amounts/payees.
- **Copy-Move & Inpainting Heuristics**: Detect cloned background patterns, whiteout, or eraser artifacts.
- **Ink & Stroke Consistency Analysis**: Detect multiple ink colors or handwriting pen inconsistencies in payee/amount fields.
- **Perceptual Hashing**: Generate `pHash`, `dHash`, and `aHash` to detect duplicate cheques across re-scans, scaling, or cropping.
- **Adaptive Image Preprocessing**: Deskewing (Hough transform), shadow removal, and CLAHE contrast enhancement.

#### [MODIFY] [ocr_service.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/ocr_service.py)
- Integrate adaptive preprocessing (deskewing, contrast enhancement).
- Improve structured field extraction with fallback and bounding box coordinates.

#### [MODIFY] [fraud_service.py](file:///f:/Projects/cheque-fraud-detection/backend/app/services/fraud_service.py)
- Orchestrate all forensic sub-engines (Keywords, Amount NLP, MICR validation, ELA, Ink analysis, Duplicate Hash, Signature verification).
- Generate unified fraud risk score (0-100), risk level, decision, and detailed suspicious regions list with coordinates.

---

### Phase 2: Backend Architecture & Performance (2.1, 2.2, 2.3)

#### [NEW] [storage.py](file:///f:/Projects/cheque-fraud-detection/backend/app/utils/storage.py)
- Abstract `StorageService` interface with `LocalStorageService`.
- Ensure POSIX-standard path normalization (preventing Windows backslash corruption).
- Add MIME validation and file size verification.

#### [MODIFY] [models/cheque.py](file:///f:/Projects/cheque-fraud-detection/backend/app/models/cheque.py) & [schemas.py](file:///f:/Projects/cheque-fraud-detection/backend/app/models/schemas.py)
- Add fields for `cheque_number`, `micr_code`, `account_number`, `amount_figures`, `amount_words`, `perceptual_hash`, `signature_similarity`, `forensic_details`.
- Add `SpecimenSignature` model for storing reference signatures.
- Update Pydantic schemas.

#### [MODIFY] [database.py](file:///f:/Projects/cheque-fraud-detection/backend/app/models/database.py)
- Add resilient fallback to SQLite when MySQL connection is unavailable.

#### [MODIFY] [main.py](file:///f:/Projects/cheque-fraud-detection/backend/app/main.py)
- Implement `@asynccontextmanager` lifespan to load OCR, Forensics, and Signature engines once at startup.

#### [MODIFY] [api/cheques.py](file:///f:/Projects/cheque-fraud-detection/backend/app/api/cheques.py)
- Add async background task execution for `/api/cheques/{id}/analyze`.
- Add duplicate check endpoint `/api/cheques/check-duplicate`.
- Add specimen signature management endpoints (`POST /api/cheques/specimens`, `GET /api/cheques/specimens/{account_number}`).

---

### Phase 3: Desktop & Hardware Integration (All in 4)

#### [MODIFY] [electron/main.js](file:///f:/Projects/cheque-fraud-detection/electron/main.js)
- Implement `scan-cheque` IPC handler supporting scanner configuration (DPI, color mode, auto-crop) and test scan simulation.
- Implement offline cache handlers (`cache-cheque-offline`, `get-offline-queue`, `sync-offline-queue`) with local file persistence.
- Sanitize file paths and secure IPC channels.

#### [MODIFY] [electron/preload.js](file:///f:/Projects/cheque-fraud-detection/electron/preload.js)
- Expose typed, secure desktop APIs: `scanCheque()`, `cacheCheque()`, `getOfflineQueue()`, `syncOfflineQueue()`.

---

## Verification Plan

### Automated Tests
1. **Amount NLP & Word Validator Test**:
   - Verify conversion of numbers like *"Two Lakh Fifty Thousand"*, *"Ten Thousand Five Hundred Only"*, *"One Million Two Hundred Thousand"*.
   - Verify discrepancy detection when word amount and numerical amount differ.
2. **MICR Parser Test**:
   - Verify extraction of 6-digit cheque number, 9-digit MICR code, account number, and transaction code.
3. **Forensics & Perceptual Hashing Test**:
   - Verify `pHash`/`dHash` computation and duplicate detection on identical and slightly modified images.
   - Verify ELA (Error Level Analysis) and Ink consistency scores.
4. **Signature Verification Test**:
   - Verify similarity scoring between matching signatures vs non-matching signatures.
5. **Backend Startup & Async API Test**:
   - Verify lifespan singleton initialization.
   - Test async analysis background task execution and status tracking.

### Manual Verification
- Upload test cheque image, trigger async analysis, and verify comprehensive fraud breakdown (Amount NLP, MICR, Forensics, Duplicate check, and Signature score).
- Verify Electron IPC scanner bridge and offline queue functionality.
