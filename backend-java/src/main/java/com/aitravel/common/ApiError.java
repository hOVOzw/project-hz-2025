package com.aitravel.common;

public record ApiError(String status, String message) {
    public static ApiError of(String message) {
        return new ApiError("error", message);
    }
}

