from app.ingest.chunking import build_chunks
from app.ingest.document_parser import (
    extract_document_pages,
    supported_document_extensions,
    supported_document_extensions_text,
)
from app.ingest.text_parser import extract_text_pages


def extract_pdf_pages(*args, **kwargs):
    from app.ingest.pdf_parser import extract_pdf_pages as _extract_pdf_pages

    return _extract_pdf_pages(*args, **kwargs)

__all__ = [
    "build_chunks",
    "extract_document_pages",
    "extract_pdf_pages",
    "extract_text_pages",
    "supported_document_extensions",
    "supported_document_extensions_text",
]
