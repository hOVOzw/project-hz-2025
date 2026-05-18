package com.aitravel.admin.graph.dto;

import com.fasterxml.jackson.databind.JsonNode;

public record GraphQueryResponse(
        String status, String query, JsonNode entities, JsonNode relations, JsonNode knowledge_path) {
}

