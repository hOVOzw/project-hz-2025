package com.aitravel.qa.dto;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.LocalDateTime;

public record QaResult(
        Long recordId,
        String sessionId,
        String question,
        String answer,
        JsonNode sources,
        JsonNode knowledgePath,
        LocalDateTime createTime) {
}

