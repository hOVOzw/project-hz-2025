package com.aitravel.admin.graph.dto;

import jakarta.validation.constraints.Min;

public class GraphBuildRequest {
    @Min(value = 1, message = "doc_id must be positive")
    private Long docId;

    public Long getDocId() {
        return docId;
    }

    public void setDocId(Long docId) {
        this.docId = docId;
    }
}

