# Social Support – LLM Backend & Streamlit Frontend

This repo delivers the **LLM-only** portion of a Social Support prototype:

* **Backend (FastAPI)** with:

  * JWT auth (signup/login)
  * Applicants CRUD (minimal: create/list/get)
  * Agentic workflow (LangGraph-style Planner → ReAct → Critic) running on **Ollama** models
  * Eligibility & Enablement records **cached in Postgres**
  * **Chat over enablement records** (RAG-lite using stored outputs)
  * **ML provider recommendations** (scikit-learn pipeline; falls back to rules if model not present)

* **Frontend (Streamlit)**:

  * Login page
  * Main page with **three buttons**

    1. **User Data (Applicant Data)**
    2. **Eligibility & Enablement Records**
    3. **Chat with Enablement Records**

---

## Repo Layout (reference)

```
app/
  core/
    config.py
    security.py
  db.py
  schemas/
    user.py
    common.py
    applicant.py
    decision.py
    chat.py
  services/
    user_service.py
    applicant_service.py
    decision_service.py
    workflow_service.py     # agentic flow + ML recos integration
    chat_service.py
  routers/
    auth.py
    applicants.py
    workflow.py
    chat.py
    deps.py
  main.py
ml/
  __init__.py
  components.py             # SkillsJoiner (or FunctionTransformer alternative)
  train_provider_reco.py    # train & save scikit-learn model
  smoke_test.py             # optional: quick sanity test
streamlit_app.py            # Streamlit UI
requirements.txt
docker-compose.yml          # assumed to exist (backend, streamlit, postgres, optional ollama)
.env.example
```

> If your tree differs, adjust paths below accordingly.

---

## Prerequisites

* **Python 3.10+**
* **Ollama** installed and model pulled (e.g., `gemma3`, `llama3`, or `qwen2.5`):

  ```bash
  ollama pull gemma3
  ```
* **PostgreSQL** (if running locally without Compose)
* **Docker & Docker Compose** (for containerized run)

---

## Environment Variables

Create an `.env` (copy from `.env.example` if present):

```env
# Auth
SECRET_KEY=replace-with-strong-secret

# DB
DB_NAME=postgres
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=postgres           # when using docker compose; use localhost if running locally
DB_PORT=5432

# LLM (Ollama)
OLLAMA_HOST=http://ollama:11434    # docker compose service name; use http://127.0.0.1:11434 locally
OLLAMA_MODEL=gemma3
OPENAI_API_KEY=ollama               # any non-empty string for OpenAI-compatible clients

# Optional: Langfuse (observability)
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=
```

> If running **outside** Docker, set `DB_HOST=localhost` and `OLLAMA_HOST=http://127.0.0.1:11434`.

---

## Database Schema (one-time)

Run these SQL statements **once** (they’re what the backend expects):

```sql
CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS applicants (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  emirates_id TEXT NOT NULL,
  age INT NOT NULL,
  family_size INT NOT NULL,
  job_role TEXT NOT NULL,
  skills TEXT[] NOT NULL,
  monthly_income_aed NUMERIC NOT NULL,
  liabilities_aed NUMERIC NOT NULL DEFAULT 0,
  assets_aed NUMERIC NOT NULL DEFAULT 0,
  employment_history_months INT NOT NULL DEFAULT 0,
  region TEXT NOT NULL DEFAULT 'UAE',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS decisions (
  applicant_id INT PRIMARY KEY REFERENCES applicants(id) ON DELETE CASCADE,
  decision TEXT NOT NULL,
  score NUMERIC,
  issues JSONB NOT NULL DEFAULT '[]',
  recommendations JSONB NOT NULL DEFAULT '[]',
  rationale TEXT NOT NULL DEFAULT '',
  raw_answer TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

If you’re using Docker Compose with a Postgres service and an `initdb` folder, you can place this SQL into a file like `docker/postgres/init/001_schema.sql` to auto-init.

---

## Train the ML Model (Provider Recommendations)

We use a scikit-learn **multi-label** pipeline trained on a synthetic dataset. The model is optional; if missing, the backend falls back to rules.

### 1) Install local deps (for training)

```bash
pip install -r requirements.txt
```

### 2) Ensure Python can import `ml.components`

Make sure the directory structure includes `ml/__init__.py`. Then **run from the repo root**:

**Option A – run as a module (recommended)**

```bash
python -m ml.train_provider_reco --model_dir app/models
```

**Option B – set PYTHONPATH (ad-hoc)**

```bash
# macOS/Linux
PYTHONPATH=. python ml/train_provider_reco.py --model_dir app/models

# Windows PowerShell
$env:PYTHONPATH="."
python ml\train_provider_reco.py --model_dir app/models
```

This will generate:

* `app/models/provider_reco.joblib`
* `app/models/provider_reco_labels.joblib`

### 3) (Optional) Smoke test

```bash
python ml/smoke_test.py
```

If you moved custom transformers into `ml/components.py` and trained via module mode, the pickle should resolve without errors.

> **Common error**: `ModuleNotFoundError: No module named 'ml'`
> Fix by running `python -m ml.train_provider_reco ...` from repo root or setting `PYTHONPATH=.`.

---

## Run Locally (without Docker)

Backend:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
export API_BASE_URL="http://localhost:8000"   # PowerShell: $env:API_BASE_URL="http://localhost:8000"
streamlit run streamlit_app.py
```

Ollama (if not already running):

```bash
ollama serve
```

---

## Docker Compose (Backend + Frontend + Postgres + Ollama)

> The commands below assume your `docker-compose.yml` defines at least:
>
> * `backend` (FastAPI)
> * `frontend` (Streamlit)
> * `postgres`
> * `ollama` (optional if you run Ollama on host; then set `OLLAMA_HOST` appropriately)

### 1) Build (no cache)

```bash
docker compose build --no-cache
```

### 2) Up (detached)

```bash
docker compose up -d
```

### 3) Verify services

* Backend: [http://localhost:8000/docs](http://localhost:8000/docs)
* Frontend: [http://localhost:8501/](http://localhost:8501/) (or the port you mapped)
* Postgres: on the compose network as `postgres:5432`
* Ollama: on the compose network as `ollama:11434`

> **Note**: The backend must be able to see the **trained model files** at runtime:
>
> * Either build them **into** the image during `docker build` (COPY `app/models/...`)
> * Or **mount** a volume mapping `app/models` from host → container.

Example volume mapping in `docker-compose.yml` for backend:

```yaml
services:
  backend:
    volumes:
      - ./app/models:/app/app/models
```

If you prefer to train **inside** the backend image, add a Docker build step that runs:

```dockerfile
RUN python -m ml.train_provider_reco --model_dir app/models
```

---

## Frontend Navigation (Streamlit)

1. **Login**

   * Use your username/password (signup available on the same page).
   * JWT token is stored in `st.session_state`.

2. **Main Menu** (three big buttons):

   * **🧑‍💼 User Data (Applicant Data)**

     * Create an applicant (form).
     * View existing applicants (list, select to preview).
     * Selected applicant ID persists across pages.
   * **✅ Eligibility & Enablement Records**

     * Select an applicant.
     * **Compute** (if missing) will run the agentic workflow (Planner → ReAct → Critic) and **cache** the result in DB.
     * **Force Recompute** will re-run and overwrite.
     * Displays: decision, score, issues, recommendations, rationale, and raw JSON.
   * **💬 Chat with Enablement Records**

     * Select an applicant.
     * If records exist, a **chat** interface appears.
     * The assistant answers **grounded on the stored record** (lightweight RAG), not the open web.
     * History is kept per-applicant in `st.session_state`.

---

## Backend API (for reference)

All protected routes use `Authorization: Bearer <token>`.

* **Auth**

  * `POST /auth/signup` → `{message}`
  * `POST /auth/login` → `{token}`

* **Applicants**

  * `POST /applicants` → applicant object
  * `GET /applicants` → `{ applicants: [...] }`
  * `GET /applicants/{id}` → applicant object

* **Workflow (Eligibility & Enablement)**

  * `POST /workflow/run`
    Payload: `{ "applicant_id": int, "force_recompute": bool, "system_ctx": {...} }`
    Returns: cached record (computed if needed)
  * `GET /workflow/records/{applicant_id}` → cached record

* **Chat**

  * `POST /chat/enablement`
    Payload: `{ "applicant_id": int, "history": [{"role","content"}...], "question": str }`
    Returns: `{ "answer": str }`

---

## Troubleshooting

* **Model load error (SkillsJoiner not found)**
  Ensure `ml/components.py` defines `SkillsJoiner` (or use the `FunctionTransformer` version) and you trained with:

  ```bash
  python -m ml.train_provider_reco --model_dir app/models
  ```

  so the pickle references a stable import path (`ml.components.SkillsJoiner`).

* **`ModuleNotFoundError: No module named 'ml'`**
  Run from repo root with module mode:

  ```bash
  python -m ml.train_provider_reco --model_dir app/models
  ```

  or set `PYTHONPATH=.`.

* **Backend can’t find models in Docker**
  Ensure `app/models` exists **in the container** (copy at build time or mount as a volume).
  Verify `PROVIDER_MODEL` loads by checking backend logs on startup.

* **Ollama connection errors**

  * If running in Docker, set `OLLAMA_HOST=http://ollama:11434` and ensure `ollama` service is up.
  * If running locally, set `OLLAMA_HOST=http://127.0.0.1:11434` and `ollama serve` is running.

* **No records when chatting**
  Compute the record first on the **Eligibility & Enablement** page.

---

## One-shot Quick Start (Docker)

```bash
# 0) (Optional) Train model on host so it’s available to the backend:
python -m ml.train_provider_reco --model_dir app/models

# 1) Build fresh images
docker compose build --no-cache

# 2) Start everything
docker compose up -d

# 3) Open:
#    Backend:   http://localhost:8000/docs
#    Frontend:  http://localhost:8501/
```

If you want me to include a **ready-to-use `docker-compose.yml`** (with volumes and init SQL) or add **Alembic migrations**, say the word and I’ll drop that in next.
