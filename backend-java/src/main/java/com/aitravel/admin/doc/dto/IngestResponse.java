package com.aitravel.admin.doc.dto;

public record IngestResponse(String status, Long doc_id, Integer chunks, String message) {
}

