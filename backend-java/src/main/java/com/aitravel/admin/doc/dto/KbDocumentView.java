package com.aitravel.admin.doc.dto;

import java.time.LocalDateTime;

public record KbDocumentView(
        Long docId,
        Long adminId,
        String title,
        String filePath,
        LocalDateTime uploadTime,
        Integer status,
        String errorMessage) {
}

