# InsightFlow AI — Multi-Agent Data Analyst & Hybrid RAG Platform

InsightFlow AI is a full-stack analytics SaaS platform uniting **multi-agent Groq LLM reasoning**, **Hybrid RAG (ChromaDB Semantic Vectors + BM25 + RRF)**, **automated Pandas/NumPy data cleaning**, **10-type interactive Plotly visualizations**, **Scikit-learn ML modeling & comparison**, and **automated ReportLab PDF / Excel reporting**.

---

## Key Features

- **Authentication & User Isolation**: Bcrypt password hashing, PyJWT Bearer authentication, token-version session revocation, Google OAuth 2.0, and strict per-user/per-project data isolation.
- **Workspaces & Projects**: Multi-workspace organization, project CRUD, recently accessed tracking, and isolated project hubs.
- **Dataset Management & Auto-Cleaning**: Upload CSV, XLSX, and XLS files; search/sort/paginate wide tables; inspect 9 categories of data quality issues; apply non-destructive cleaning pipelines that preserve original files.
- **Groq Multi-Agent AI Analyst**: Orchestrator coordinating `DataAnalysisAgent` (verified Pandas/NumPy tools), `RAGAgent`, `VisualizationAgent`, `ReportAgent`, and `ValidationLayer` with transparent execution traces.
- **Document Intelligence (Hybrid RAG)**: Upload PDFs (PyMuPDF), chunk with page metadata, index embeddings in ChromaDB, fuse semantic + BM25 keyword search with Reciprocal Rank Fusion (RRF), and ask grounded questions with page citations.
- **Interactive Visualization Studio**: 10 Plotly chart types (Bar, Line, Area, Pie, Donut, Scatter, Histogram, Box, Heatmap, Correlation Matrix), automatic recommendations, grouping, filtering, PNG download, and CSV export.
- **ML Predictions & Comparison**: Scikit-learn Classification (Logistic Regression, Decision Tree, Random Forest, SVM), Regression (Linear, Decision Tree, Random Forest), and K-Means Clustering with leakage-free pipelines and Plotly diagnostic charts.
- **Automated Report Generation**: Multi-page ReportLab PDF reports (cover page, tables, chart, page numbers), multi-sheet Excel (`.xlsx`), Markdown, HTML, and JSON exports.
- **Settings, Notifications, Chat History & Support**: Persistent AI/data preferences, dark/light themes, real-time notifications, searchable/renamable chat threads, and a searchable Help & Support center.

---

## Technology Stack

- **Frontend**: React 18, Vite, Tailwind CSS, React Router, Axios, Lucide Icons, Plotly.js
- **Backend**: FastAPI, SQLAlchemy ORM, SQLite, Pydantic Settings, ReportLab
- **AI & Hybrid RAG**: Groq API (`openai/gpt-oss-120b`), ChromaDB, `rank-bm25`, PyMuPDF
- **Data & ML**: Pandas, NumPy, OpenPyXL, xlrd, Scikit-learn, Plotly

---

## Local Installation & Setup

### 1. Environment Configuration
Copy `.env.example` to `.env` in the project root (or `backend/.env`) and fill in your secrets:
```bash
cp .env.example .env
```

Required keys:
- `JWT_SECRET_KEY`: Strong random secret (`python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `GROQ_API_KEY`: Your Groq API key for AI Analyst and Document RAG Q&A
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`: Optional for Google OAuth 2.0

### 2. Backend Setup
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## API Documentation

FastAPI provides interactive OpenAPI documentation automatically:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **Health Check**: `GET http://localhost:8000/health`

---

## Screenshots

> Add screenshots of the Analytics Command Center, Dataset Auto-Cleaning Comparison, Multi-Agent AI Analyst, Hybrid RAG Document Intelligence, Visualization Studio, and PDF Reports in `docs/screenshots/` after deployment.

---

## Production Deployment

### 1. GitHub Preparation
Ensure `.env`, `backend/.env`, `backend/insightflow.db`, `backend/storage/`, and `chroma_db/` are excluded (configured in `.gitignore`), then push:
```bash
git init
git add .
git commit -m "Initial commit: InsightFlow AI full-stack platform"
git branch -M main
git remote add origin https://github.com/<your-username>/insightflow-ai.git
git push -u origin main
```

### 2. Backend Deployment (Render + Persistent Disk)
A ready-to-use `render.yaml` Blueprint is included at the repository root:
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/health`
- **Persistent Disk**: Mounted at `/var/data` (10 GB) so SQLite (`sqlite:////var/data/insightflow.db`), uploaded files (`/var/data/storage`), and ChromaDB (`/var/data/chroma_db`) survive restarts and redeploys.
- **Required Render Env Vars**: `JWT_SECRET_KEY`, `GROQ_API_KEY`, `FRONTEND_URL`, `CORS_ORIGINS`, `BACKEND_URL` (and Google OAuth credentials if enabled).

### 3. Frontend Deployment (Vercel)
`frontend/vercel.json` is preconfigured with Vite build settings and SPA fallback rewrites:
- **Root Directory**: `frontend`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variable**: `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com`
