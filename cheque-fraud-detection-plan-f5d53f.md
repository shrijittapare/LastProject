# Cheque Fraud Detection System - React/Electron Implementation Plan

This plan outlines the implementation of a React/Electron desktop application with FastAPI backend and MySQL database for core cheque fraud detection functionality including image upload, OCR processing with PaddleOCR, and fraud scoring.

## Project Structure
```
f:/Projects/cheque-fraud-detection/
├── backend/                    # FastAPI backend (localhost:5000)
│   ├── app/
│   │   ├── main.py           # FastAPI app entry point
│   │   ├── api/              # API endpoints
│   │   ├── models/           # Database models
│   │   ├── services/         # Business logic (OCR, ML)
│   │   └── utils/            # Helper functions
│   ├── requirements.txt
│   └── .env                  # Database config
├── frontend/                   # React dashboard
│   ├── src/
│   │   ├── components/       # UI components
│   │   ├── services/         # API calls
│   │   └── App.jsx
│   ├── package.json
│   └── tailwind.config.js
├── electron/                   # Electron wrapper
│   ├── main.js               # Electron main process
│   ├── preload.js            # IPC bridge
│   └── package.json
└── README.md
```

## Phase 1: Project Setup & Database
- Initialize project directories for backend, frontend, and electron
- Set up FastAPI project structure with virtual environment
- Configure MySQL database connection
- Create database schema:
  - `cheques` table (id, image_path, upload_date, status)
  - `ocr_results` table (id, cheque_id, extracted_text, confidence)
  - `fraud_analysis` table (id, cheque_id, fraud_score, suspicious_regions, decision)
  - `audit_logs` table (id, action, timestamp, user_id)

## Phase 2: FastAPI Backend Core
- Create FastAPI application with CORS enabled for localhost
- Implement REST API endpoints:
  - `POST /api/upload` - Upload cheque image, save to filesystem, create DB record
  - `POST /api/analyze/{cheque_id}` - Trigger OCR and fraud analysis
  - `GET /api/cheques` - List all cheques with status
  - `GET /api/cheques/{id}` - Get cheque details with OCR results and fraud score
  - `GET /api/audit-logs` - Retrieve audit trail
- Add file upload handling with validation (image formats, size limits)
- Implement error handling and logging

## Phase 3: PaddleOCR Integration
- Install PaddleOCR and dependencies
- Create OCR service module:
  - Load PaddleOCR model on startup
  - Implement text extraction from cheque images
  - Return structured data (text, bounding boxes, confidence scores)
- Add preprocessing pipeline (grayscale, noise removal, contrast enhancement)
- Integrate OCR results into database via ORM
- Create endpoint to test OCR with sample images

## Phase 4: Placeholder ML Models
- Create signature verification placeholder:
  - Mock function that returns similarity score (0-1)
  - Accept reference signature and current signature images
- Implement fraud scoring placeholder:
  - Rule-based scoring using OCR results
  - Check for common fraud indicators (altered amounts, mismatched dates)
  - Return overall fraud score (0-100) and risk level (low/medium/high)
- Define suspicious regions format (bounding boxes with fraud type)
- Add decision logic (approve/reject/flag for review)

## Phase 5: React Frontend
- Initialize React project with Vite
- Set up Tailwind CSS for styling
- Create core components:
  - `ChequeUploader` - Drag-and-drop image upload
  - `ChequeViewer` - Image display with suspicious region overlays
  - `FraudScoreCard` - Display fraud score and risk level
  - `OCRResultsPanel` - Show extracted text with confidence
  - `AuditLogViewer` - Table of audit events
- Implement API service layer for backend communication
- Add state management for cheque analysis workflow
- Create responsive layout with sidebar navigation

## Phase 6: Electron Integration
- Initialize Electron project
- Configure Electron main process:
  - Create browser window loading React app
  - Enable file system access via IPC
  - Set up local file dialog for cheque selection
- Implement preload script for secure IPC communication
- Add Electron APIs to React:
  - File picker for local cheque images
  - Local file reading for image preview
  - Desktop notifications for fraud alerts
- Configure build settings for Windows executable
- Set up auto-reload during development

## Phase 7: Integration & Testing
- Connect React frontend to FastAPI backend (localhost:5000)
- Test complete workflow:
  - Upload cheque via file dialog
  - Trigger OCR analysis
  - Display results with fraud score
  - Highlight suspicious regions on image
  - View audit logs
- Add sample cheque images for testing
- Implement error handling for network failures
- Add loading states and progress indicators
- Test Electron file system access on Windows

## Phase 8: Core Features Polish
- Enhance suspicious region highlighting with color-coded risk levels
- Add basic reporting (export fraud analysis to PDF)
- Implement filter/search for audit logs
- Add user authentication placeholder (login screen)
- Configure application settings (database connection, OCR model path)
- Add keyboard shortcuts for common actions

## Technology Stack
- **Backend**: FastAPI, SQLAlchemy, PyMySQL, PaddleOCR, OpenCV
- **Frontend**: React, Vite, Tailwind CSS, Axios
- **Desktop**: Electron, Electron Builder
- **Database**: MySQL 8.0+
- **File Storage**: Local filesystem with organized directory structure

## Success Criteria
- User can upload cheque images via Electron file dialog
- PaddleOCR extracts text with bounding boxes
- Fraud scoring returns risk level and suspicious regions
- Dashboard displays all analysis results clearly
- Audit logs track all system actions
- Application runs as standalone Windows desktop app
- All communication happens via localhost (no external dependencies)
