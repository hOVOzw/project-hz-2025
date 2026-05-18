package com.aitravel.config;

import com.aitravel.domain.Admin;
import com.aitravel.mapper.AdminMapper;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

@Component
public class BootstrapAdminRunner implements ApplicationRunner {
    private final BootstrapAdminProperties properties;
    private final AdminMapper adminMapper;
    private final PasswordEncoder passwordEncoder;

    public BootstrapAdminRunner(
            BootstrapAdminProperties properties, AdminMapper adminMapper, PasswordEncoder passwordEncoder) {
        this.properties = properties;
        this.adminMapper = adminMapper;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (!properties.isEnabled()) {
            return;
        }
        if (properties.getUsername() == null || properties.getUsername().isBlank()) {
            return;
        }
        if (properties.getPassword() == null || properties.getPassword().isBlank()) {
            return;
        }
        if (adminMapper.countAll() > 0) {
            return;
        }
        Admin admin = new Admin();
        admin.setUsername(properties.getUsername());
        admin.setPassword(passwordEncoder.encode(properties.getPassword()));
        admin.setRole(properties.getRole());
        adminMapper.insert(admin);
    }
}

