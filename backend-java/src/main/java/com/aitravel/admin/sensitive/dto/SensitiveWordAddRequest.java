package com.aitravel.admin.sensitive.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class SensitiveWordAddRequest {
    @NotBlank(message = "word is required")
    @Size(max = 100, message = "word must be <= 100 chars")
    private String word;

    @Size(max = 100, message = "replaceWord must be <= 100 chars")
    private String replaceWord;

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
}
