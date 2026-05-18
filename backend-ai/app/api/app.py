from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.qa import router as qa_router
from app.api.routes.ingest import router as ingest_router
from app.api.routes.graph import router as graph_router
from app.api.routes.chat import router as chat_router
from app.api.routes.index import router as index_router


def create_app() -> FastAPI:
    app = FastAPI(title="AI Travel Backend (FastAPI)", version="0.1.0")

    @app.get("/")
    def root():
        return {"status": "ok", "service": "backend-ai", "health": "/ai/health"}

    app.include_router(health_router, prefix="/ai")
    app.include_router(qa_router, prefix="/ai")
    app.include_router(chat_router, prefix="/ai")
    app.include_router(ingest_router, prefix="/ai")
    app.include_router(graph_router, prefix="/ai")
    app.include_router(index_router, prefix="/ai")
    return app
