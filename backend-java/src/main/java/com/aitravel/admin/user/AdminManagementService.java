package com.aitravel.admin.user;

import com.aitravel.common.ApiException;
import com.aitravel.domain.Admin;
import com.aitravel.mapper.AdminMapper;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class AdminManagementService {
    private final AdminMapper adminMapper;
    private final PasswordEncoder passwordEncoder;

    public AdminManagementService(AdminMapper adminMapper, PasswordEncoder passwordEncoder) {
        this.adminMapper = adminMapper;
        this.passwordEncoder = passwordEncoder;
    }

    public Admin getById(Long adminId) {
        return adminMapper.findById(adminId);
    }

    public List<Admin> list(int limit) {
        return adminMapper.listAll(Math.max(1, Math.min(limit, 100)));
    }

    public Admin create(String username, String password, Integer role) {
        if (adminMapper.findByUsername(username) != null) {
            throw new ApiException(HttpStatus.CONFLICT, "管理员账号已存在");
        }
        Admin admin = new Admin();
        admin.setUsername(username);
        admin.setPassword(passwordEncoder.encode(password));
        admin.setRole(role != null ? role : 1);
        adminMapper.insert(admin);
        return admin;
    }

    public void delete(Long adminId) {
        Admin admin = adminMapper.findById(adminId);
        if (admin == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "管理员不存在");
        }
        if (admin.getRole() != null && admin.getRole() >= 99) {
            throw new ApiException(HttpStatus.FORBIDDEN, "不能删除超级管理员");
        }
        adminMapper.deleteById(adminId);
    }
}
