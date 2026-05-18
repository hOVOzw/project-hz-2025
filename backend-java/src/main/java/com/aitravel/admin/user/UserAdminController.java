package com.aitravel.admin.user;

import com.aitravel.admin.user.dto.CreateUserRequest;
import com.aitravel.admin.user.dto.DeleteUserRequest;
import com.aitravel.admin.user.dto.FreezeUserRequest;
import com.aitravel.admin.user.dto.ResetPasswordRequest;
import com.aitravel.admin.user.dto.UpdateUserRequest;
import com.aitravel.admin.user.dto.UserAdminView;
import com.aitravel.common.ApiException;
import com.aitravel.domain.Admin;
import com.aitravel.security.AuthPrincipal;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/admin/user")
public class UserAdminController {
    private final UserAdminService service;
    private final AdminManagementService adminManagementService;

    public UserAdminController(UserAdminService service, AdminManagementService adminManagementService) {
        this.service = service;
        this.adminManagementService = adminManagementService;
    }

    @GetMapping("/list")
    public List<UserAdminView> list(
            @RequestParam(name = "limit", defaultValue = "20") int limit,
            Authentication authentication) {
        requireAdmin(authentication);
        return service.list(limit);
    }

    @PostMapping("/freeze")
    public UserAdminView freeze(@Valid @RequestBody FreezeUserRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.freezeUser(principal.id(), req.getUserId(), req.getIsFrozen());
    }

    @GetMapping("/search")
    public Map<String, Object> search(
            @RequestParam(name = "keyword", defaultValue = "") String keyword,
            @RequestParam(name = "page", defaultValue = "1") int page,
            @RequestParam(name = "size", defaultValue = "15") int size,
            Authentication authentication) {
        requireAdmin(authentication);
        return service.search(keyword, page, size);
    }

    @GetMapping("/stats")
    public Map<String, Object> stats(Authentication authentication) {
        requireAdmin(authentication);
        return service.stats();
    }

    @GetMapping("/recent")
    public List<UserAdminView> recent(
            @RequestParam(name = "limit", defaultValue = "5") int limit,
            Authentication authentication) {
        requireAdmin(authentication);
        return service.recent(limit);
    }

    @PostMapping("/create")
    public UserAdminView create(@Valid @RequestBody CreateUserRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.createUser(principal.id(), req.getUsername(), req.getEmail(), req.getPassword());
    }

    @PostMapping("/{userId}/update")
    public UserAdminView update(
            @PathVariable("userId") Long userId,
            @Valid @RequestBody UpdateUserRequest req,
            Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.updateUser(principal.id(), userId, req.getUsername(), req.getEmail());
    }

    @PostMapping("/{userId}/password")
    public Map<String, Object> resetPassword(
            @PathVariable("userId") Long userId,
            @Valid @RequestBody ResetPasswordRequest req,
            Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        service.resetPassword(principal.id(), userId, req.getPassword());
        return Map.of("status", "ok", "userId", userId);
    }

    @PostMapping("/delete")
    public Map<String, Object> delete(@Valid @RequestBody DeleteUserRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        service.deleteUser(principal.id(), req.getUserId());
        return Map.of("status", "ok", "userId", req.getUserId());
    }

    // ── Admin management (super admin only) ──

    @PostMapping("/admins/list")
    public List<?> listAdmins(Authentication authentication) {
        AuthPrincipal principal = requireSuperAdmin(authentication);
        return adminManagementService.list(100).stream()
                .map(a -> Map.of("adminId", a.getAdminId(), "username", a.getUsername(),
                        "role", a.getRole() != null ? a.getRole() : 1,
                        "createTime", a.getCreateTime() != null ? a.getCreateTime().toString() : ""))
                .toList();
    }

    @PostMapping("/admins/create")
    public Map<String, Object> createAdmin(@RequestBody Map<String, Object> req, Authentication authentication) {
        AuthPrincipal principal = requireSuperAdmin(authentication);
        String username = (String) req.get("username");
        String password = (String) req.get("password");
        Integer role = req.get("role") instanceof Number n ? n.intValue() : 1;
        if (username == null || username.isBlank() || password == null || password.isBlank()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "username and password required");
        }
        Admin admin = adminManagementService.create(username, password, role);
        return Map.of("status", "ok", "adminId", admin.getAdminId(), "username", admin.getUsername());
    }

    @PostMapping("/admins/delete")
    public Map<String, Object> deleteAdmin(@RequestBody Map<String, Long> req, Authentication authentication) {
        AuthPrincipal principal = requireSuperAdmin(authentication);
        Long adminId = req.get("adminId");
        if (adminId == null) throw new ApiException(HttpStatus.BAD_REQUEST, "adminId required");
        adminManagementService.delete(adminId);
        return Map.of("status", "ok", "adminId", adminId);
    }

    // ── Auth ──

    private AuthPrincipal requireAdmin(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthPrincipal principal)) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        }
        if (!"admin".equals(principal.role())) {
            throw new ApiException(HttpStatus.FORBIDDEN, "forbidden");
        }
        return principal;
    }

    private AuthPrincipal requireSuperAdmin(Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        // Check admin role >= 99 in DB
        Admin admin = adminManagementService.getById(principal.id());
        if (admin == null || admin.getRole() == null || admin.getRole() < 99) {
            throw new ApiException(HttpStatus.FORBIDDEN, "super admin required");
        }
        return principal;
    }
}
