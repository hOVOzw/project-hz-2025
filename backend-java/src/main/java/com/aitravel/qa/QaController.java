package com.aitravel.qa;

import com.aitravel.common.ApiException;
import com.aitravel.qa.dto.AskRequest;
import com.aitravel.qa.dto.QaResult;
import com.aitravel.qa.dto.SessionGroup;
import com.aitravel.security.AuthPrincipal;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping("/api/qa")
public class QaController {
    private final QaService qaService;

    public QaController(QaService qaService) {
        this.qaService = qaService;
    }

    @PostMapping("/ask")
    public QaResult ask(@Valid @RequestBody AskRequest req, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return qaService.ask(principal.id(), req.getQuestion(), req.getMode(), req.getSessionId(), req.getHistory());
    }

    @PostMapping(value = "/ask/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter askStream(@Valid @RequestBody AskRequest req, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return qaService.askStream(principal.id(), req.getQuestion(), req.getMode(), req.getSessionId(), req.getHistory());
    }

    @PostMapping("/debug")
    public JsonNode debug(@Valid @RequestBody AskRequest req, Authentication authentication) {
        requireUser(authentication);
        return qaService.debug(req.getQuestion());
    }

    @GetMapping("/history")
    public List<QaResult> history(
            @RequestParam(name = "limit", defaultValue = "20") int limit,
            Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return qaService.history(principal.id(), limit);
    }

    @GetMapping("/session/{sessionId}")
    public List<QaResult> getSession(
            @PathVariable("sessionId") String sessionId,
            Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return qaService.getSession(principal.id(), sessionId);
    }

    @DeleteMapping("/session/{sessionId}")
    public void deleteSession(
            @PathVariable("sessionId") String sessionId,
            Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        qaService.deleteSession(principal.id(), sessionId);
    }

    @DeleteMapping("/sessions")
    public void deleteAllSessions(Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        qaService.deleteAllSessions(principal.id());
    }

    @GetMapping("/sessions")
    public List<SessionGroup> sessions(
            @RequestParam(name = "limit", defaultValue = "20") int limit,
            Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        return qaService.listSessions(principal.id(), limit);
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
