# Paperflow PDF Toolkit

A responsive React + Vite frontend with a Python FastAPI PDF-processing API.

## Features
- Merge PDFs in selected order
- Split into page-range PDFs (ZIP)
- Extract or delete pages
- Reorder and rotate pages
- Resize pages to A4, A3, Letter or custom dimensions
- Compress PDFs (raster-based; selectable text is not retained)
- Export PDF pages to PNG/JPEG (ZIP)
- Convert images to PDF

## Run locally
### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. API docs: http://localhost:8000/docs.

Page numbers are 1-based. Files are processed in memory. Configure upload limits and CORS before production; add authentication, rate limiting, malware scanning and HTTPS.
