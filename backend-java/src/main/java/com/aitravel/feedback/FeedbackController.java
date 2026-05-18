package com.aitravel.feedback;

import com.aitravel.common.ApiException;
import com.aitravel.feedback.dto.FeedbackView;
import com.aitravel.feedback.dto.ProcessFeedbackRequest;
import com.aitravel.feedback.dto.SubmitFeedbackRequest;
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
@RequestMapping("/api/feedback")
public class FeedbackController {
    private final FeedbackService service;

    public FeedbackController(FeedbackService service) {
        this.service = service;
    }

    @PostMapping("/submit")
    public FeedbackView submit(@Valid @RequestBody SubmitFeedbackRequest req, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return service.submit(principal.id(), req.getContent(), req.getFeedbackType(), req.getContact());
    }

    @PostMapping("/rate")
    public void rate(@RequestBody Map<String, Object> req, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        Long feedbackId = Long.valueOf(req.get("feedbackId").toString());
        Integer satisfaction = Integer.valueOf(req.get("satisfaction").toString());
        service.rate(principal.id(), feedbackId, satisfaction);
    }

    @GetMapping("/stats")
    public Map<String, Object> stats(Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return service.stats(principal.id());
    }

    @GetMapping("/my")
    public List<FeedbackView> myList(
            @RequestParam(name = "limit", defaultValue = "20") int limit, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return service.myList(principal.id(), limit);
    }

    @GetMapping("/admin/list")
    public List<FeedbackView> adminList(
            @RequestParam(name = "status", required = false) Integer status,
            @RequestParam(name = "limit", defaultValue = "50") int limit,
            Authentication authentication) {
        requireAdmin(authentication);
        return service.adminList(status, limit);
    }

    @PostMapping("/admin/process")
    public FeedbackView process(@Valid @RequestBody ProcessFeedbackRequest req, Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.process(req.getFeedbackId(), req.getStatus(), req.getReplyContent(), principal.id());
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
