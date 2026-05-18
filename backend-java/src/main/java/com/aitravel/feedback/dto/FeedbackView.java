package com.aitravel.feedback.dto;

import java.time.LocalDateTime;

public record FeedbackView(
        Long feedbackId,
        Long userId,
        String content,
        Integer status,
        String replyContent,
        LocalDateTime createTime,
        LocalDateTime processTime,
        Long processAdminId,
        String feedbackType,
        String contact,
        Integer satisfaction) {
}
