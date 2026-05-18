package com.aitravel.auth.dto;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

public record UserView(Long userId, String email, String username, String avatarUrl, String registrationTime, String lastLoginTime) {
    public UserView(Long userId, String email, String username, String avatarUrl) {
        this(userId, email, username, avatarUrl, null, null);
    }

    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    public static String fmt(LocalDateTime dt) {
        return dt == null ? null : dt.format(FMT);
    }
}

