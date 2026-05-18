package com.aitravel.feedback.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class ProcessFeedbackRequest {
    @NotNull(message = "feedbackId is required")
    @Min(value = 1, message = "feedbackId must be positive")
    private Long feedbackId;

    @NotNull(message = "status is required")
    private Integer status;

    @Size(max = 2000, message = "replyContent must be <= 2000 chars")
    private String replyContent;

    public Long getFeedbackId() {
        return feedbackId;
    }

    public void setFeedbackId(Long feedbackId) {
        this.feedbackId = feedbackId;
    }

    public Integer getStatus() {
        return status;
    }

    public void setStatus(Integer status) {
        this.status = status;
    }

    public String getReplyContent() {
        return replyContent;
    }

    public void setReplyContent(String replyContent) {
        this.replyContent = replyContent;
    }
}
