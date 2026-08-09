from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, documents, reports
from app.core.config import settings

app = FastAPI(
    title="Multi-Rate Pricing Calculator",
    description="Quotes/billing-style documents with per-line discounts and tax.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(reports.router)


@app.get("/health")
def health():
    return {"status": "ok"}
