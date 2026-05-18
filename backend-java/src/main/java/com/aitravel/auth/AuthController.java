package com.aitravel.auth;

import com.aitravel.auth.dto.AdminAuthResponse;
import com.aitravel.auth.dto.AdminLoginRequest;
import com.aitravel.auth.dto.AdminView;
import com.aitravel.auth.dto.AuthResponse;
import com.aitravel.auth.dto.ChangePasswordRequest;
import com.aitravel.auth.dto.LoginRequest;
import com.aitravel.auth.dto.MeResponse;
import com.aitravel.auth.dto.RegisterRequest;
import com.aitravel.auth.dto.UserView;
import java.util.Map;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final UserAuthService userAuthService;
    private final AdminAuthService adminAuthService;

    public AuthController(UserAuthService userAuthService, AdminAuthService adminAuthService) {
        this.userAuthService = userAuthService;
        this.adminAuthService = adminAuthService;
    }

    @PostMapping("/register")
    public AuthResponse register(@Valid @RequestBody RegisterRequest req) {
        var result = userAuthService.register(req.getEmail(), req.getUsername(), req.getPassword());
        var user = result.user();
        return new AuthResponse(
                result.token(),
                new UserView(user.getUserId(), user.getEmail(), user.getUsername(), user.getAvatarUrl(), UserView.fmt(user.getRegistrationTime()), UserView.fmt(user.getLastLoginTime())));
    }

    @PostMapping("/login")
    public AuthResponse login(@Valid @RequestBody LoginRequest req) {
        var result = userAuthService.login(req.getEmail(), req.getPassword());
        var user = result.user();
        return new AuthResponse(
                result.token(),
                new UserView(user.getUserId(), user.getEmail(), user.getUsername(), user.getAvatarUrl(), UserView.fmt(user.getRegistrationTime()), UserView.fmt(user.getLastLoginTime())));
    }

    @PostMapping("/admin/login")
    public AdminAuthResponse adminLogin(@Valid @RequestBody AdminLoginRequest req) {
        var result = adminAuthService.login(req.getUsername(), req.getPassword());
        var admin = result.admin();
        return new AdminAuthResponse(result.token(), new AdminView(admin.getAdminId(), admin.getUsername(), admin.getRole()));
    }

    @PostMapping("/change-password")
    public Map<String, Object> changePassword(@Valid @RequestBody ChangePasswordRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAny(authentication);
        if ("user".equals(principal.role())) {
            userAuthService.changePassword(principal.id(), req.getOldPassword(), req.getNewPassword());
        } else {
            adminAuthService.changePassword(principal.id(), req.getOldPassword(), req.getNewPassword());
        }
        return Map.of("status", "ok");
    }

    @PostMapping("/profile")
    public UserView updateProfile(@RequestBody Map<String, String> req, Authentication authentication) {
        AuthPrincipal principal = requireAny(authentication);
        String username = req.get("username");
        String email = req.get("email");
        if ("user".equals(principal.role())) {
            var user = userAuthService.updateProfile(principal.id(), username, email);
            return new UserView(user.getUserId(), user.getEmail(), user.getUsername(), user.getAvatarUrl(), UserView.fmt(user.getRegistrationTime()), UserView.fmt(user.getLastLoginTime()));
        }
        throw new ApiException(HttpStatus.BAD_REQUEST, "admin profile update not supported");
    }

    @GetMapping("/me")
    public MeResponse me(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthPrincipal principal)) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        }
        if ("user".equals(principal.role())) {
            var user = userAuthService.getById(principal.id());
            if (user == null) {
                throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
            }
            return new MeResponse("user", new UserView(user.getUserId(), user.getEmail(), user.getUsername(), user.getAvatarUrl(), UserView.fmt(user.getRegistrationTime()), UserView.fmt(user.getLastLoginTime())));
        }
        if ("admin".equals(principal.role())) {
            var admin = adminAuthService.getById(principal.id());
            if (admin == null) {
                throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
            }
            return new MeResponse("admin", new AdminView(admin.getAdminId(), admin.getUsername(), admin.getRole()));
        }
        throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
    }

    @GetMapping("/avatar/{filename}")
    public void getAvatar(@PathVariable("filename") String filename, HttpServletResponse response) throws IOException {
        String userDir = System.getProperty("user.dir");
        Path file = Path.of(userDir, "..", "..", "frontend", "public", "avatars", filename).normalize();
        if (!Files.exists(file)) { response.setStatus(404); return; }
        response.setContentType("image/png");
        Files.copy(file, response.getOutputStream());
    }

    @PostMapping("/avatar")
    public Map<String, Object> uploadAvatar(@RequestParam("file") MultipartFile file, Authentication authentication) {
        AuthPrincipal principal = requireAny(authentication);
        if (file.isEmpty()) throw new ApiException(HttpStatus.BAD_REQUEST, "file is empty");
        String ext = ".png";
        String original = file.getOriginalFilename();
        if (original != null && original.contains(".")) {
            ext = original.substring(original.lastIndexOf("."));
            if (ext.length() > 5) ext = ".png";
        }
        String filename = "avatar_" + principal.id() + "_" + UUID.randomUUID().toString().substring(0, 8) + ext;
        String userDir = System.getProperty("user.dir");
        // user.dir is backend-java/, so ../../frontend/public/avatars/
        Path avatarDir = Path.of(userDir, "..", "..", "frontend", "public", "avatars").normalize();
        try {
            Files.createDirectories(avatarDir);
            file.transferTo(avatarDir.resolve(filename));
        } catch (Exception e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "avatar upload failed: " + e.getMessage());
        }
        String url = "/api/auth/avatar/" + filename;
        if ("user".equals(principal.role())) {
            userAuthService.updateAvatar(principal.id(), url);
        }
        return Map.of("status", "ok", "avatarUrl", url);
    }

    private AuthPrincipal requireAny(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthPrincipal principal))
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        return principal;
    }
}

