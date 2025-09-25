from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, agents, products, analyze

app = FastAPI(title="AI Service API", version="1.0.0")

# CORS (adjust origins as needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # prod: set specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(agents.router)
app.include_router(products.router)
app.include_router(analyze.router)

@app.get("/", tags=["health"])
def health():
    return {"status": "ok"}
