package com.aitravel.admin.sensitive.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class SensitiveWordUpdateRequest {
    @NotNull(message = "wordId is required")
    @Min(value = 1, message = "wordId must be positive")
    private Long wordId;

    @NotBlank(message = "word is required")
    @Size(max = 100, message = "word must be <= 100 chars")
    private String word;

    @Size(max = 100, message = "replaceWord must be <= 100 chars")
    private String replaceWord;

    @NotNull(message = "enabled is required")
    private Boolean enabled;

    public Long getWordId() {
        return wordId;
    }

    public void setWordId(Long wordId) {
        this.wordId = wordId;
    }

    public String getWord() {
        return word;
    }

    public void setWord(String word) {
        this.word = word;
    }

    public String getReplaceWord() {
        return replaceWord;
    }

    public void setReplaceWord(String replaceWord) {
        this.replaceWord = replaceWord;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
