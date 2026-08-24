# Cheque Fraud Detection System

A comprehensive cheque fraud detection system with React/Electron desktop application, FastAPI backend, and MySQL database.

## Architecture

- **Scanner Unit**: Edge device for image capture and preprocessing
- **Desktop Processing Unit**: ML pipeline with OCR, signature verification, and fraud scoring
- **Shared Database**: MySQL for fraud logs and audit trails
- **Dashboard**: React/Electron desktop application for auditors and managers

## Project Structure

```
cheque-fraud-detection/
├── backend/          # FastAPI backend with PaddleOCR
├── frontend/         # React dashboard UI
├── electron/         # Electron desktop wrapper
└── README.md
```

## Prerequisites

- Python 3.8+
- Node.js 16+
- MySQL 8.0+
- Windows OS (for Electron desktop app)

## Setup Instructions

### 1. Database Setup

Create MySQL database:
```sql
CREATE DATABASE cheque_fraud_db;
```

Update `backend/.env` with your MySQL credentials:
```
DATABASE_URL=mysql+pymysql://your_username:your_password@localhost:3306/cheque_fraud_db
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate
python init_db.py
python -m app.main
```

The backend will run on `http://localhost:5000`

### 3. Frontend Setup (Web)

```bash
cd frontend
npm install
npm run dev
```

The web app will be available at `http://localhost:5173`

### 4. Electron Desktop App Setup

```bash
cd electron
npm install
```

For development:
```bash
# Start React dev server in one terminal
cd ../frontend
npm run dev

# Start Electron in another terminal
cd ../electron
npm start
```

For production build:
```bash
cd ../frontend
npm run build

cd ../electron
npm run build
```

The Windows installer will be in `electron/dist`

## Features

### Backend (FastAPI)
- REST API endpoints for cheque upload and analysis
- PaddleOCR integration for text extraction
- Rule-based fraud detection with suspicious region identification
- MySQL database for persistent storage
- Audit logging for compliance

### Frontend (React)
- Drag-and-drop cheque image upload
- Real-time OCR results display
- Fraud risk scoring with visual indicators
- Suspicious region highlighting on cheque images
- Audit log viewer
- Responsive design with Tailwind CSS

### Electron (Desktop)
- Native file dialog for local file selection
- File system access for reading local images
- Desktop notifications for fraud alerts
- Standalone Windows executable
- Offline capability (with local backend)

## API Endpoints

- `POST /api/cheques/upload` - Upload cheque image
- `GET /api/cheques` - List all cheques
- `GET /api/cheques/{id}` - Get details with analysis
- `POST /api/cheques/{id}/analyze` - Trigger fraud analysis
- `GET /api/audit-logs` - Get audit logs
- `GET /api/audit-logs/recent` - Get recent logs

## Technology Stack

- **Backend**: FastAPI, SQLAlchemy, PyMySQL, PaddleOCR, OpenCV
- **Frontend**: React, Vite, Tailwind CSS, Axios, Lucide Icons
- **Desktop**: Electron, Electron Builder
- **Database**: MySQL 8.0+

## Usage

1. Launch the backend server
2. Start the frontend (web or Electron)
3. Upload a cheque image
4. Click "Analyze Cheque" to run OCR and fraud detection
5. View results including:
   - Extracted text with confidence scores
   - Fraud risk score (0-100)
   - Risk level (low/medium/high)
   - Decision (approve/reject/flag)
   - Suspicious regions highlighted
6. Check audit logs for system activity

## Future Enhancements

- Siamese CNN for signature verification
- Grad-CAM/LIME for explainable AI
- Multi-document support
- Blockchain logging for immutable audit trails
- Real-time scanner integration
- Advanced ML models for fraud detection
- PDF report generation
- Multi-user authentication

## License

MIT
