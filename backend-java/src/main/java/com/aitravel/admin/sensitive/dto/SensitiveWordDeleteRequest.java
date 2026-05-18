package com.aitravel.admin.sensitive.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public class SensitiveWordDeleteRequest {
    @NotNull(message = "wordId is required")
    @Min(value = 1, message = "wordId must be positive")
    private Long wordId;

    public Long getWordId() {
        return wordId;
    }

    public void setWordId(Long wordId) {
        this.wordId = wordId;
    }
}
