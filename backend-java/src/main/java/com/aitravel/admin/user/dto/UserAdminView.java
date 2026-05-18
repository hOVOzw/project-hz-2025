package com.aitravel.admin.user.dto;

import java.time.LocalDateTime;

public class UserAdminView {
    private Long userId;
    private String username;
    private String email;
    private String avatarUrl;
    private LocalDateTime registrationTime;
    private LocalDateTime lastLoginTime;
    private Integer isFrozen;
    private Integer isDeleted;

    public UserAdminView() {
    }

    public UserAdminView(Long userId, String username, String email, String avatarUrl,
                         LocalDateTime registrationTime, LocalDateTime lastLoginTime,
                         Integer isFrozen, Integer isDeleted) {
        this.userId = userId;
        this.username = username;
        this.email = email;
        this.avatarUrl = avatarUrl;
        this.registrationTime = registrationTime;
        this.lastLoginTime = lastLoginTime;
        this.isFrozen = isFrozen;
        this.isDeleted = isDeleted;
    }

    public Long getUserId() {
        return userId;
    }

    public void setUserId(Long userId) {
        this.userId = userId;
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getAvatarUrl() {
        return avatarUrl;
    }

    public void setAvatarUrl(String avatarUrl) {
        this.avatarUrl = avatarUrl;
    }

    public LocalDateTime getRegistrationTime() {
        return registrationTime;
    }

    public void setRegistrationTime(LocalDateTime registrationTime) {
        this.registrationTime = registrationTime;
    }

    public LocalDateTime getLastLoginTime() {
        return lastLoginTime;
    }

    public void setLastLoginTime(LocalDateTime lastLoginTime) {
        this.lastLoginTime = lastLoginTime;
    }

    public Integer getIsFrozen() {
        return isFrozen;
    }

    public void setIsFrozen(Integer isFrozen) {
        this.isFrozen = isFrozen;
    }

    public Integer getIsDeleted() {
        return isDeleted;
    }

    public void setIsDeleted(Integer isDeleted) {
        this.isDeleted = isDeleted;
    }
}
