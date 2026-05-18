package com.aitravel.admin.graph.dto;

import jakarta.validation.constraints.NotBlank;

public class GraphQueryRequest {
    @NotBlank(message = "query is required")
    private String query;

    public String getQuery() {
        return query;
    }

    public void setQuery(String query) {
        this.query = query;
    }
}

