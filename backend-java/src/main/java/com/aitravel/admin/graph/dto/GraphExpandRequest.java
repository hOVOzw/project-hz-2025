package com.aitravel.admin.graph.dto;

import jakarta.validation.constraints.NotBlank;

public class GraphExpandRequest {
    @NotBlank
    private String entityId;

    private String entityType;

    public String getEntityId() { return entityId; }
    public void setEntityId(String entityId) { this.entityId = entityId; }
    public String getEntityType() { return entityType; }
    public void setEntityType(String entityType) { this.entityType = entityType; }
}
