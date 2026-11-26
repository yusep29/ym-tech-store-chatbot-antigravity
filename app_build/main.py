"""FastAPI application entrypoint for the Online Store Support Chatbot."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.kb_engine import KnowledgeBaseEngine
from app.models import (
    ChatRequest,
    ChatResponse,
    FAQ,
    FAQCreate,
    FAQUpdate,
    HealthResponse,
    KnowledgeBaseData,
    Product,
    ProductCreate,
    ProductUpdate,
)
from app.session_manager import SessionManager
from app.store import KnowledgeBaseStore


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "knowledge_base.json"
STATIC_DIR = BASE_DIR / "static"


def create_app(kb_path: Path = DATA_PATH) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    session_manager = SessionManager()
    kb_store = KnowledgeBaseStore(kb_path)
    kb_engine = KnowledgeBaseEngine(kb_store.get_all(), session_manager)
    kb_store.set_on_change(kb_engine.rebuild_index)

    application = FastAPI(
        title="YM-Tech Store Support Chatbot API",
        description="Customer support chatbot grounded in a product & FAQ knowledge base.",
        version="1.0.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Expose dependencies on app.state for testing or extension
    application.state.kb_store = kb_store
    application.state.kb_engine = kb_engine
    application.state.session_manager = session_manager

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            raise HTTPException(status_code=404, detail="Frontend index.html not found.")
        return FileResponse(str(index_file))

    @application.get("/api/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        kb = kb_store.get_all()
        return HealthResponse(
            status="ok",
            store_name=kb.store_name,
            product_count=len(kb.products),
            faq_count=len(kb.faqs),
        )

    @application.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        return kb_engine.answer(session_id=request.session_id, message=request.message)

    @application.get("/api/kb", response_model=KnowledgeBaseData)
    def get_knowledge_base() -> KnowledgeBaseData:
        return kb_store.get_all()

    @application.post(
        "/api/kb/products",
        response_model=Product,
        status_code=status.HTTP_201_CREATED,
    )
    def create_product(payload: ProductCreate) -> Product:
        try:
            return kb_store.add_product(payload)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @application.put("/api/kb/products/{product_id}", response_model=Product)
    def update_product(product_id: str, payload: ProductUpdate) -> Product:
        updated = kb_store.update_product(product_id, payload)
        if updated is None:
            raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
        return updated

    @application.delete("/api/kb/products/{product_id}")
    def delete_product(product_id: str) -> Dict[str, str]:
        deleted = kb_store.delete_product(product_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
        return {"status": "deleted", "id": product_id}

    @application.post(
        "/api/kb/faqs",
        response_model=FAQ,
        status_code=status.HTTP_201_CREATED,
    )
    def create_faq(payload: FAQCreate) -> FAQ:
        try:
            return kb_store.add_faq(payload)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @application.put("/api/kb/faqs/{faq_id}", response_model=FAQ)
    def update_faq(faq_id: str, payload: FAQUpdate) -> FAQ:
        updated = kb_store.update_faq(faq_id, payload)
        if updated is None:
            raise HTTPException(status_code=404, detail="FAQ tidak ditemukan.")
        return updated

    @application.delete("/api/kb/faqs/{faq_id}")
    def delete_faq(faq_id: str) -> Dict[str, str]:
        deleted = kb_store.delete_faq(faq_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="FAQ tidak ditemukan.")
        return {"status": "deleted", "id": faq_id}

    return application


app = create_app()
