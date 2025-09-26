from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, applicants, workflow, chat
from app.routers import ingest, documents  # <— NEW

app = FastAPI(title="Social Support – LLM Backend", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(applicants.router)
app.include_router(workflow.router)
app.include_router(chat.router)
app.include_router(ingest.router)
app.include_router(documents.router)  # NEW

@app.get("/", tags=["health"])
def health():
    return {"status": "ok"}
