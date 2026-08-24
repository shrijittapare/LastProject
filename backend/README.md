# Cheque Fraud Detection Backend

FastAPI backend for cheque fraud detection system with PaddleOCR and MySQL.

## Setup

1. Create virtual environment:
```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure MySQL database:
- Create database: `cheque_fraud_db`
- Update `.env` file with your MySQL credentials

4. Initialize database:
```bash
python init_db.py
```

5. Run the server:
```bash
python -m app.main
```

The API will be available at `http://localhost:5000`

## API Endpoints

- `POST /api/cheques/upload` - Upload cheque image
- `GET /api/cheques` - List all cheques
- `GET /api/cheques/{id}` - Get cheque details with analysis
- `POST /api/cheques/{id}/analyze` - Trigger OCR and fraud analysis
- `GET /api/audit-logs` - Get audit logs
- `GET /api/audit-logs/recent` - Get recent audit logs
