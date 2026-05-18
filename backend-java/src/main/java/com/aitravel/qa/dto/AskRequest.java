package com.aitravel.qa.dto;

import jakarta.validation.constraints.NotBlank;

public class AskRequest {
    @NotBlank(message = "question is required")
    private String question;
    private String mode;
    private String sessionId;
    private java.util.List<java.util.Map<String, String>> history;

    public String getQuestion() {
        return question;
    }

    public void setQuestion(String question) {
        this.question = question;
    }

    public String getMode() {
        return mode;
    }

    public void setMode(String mode) {
        this.mode = mode;
    }

    public String getSessionId() {
        return sessionId;
    }

    public void setSessionId(String sessionId) {
        this.sessionId = sessionId;
    }

    public java.util.List<java.util.Map<String, String>> getHistory() {
        return history;
    }

    public void setHistory(java.util.List<java.util.Map<String, String>> history) {
        this.history = history;
    }
}
