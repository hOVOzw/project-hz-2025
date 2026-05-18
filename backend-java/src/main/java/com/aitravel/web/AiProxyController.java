package com.aitravel.web;

import com.aitravel.config.AiClientProperties;
import com.aitravel.config.AiHttpClients;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@RestController
public class AiProxyController {
    private final RestClient restClient;

    public AiProxyController(AiClientProperties properties) {
        this.restClient = AiHttpClients.restClient(properties);
    }

    @GetMapping("/api/ai/health")
    public ResponseEntity<?> aiHealth() {
        try {
            Object body =
                    restClient
                            .get()
                            .uri("/ai/health")
                            .accept(MediaType.APPLICATION_JSON)
                            .retrieve()
                            .body(Object.class);
            return ResponseEntity.ok(body);
        } catch (RestClientException e) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                    .body(Map.of("status", "error", "message", "FastAPI unreachable"));
        }
    }
}
