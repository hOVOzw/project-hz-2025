package com.aitravel.admin.graph.dto;

public record GraphBuildResponse(
        String status, Long doc_id, String source_name, Integer entities, Integer relations, String message) {
}
