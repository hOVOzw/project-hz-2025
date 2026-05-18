import logging
import time

import requests
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.app import create_app
from app.core.config import settings

logger = logging.getLogger("backend-ai")

WARMUP_MODELS = [
    settings.embedding_model,
    settings.qa_model,
]


def _warmup_one_ollama_model(model: str):
    start = time.time()
    # Try generate endpoint first (for chat models)
    try:
        resp = requests.post(
            f"{settings.ollama_base_url}/api/generate",
            json={"model": model, "prompt": "hi", "stream": False, "options": {"num_predict": 1}},
            timeout=300,
        )
        if resp.status_code < 400:
            logger.info("warmup %s ok via generate (%.1fs)", model, time.time() - start)
            return
    except Exception:
        pass

    # Fall back to embed endpoint (for embedding/reranker models)
    try:
        resp = requests.post(
            f"{settings.ollama_base_url}/api/embed",
            json={"model": model, "input": ["warmup"]},
            timeout=300,
        )
        elapsed = time.time() - start
        if resp.status_code < 400:
            logger.info("warmup %s ok via embed (%.1fs)", model, elapsed)
        else:
            logger.warning("warmup %s returned %s (%.1fs)", model, resp.status_code, elapsed)
    except Exception as exc:
        logger.warning("warmup %s failed: %s (%.1fs)", model, exc, time.time() - start)


def _warmup_ollama_models():
    for model in WARMUP_MODELS:
        if not model:
            continue
        _warmup_one_ollama_model(model)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("pre-warming ollama models: %s", WARMUP_MODELS)
    _warmup_ollama_models()
    logger.info("pre-warm complete")
    yield


app = create_app()
app.router.lifespan_context = lifespan
