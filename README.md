Here’s an updated **README** that includes the new **document ingestion (OCR/PDF extraction + LLM mapping)**, **applicant editing**, and **documents API**. It also updates the Streamlit UI description to reflect the new tabs under Applicant Data.

---

# Social Support – LLM Backend & Streamlit Frontend

This repo delivers the **LLM-only** portion of a Social Support prototype:

* **Backend (FastAPI)** with:

  * JWT auth (signup/login)
  * Applicants CRUD (create/list/get/**patch**)
  * **Document ingestion**: PDF/Image upload → **pdfplumber** (digital PDFs) or **OCR** (scanned PDFs/images via Tesseract) → **LLM mapping** to Applicant fields
  * Agentic workflow (Planner → ReAct → Critic) on **Ollama** models
  * Eligibility & Enablement records **cached in Postgres**
  * **Chat over enablement records** (RAG-lite using stored outputs)
  * **Documents API** to list/read/download uploaded docs

* **Frontend (Streamlit)**:

  * Login page
  * Main page with three buttons

    1. **User Data (Applicant Data)** — now includes **Manual Entry**, **Edit Existing**, **Upload Document**, and **View Documents**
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
    workflow_service.py
    chat_service.py
    document_service.py          # OCR/pdfplumber + LLM field-mapping
    document_store_service.py    # writes/links uploaded docs in DB
    document_query_service.py    # list/read docs from DB
  routers/
    auth.py
    applicants.py
    workflow.py
    chat.py
    ingest.py                    # /ingest/upload (PDF/Image → extract + map)
    documents.py                 # /documents (list/read/download)
    deps.py
  main.py
streamlit_app.py
requirements.txt
docker-compose.yml
.env.example
```

> If your tree differs, adjust paths accordingly.

---

## Prerequisites

* **Python 3.10+**
* **Ollama** installed and model pulled (e.g., `gemma3`, `llama3`, `qwen2.5`):

  ```bash
  ollama pull gemma3
  ```
* **PostgreSQL**
* **Docker & Docker Compose** (optional)
* **Langfuse** (optional observability)
* **System dependencies for document ingestion**:

  * **Tesseract OCR**

    * Ubuntu: `sudo apt-get install tesseract-ocr`
    * macOS: `brew install tesseract`
    * Windows: install Tesseract and add its path to `TESSERACT_CMD`
  * **Poppler** (for pdf2image)

    * Ubuntu: `sudo apt-get install poppler-utils`
    * macOS: `brew install poppler`
    * Windows: install Poppler and add to PATH

---

## Environment Variables

Create `.env` (copy from `.env.example`):

```env
# Auth
SECRET_KEY=replace-with-strong-secret

# DB (use these if running with docker-compose; otherwise set to localhost)
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=postgres
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# LLM (Ollama)
OLLAMA_HOST=http://host.docker.internal:11434
OLLAMA_MODEL=gemma3
OPENAI_API_KEY=ollama      # any non-empty string for OpenAI-compatible client

# Langfuse (optional)
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=http://host.docker.internal:3000

# File uploads
UPLOAD_DIR=./uploads       # directory where uploaded files are saved (created if missing)

# (Windows) optional for Tesseract
# TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

---

## Install & Run

```bash
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Ollama (if not already running):

```bash
ollama serve
```

---

## Database Schema (one-time)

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

ALTER TABLE applicants
  ADD COLUMN IF NOT EXISTS extra_data JSONB NOT NULL DEFAULT '{}'::jsonb;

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

CREATE TABLE IF NOT EXISTS applicant_documents (
  id SERIAL PRIMARY KEY,
  applicant_id INT NULL REFERENCES applicants(id) ON DELETE SET NULL,
  filename TEXT NOT NULL,
  content_type TEXT NOT NULL,
  stored_path TEXT NOT NULL,
  ocr_used BOOLEAN NOT NULL DEFAULT FALSE,
  text_chars INT NOT NULL DEFAULT 0,
  extracted_text TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## Backend API

All protected routes use `Authorization: Bearer <token>`.

### Auth

* `POST /auth/signup` → `{message}`
* `POST /auth/login` → `{token}`

### Applicants

* `POST /applicants` → applicant object
* `GET /applicants` → `{ applicants: [...] }`
* `GET /applicants/{id}` → applicant object
* `PATCH /applicants/{id}` → partial update (supports merging or replacing `extra_data`)

**Notes on PATCH:**

```json
{
  "name": "New Name",
  "skills": ["HVAC","Excel"],
  "extra_data": {"passport_no":"P123"},
  "extra_strategy": "merge"   // or "replace"
}
```

### Document Ingestion (PDF/Image → extract + map)

* `POST /ingest/upload`

  * Query params:

    * `save` (bool): if `true`, create a **new** applicant from mapped fields
    * `applicant_id` (int, optional): if provided, link doc and **PATCH** that applicant using mapped fields (merging `extra_data`)
  * Body: `multipart/form-data` with `file`
  * Returns:

    ```json
    {
      "document_id": 1,
      "stored_path": ".../uploads/file.pdf",
      "ocr_used": true,
      "text_char_count": 1234,
      "extracted_fields": { ... Applicant schema + extra_data ... },
      "updated_applicant_id": 5,     // if applicant_id provided
      "created_applicant_id": 7      // if save=true and created
    }
    ```

**Extraction flow**:

* Digital PDFs → **pdfplumber**
* Scanned PDFs/Images → **pdf2image** + **pytesseract**
* Raw text → **LLM mapping** (Ollama /v1) → Applicant fields (`name`, `emirates_id`, `age`, `family_size`, `job_role`, `skills`, `monthly_income_aed`, `liabilities_aed`, `assets_aed`, `employment_history_months`, `region`, `extra_data`)

### Documents API

* `GET /documents?applicant_id={id}` → `{ documents: [...] }`
* `GET /documents/{doc_id}` → document metadata + `extracted_text`
* `GET /documents/{doc_id}/download` → file download (path-safe under `UPLOAD_DIR`)

### Workflow (Eligibility & Enablement)

* `POST /workflow/run`

  * Payload: `{ "applicant_id": int, "force_recompute": bool, "system_ctx": {...} }`
  * Computes (if needed) and caches a record in `decisions`, then returns it
* `GET /workflow/records/{applicant_id}` → cached record

### Chat (RAG-lite over stored records)

* `POST /chat/enablement`

  * Payload: `{ "applicant_id": int, "history": [{"role","content"}...], "question": str }`
  * Returns grounded answer `{ "answer": "..." }`

---

## Frontend (Streamlit)

```bash
export API_BASE_URL="http://localhost:8000"     # Windows PowerShell: $env:API_BASE_URL="http://localhost:8000"
pip install streamlit requests
streamlit run streamlit_app.py
```

### Pages

1. **Login**

   * Signup/login; JWT stored in `st.session_state`.

2. **Main Menu**

   * Three buttons linking to the feature pages.

3. **User Data (Applicant Data)** — **four tabs**

   * **✍️ Manual Entry:** create a new applicant
   * **🛠️ Edit Existing:** select an applicant; partial update (incl. `extra_data` merge/replace)
   * **📄 Upload Document:** upload PDF/Image → extract + map → review editable fields → choose:

     * **Create new** from extracted/edited fields, or
     * **Update existing** applicant (PATCH) using extracted/edited fields
   * **🗂️ View Documents:** list applicant’s uploaded documents; view metadata/extracted text; download original file

4. **Eligibility & Enablement Records**

   * Select applicant → **Compute (if missing)** or **Force Recompute**; shows decision, score, issues, recommendations, rationale, raw JSON.

5. **Chat with Enablement Records**

   * Chat grounded strictly in the stored record; per-applicant chat history.

---

## Troubleshooting

* **Duplicate Streamlit widget IDs:** provide unique `key=` for each `selectbox` instance in different tabs/pages.
* **OCR issues:** ensure Tesseract is installed and (on Windows) `TESSERACT_CMD` is set.
* **PDF image conversion errors:** ensure Poppler is installed and in PATH.
* **Ollama connection errors:** `OLLAMA_HOST` must point to a reachable Ollama server; run `ollama serve`.
* **No records when chatting:** compute the enablement record first in the Records page.
* **Uploads not found on download:** verify `UPLOAD_DIR` exists in both API process and file system; check path safety checks in `/documents/{id}/download`.

---

## Notes

* The LLM mapping step is kept compact (truncates very long texts) and expects an **OpenAI-compatible** endpoint at `OLLAMA_HOST/v1`.
* `extra_data` allows you to ingest additional fields from documents without remodeling your DB frequently.
* The `/ingest/upload` endpoint supports **three** flows in one place:

  1. Just extract & map (no DB changes other than storing the doc row),
  2. Create new applicant (`save=true`),
  3. Update an existing applicant (`applicant_id=...`), merging `extra_data`.

If you want role-based access control, audit trails (who edited what/when), pagination on documents, or bulk ingestion, I can add those next.
