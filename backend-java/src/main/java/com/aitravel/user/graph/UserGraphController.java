package com.aitravel.user.graph;

import com.aitravel.admin.graph.AdminGraphService;
import com.aitravel.admin.graph.dto.GraphExpandRequest;
import com.aitravel.admin.graph.dto.GraphQueryRequest;
import com.aitravel.admin.graph.dto.GraphQueryResponse;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/user/graph")
public class UserGraphController {
    private final AdminGraphService graphService;

    public UserGraphController(AdminGraphService graphService) {
        this.graphService = graphService;
    }

    @PostMapping("/query")
    public GraphQueryResponse query(@Valid @RequestBody GraphQueryRequest req, Authentication authentication) {
        requireUser(authentication);
        return graphService.query(req.getQuery().trim());
    }

    @PostMapping("/expand")
    public GraphQueryResponse expand(@Valid @RequestBody GraphExpandRequest req, Authentication authentication) {
        requireUser(authentication);
        return graphService.expand(req.getEntityId(), req.getEntityType());
    }

    private AuthPrincipal requireUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthPrincipal principal)) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        }
        if (!"user".equals(principal.role())) {
            throw new ApiException(HttpStatus.FORBIDDEN, "forbidden");
        }
        return principal;
    }
}
