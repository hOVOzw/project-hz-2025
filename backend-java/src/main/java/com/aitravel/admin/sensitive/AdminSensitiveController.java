package com.aitravel.admin.sensitive;

import com.aitravel.admin.sensitive.dto.SensitiveWordAddRequest;
import com.aitravel.admin.sensitive.dto.SensitiveWordDeleteRequest;
import com.aitravel.admin.sensitive.dto.SensitiveWordUpdateRequest;
import com.aitravel.admin.sensitive.dto.SensitiveWordView;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/admin/sensitive")
public class AdminSensitiveController {
    private final AdminSensitiveService service;

    public AdminSensitiveController(AdminSensitiveService service) {
        this.service = service;
    }

    @GetMapping("/list")
    public List<SensitiveWordView> list(
            @RequestParam(name = "limit", defaultValue = "100") int limit, Authentication authentication) {
        requireAdmin(authentication);
        return service.list(limit);
    }

    @PostMapping("/add")
    public SensitiveWordView add(@Valid @RequestBody SensitiveWordAddRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.add(principal.id(), req.getWord(), req.getReplaceWord());
    }

    @PostMapping("/update")
    public SensitiveWordView update(
            @Valid @RequestBody SensitiveWordUpdateRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.update(principal.id(), req.getWordId(), req.getWord(), req.getReplaceWord(), req.getEnabled());
    }

    @PostMapping("/delete")
    public Map<String, Object> delete(
            @Valid @RequestBody SensitiveWordDeleteRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        service.delete(principal.id(), req.getWordId());
        return Map.of("status", "ok", "wordId", req.getWordId());
    }

    private AuthPrincipal requireAdmin(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthPrincipal principal)) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        }
        if (!"admin".equals(principal.role())) {
            throw new ApiException(HttpStatus.FORBIDDEN, "forbidden");
        }
        return principal;
    }
}
