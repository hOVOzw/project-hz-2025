package com.aitravel.qa;

import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
public class ChatController {
    private final QaService qaService;

    public ChatController(QaService qaService) {
        this.qaService = qaService;
    }

    @PostMapping(value = "/api/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter stream(@RequestBody Map<String, String> body, Authentication authentication) {
        AuthPrincipal principal = requireUser(authentication);
        String message = body.getOrDefault("message", "");
        String sessionId = body.getOrDefault("session_id", "");
        if (message.isBlank()) throw new ApiException(HttpStatus.BAD_REQUEST, "message required");
        return qaService.chatStream(principal.id(), message, sessionId);
    }

    private AuthPrincipal requireUser(Authentication auth) {
        if (auth == null || !(auth.getPrincipal() instanceof AuthPrincipal))
            throw new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized");
        return (AuthPrincipal) auth.getPrincipal();
    }
}
