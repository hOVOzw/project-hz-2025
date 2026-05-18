package com.aitravel.qa.dto;

import java.time.LocalDateTime;
import java.util.List;

public record SessionGroup(
        String sessionId,
        String firstQuestion,
        int turnCount,
        LocalDateTime startTime,
        LocalDateTime lastTime,
        List<QaResult> records) {
}
