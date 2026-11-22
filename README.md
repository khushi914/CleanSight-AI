# CleanSight AI — Full-stack website starter

Frontend: React + Vite + TypeScript  
Backend: FastAPI + SQLite  
Features: image-based waste reports, optional GPS, report dashboard, severity baseline and AI integration endpoint.

## Run on Windows

Backend (PowerShell):
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API: http://127.0.0.1:8000/docs

Frontend (second terminal):
```powershell
cd frontend
npm install
npm run dev
```
Website: http://localhost:5173

## AI model status
The API includes an honest integration placeholder. It does not fabricate predictions. To enable real YOLOv8 + ResNet50 inference, provide trained weights, implement preprocessing and class mapping, then evaluate on a held-out test set. The research paper's reported metrics are not automatically results of this implementation.

Before public deployment, add authentication, role-based permissions, secure cloud image storage, PostgreSQL/PostGIS, upload scanning, rate limiting and HTTPS.
