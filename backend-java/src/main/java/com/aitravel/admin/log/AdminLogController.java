package com.aitravel.admin.log;

import com.aitravel.admin.log.dto.OperationLogView;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/admin/log")
public class AdminLogController {
    private final OperationLogService operationLogService;

    public AdminLogController(OperationLogService operationLogService) {
        this.operationLogService = operationLogService;
    }

    @GetMapping("/list")
    public List<OperationLogView> list(
            @RequestParam(name = "limit", defaultValue = "100") int limit, Authentication authentication) {
        requireAdmin(authentication);
        return operationLogService.list(limit);
    }

    @GetMapping("/search")
    public Map<String, Object> search(
            @RequestParam(name = "module", defaultValue = "") String module,
            @RequestParam(name = "page", defaultValue = "1") int page,
            @RequestParam(name = "size", defaultValue = "15") int size,
            Authentication authentication) {
        requireAdmin(authentication);
        return operationLogService.search(module, page, size);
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
