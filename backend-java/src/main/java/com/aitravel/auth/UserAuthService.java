package com.aitravel.auth;

import com.aitravel.common.ApiException;
import com.aitravel.domain.User;
import com.aitravel.mapper.UserMapper;
import com.aitravel.security.JwtTokenService;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class UserAuthService {
    private final UserMapper userMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtTokenService tokenService;

    public UserAuthService(UserMapper userMapper, PasswordEncoder passwordEncoder, JwtTokenService tokenService) {
        this.userMapper = userMapper;
        this.passwordEncoder = passwordEncoder;
        this.tokenService = tokenService;
    }

    public AuthResult register(String email, String username, String rawPassword) {
        User existing = userMapper.findByEmail(email);
        if (existing != null) {
            throw new ApiException(HttpStatus.CONFLICT, "email already exists");
        }
        User user = new User();
        user.setEmail(email);
        user.setUsername(username);
        user.setPassword(passwordEncoder.encode(rawPassword));
        user.setAvatarUrl(null);
        userMapper.insert(user);

        String token = tokenService.createUserToken(user.getUserId());
        return new AuthResult(token, user);
    }

    public AuthResult login(String email, String rawPassword) {
        User user = userMapper.findByEmail(email);
        if (user == null) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "invalid credentials");
        }
        if (user.getIsDeleted() != null && user.getIsDeleted() == 1) {
            throw new ApiException(HttpStatus.FORBIDDEN, "account deleted");
        }
        if (user.getIsFrozen() != null && user.getIsFrozen() == 1) {
            throw new ApiException(HttpStatus.FORBIDDEN, "account frozen");
        }
        if (!passwordEncoder.matches(rawPassword, user.getPassword())) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "invalid credentials");
        }
        userMapper.updateLastLoginTime(user.getUserId());
        String token = tokenService.createUserToken(user.getUserId());
        return new AuthResult(token, user);
    }

    public void changePassword(Long userId, String oldPassword, String newPassword) {
        User user = userMapper.findById(userId);
        if (user == null) throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        if (!passwordEncoder.matches(oldPassword, user.getPassword()))
            throw new ApiException(HttpStatus.BAD_REQUEST, "old password is incorrect");
        userMapper.updatePassword(userId, passwordEncoder.encode(newPassword));
    }

    public User updateProfile(Long userId, String username, String email) {
        User user = userMapper.findById(userId);
        if (user == null) throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        String name = username != null && !username.isBlank() ? username.trim() : user.getUsername();
        String mail = email != null && !email.isBlank() ? email.trim() : user.getEmail();
        userMapper.updateUser(userId, name, mail);
        return userMapper.findById(userId);
    }

    public void updateAvatar(Long userId, String avatarUrl) {
        User user = userMapper.findById(userId);
        if (user == null) throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        userMapper.updateAvatar(userId, avatarUrl);
    }

    public User getById(Long userId) {
        return userMapper.findById(userId);
    }

    public record AuthResult(String token, User user) {
    }
}

