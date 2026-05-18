package com.aitravel.auth.dto;

public record AuthResponse(String token, UserView user) {
}

