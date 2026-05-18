package com.aitravel.auth;

import com.aitravel.common.ApiException;
import com.aitravel.domain.Admin;
import com.aitravel.mapper.AdminMapper;
import com.aitravel.security.JwtTokenService;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class AdminAuthService {
    private final AdminMapper adminMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtTokenService tokenService;

    public AdminAuthService(AdminMapper adminMapper, PasswordEncoder passwordEncoder, JwtTokenService tokenService) {
        this.adminMapper = adminMapper;
        this.passwordEncoder = passwordEncoder;
        this.tokenService = tokenService;
    }

    public AuthResult login(String username, String rawPassword) {
        Admin admin = adminMapper.findByUsername(username);
        if (admin == null) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "invalid credentials");
        }
        String stored = admin.getPassword();
        if (stored == null) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "invalid credentials");
        }

        boolean ok;
        if (stored.startsWith("$2a$") || stored.startsWith("$2b$") || stored.startsWith("$2y$")) {
            ok = passwordEncoder.matches(rawPassword, stored);
        } else {
            ok = rawPassword.equals(stored);
            if (ok) {
                String hashed = passwordEncoder.encode(rawPassword);
                adminMapper.updatePassword(admin.getAdminId(), hashed);
                admin.setPassword(hashed);
            }
        }

        if (!ok) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "invalid credentials");
        }
        adminMapper.updateLastLoginTime(admin.getAdminId());
        String token = tokenService.createAdminToken(admin.getAdminId());
        return new AuthResult(token, admin);
    }

    public void changePassword(Long adminId, String oldPassword, String newPassword) {
        Admin admin = adminMapper.findById(adminId);
        if (admin == null) throw new ApiException(HttpStatus.NOT_FOUND, "admin not found");
        if (!passwordEncoder.matches(oldPassword, admin.getPassword()))
            throw new ApiException(HttpStatus.BAD_REQUEST, "old password is incorrect");
        adminMapper.updatePassword(adminId, passwordEncoder.encode(newPassword));
    }

    public Admin getById(Long adminId) {
        return adminMapper.findById(adminId);
    }

    public record AuthResult(String token, Admin admin) {
    }
}
