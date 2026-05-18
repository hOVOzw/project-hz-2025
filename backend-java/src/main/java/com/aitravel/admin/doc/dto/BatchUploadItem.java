package com.aitravel.admin.doc.dto;

public record BatchUploadItem(String fileName, boolean success, KbDocumentView document, IngestResponse ingest, String error) {
}

