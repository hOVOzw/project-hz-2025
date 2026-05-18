package com.aitravel.feedback.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class SubmitFeedbackRequest {
    @NotBlank(message = "content is required")
    @Size(max = 2000, message = "content must be <= 2000 chars")
    private String content;
    private String feedbackType = "bug";
    private String contact;

    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }
    public String getFeedbackType() { return feedbackType; }
    public void setFeedbackType(String feedbackType) { this.feedbackType = feedbackType; }
    public String getContact() { return contact; }
    public void setContact(String contact) { this.contact = contact; }
}
