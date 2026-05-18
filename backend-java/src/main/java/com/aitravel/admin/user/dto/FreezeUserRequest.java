package com.aitravel.admin.user.dto;

import jakarta.validation.constraints.NotNull;

public class FreezeUserRequest {
    @NotNull(message = "userId is required")
    private Long userId;

    @NotNull(message = "isFrozen is required")
    private Integer isFrozen;

    public FreezeUserRequest() {
    }

    public FreezeUserRequest(Long userId, Integer isFrozen) {
        this.userId = userId;
        this.isFrozen = isFrozen;
    }

    public Long getUserId() {
        return userId;
    }

    public void setUserId(Long userId) {
        this.userId = userId;
    }

    public Integer getIsFrozen() {
        return isFrozen;
    }

    public void setIsFrozen(Integer isFrozen) {
        this.isFrozen = isFrozen;
    }
}
