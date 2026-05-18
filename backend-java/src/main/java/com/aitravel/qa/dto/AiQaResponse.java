package com.aitravel.qa.dto;

import com.fasterxml.jackson.databind.JsonNode;

public record AiQaResponse(String answer, JsonNode sources, JsonNode knowledge_path) {
}

