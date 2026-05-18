package com.aitravel.admin.graph;

import com.aitravel.admin.graph.dto.GraphBuildRequest;
import com.aitravel.admin.graph.dto.GraphBuildResponse;
import com.aitravel.admin.graph.dto.GraphQueryRequest;
import com.aitravel.admin.graph.dto.GraphQueryResponse;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/admin/graph")
public class AdminGraphController {
    private final AdminGraphService service;

    public AdminGraphController(AdminGraphService service) {
        this.service = service;
    }

    @PostMapping("/build")
    public GraphBuildResponse build(@Valid @RequestBody GraphBuildRequest req, Authentication authentication) {
        requireAdmin(authentication);
        return service.build(req.getDocId());
    }

    @PostMapping("/upload-build")
    public GraphBuildResponse uploadBuild(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "force", defaultValue = "false") boolean force,
            Authentication authentication) {
        requireAdmin(authentication);
        return service.uploadBuild(file, force);
    }

    @PostMapping("/sources")
    public JsonNode sources(Authentication authentication) {
        requireAdmin(authentication);
        return service.sources();
    }

    @PostMapping("/query")
    public GraphQueryResponse query(@Valid @RequestBody GraphQueryRequest req, Authentication authentication) {
        requireAdmin(authentication);
        return service.query(req.getQuery().trim());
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
