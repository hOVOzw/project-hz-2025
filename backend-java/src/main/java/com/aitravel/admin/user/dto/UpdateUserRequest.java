package com.aitravel.admin.user.dto;

import jakarta.validation.constraints.Email;

public class UpdateUserRequest {
    private String username;
    @Email
    private String email;

    public String getUsername() { return username; }
    public void setUsername(String username) { this.username = username; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
