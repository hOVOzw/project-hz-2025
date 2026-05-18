package com.aitravel.qa;

import com.aitravel.common.ApiException;
import com.aitravel.config.AiClientProperties;
import com.aitravel.config.AiHttpClients;
import com.aitravel.domain.QaRecord;
import com.aitravel.mapper.QaRecordMapper;
import com.aitravel.qa.dto.AiQaResponse;
import com.aitravel.qa.dto.QaResult;
import com.aitravel.qa.dto.SessionGroup;
import com.aitravel.safety.SensitiveWordFilterService;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResponseExtractor;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@Service
public class QaService {
    private final String aiBaseUrl;
    private final RestTemplate restTemplate;
    private final QaRecordMapper qaRecordMapper;
    private final ObjectMapper objectMapper;
    private final SensitiveWordFilterService sensitiveWordFilterService;

    public QaService(
            AiClientProperties aiClientProperties,
            QaRecordMapper qaRecordMapper,
            ObjectMapper objectMapper,
            SensitiveWordFilterService sensitiveWordFilterService) {
        this.aiBaseUrl = aiClientProperties.getBaseUrl();
        this.restTemplate = AiHttpClients.restTemplate(aiClientProperties);
        this.qaRecordMapper = qaRecordMapper;
        this.objectMapper = objectMapper;
        this.sensitiveWordFilterService = sensitiveWordFilterService;
    }

    public QaResult ask(Long userId, String question, String mode, String sessionId, java.util.List<java.util.Map<String, String>> history) {
        String maskedQuestion = sensitiveWordFilterService.mask(question);
        String safeMode = normalizeMode(mode);
        AiQaResponse ai;
        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("question", maskedQuestion);
            payload.put("mode", safeMode);
            if (history != null && !history.isEmpty()) {
                payload.put("history", history);
            }
            String json = toJsonString(payload);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(List.of(MediaType.APPLICATION_JSON));
            HttpEntity<String> entity = new HttpEntity<>(json, headers);
            ResponseEntity<AiQaResponse> response =
                    restTemplate.postForEntity(aiBaseUrl + "/ai/qa", entity, AiQaResponse.class);
            ai = response.getBody();
        } catch (RestClientResponseException e) {
            byte[] bytes = e.getResponseBodyAsByteArray();
            String detail = (bytes != null && bytes.length > 0) ? new String(bytes, StandardCharsets.UTF_8) : null;
            String msg = (detail == null || detail.isBlank())
                    ? ("FastAPI error: " + e.getStatusCode())
                    : detail;
            throw new ApiException(HttpStatus.BAD_GATEWAY, msg);
        } catch (RestClientException e) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }

        String answer = ai != null && ai.answer() != null ? ai.answer() : "";
        answer = sensitiveWordFilterService.mask(answer);
        JsonNode sources = ai != null && ai.sources() != null ? ai.sources() : objectMapper.createArrayNode();
        JsonNode knowledgePath =
                ai != null && ai.knowledge_path() != null ? ai.knowledge_path() : objectMapper.createArrayNode();

        String sid = (sessionId != null && !sessionId.isBlank()) ? sessionId : java.util.UUID.randomUUID().toString();

        QaRecord record = new QaRecord();
        record.setUserId(userId);
        record.setSessionId(sid);
        record.setQuestion(maskedQuestion);
        record.setAnswer(answer);
        record.setSources(toJsonString(sources));
        record.setKnowledgePath(toJsonString(knowledgePath));
        record.setCreateTime(LocalDateTime.now());
        qaRecordMapper.insert(record);

        return new QaResult(
                record.getRecordId(),
                sid,
                record.getQuestion(),
                record.getAnswer(),
                sources,
                knowledgePath,
                record.getCreateTime());
    }

    public SseEmitter askStream(Long userId, String question, String mode, String sessionId, List<Map<String, String>> history) {
        SseEmitter emitter = new SseEmitter(600_000L);
        String maskedQuestion = sensitiveWordFilterService.mask(question);
        String safeMode = normalizeMode(mode);
        String sid = (sessionId != null && !sessionId.isBlank()) ? sessionId : java.util.UUID.randomUUID().toString();

        new Thread(() -> {
            StringBuilder answerBuf = new StringBuilder();
            final JsonNode[] capturedSources = {objectMapper.createArrayNode()};
            final JsonNode[] capturedKnowledgePath = {objectMapper.createArrayNode()};
            try {
                Map<String, Object> payload = new HashMap<>();
                payload.put("question", maskedQuestion);
                payload.put("mode", safeMode);
                payload.put("sessionId", sid);
                if (history != null && !history.isEmpty()) {
                    payload.put("history", history);
                }
                String json = toJsonString(payload);

                HttpHeaders headers = new HttpHeaders();
                headers.setContentType(MediaType.APPLICATION_JSON);
                HttpEntity<String> entity = new HttpEntity<>(json, headers);

                restTemplate.execute(
                        aiBaseUrl + "/ai/qa/stream",
                        HttpMethod.POST,
                        request -> {
                            request.getHeaders().setContentType(MediaType.APPLICATION_JSON);
                            request.getBody().write(json.getBytes(StandardCharsets.UTF_8));
                        },
                        (ResponseExtractor<Void>) response -> {
                            try (BufferedReader reader = new BufferedReader(new InputStreamReader(response.getBody(), StandardCharsets.UTF_8))) {
                                String line;
                                while ((line = reader.readLine()) != null) {
                                    if (line.startsWith("data: ")) {
                                        String sseData = line.substring(6);
                                        try {
                                            emitter.send(SseEmitter.event().data(sseData, MediaType.APPLICATION_JSON));
                                        } catch (java.io.IOException clientGone) {
                                            // Browser closed the connection — stop forwarding
                                            break;
                                        }
                                        // Extract token + capture sources on done
                                        try {
                                            JsonNode node = objectMapper.readTree(sseData);
                                            if (node.has("token")) {
                                                answerBuf.append(node.get("token").asText());
                                            }
                                            if (node.has("done") && node.get("done").asBoolean()) {
                                                if (node.has("sources") && !node.get("sources").isNull()) {
                                                    capturedSources[0] = node.get("sources");
                                                }
                                                if (node.has("knowledge_path") && !node.get("knowledge_path").isNull()) {
                                                    capturedKnowledgePath[0] = node.get("knowledge_path");
                                                }
                                            }
                                        } catch (Exception ignore) {}
                                    }
                                }
                            }
                            return null;
                        });

                // Save record after streaming completes
                String answer = answerBuf.toString().trim();
                if (!answer.isEmpty()) {
                    QaRecord record = new QaRecord();
                    record.setUserId(userId);
                    record.setSessionId(sid);
                    record.setQuestion(maskedQuestion);
                    record.setAnswer(answer);
                    record.setSources(toJsonString(capturedSources[0]));
                    record.setKnowledgePath(toJsonString(capturedKnowledgePath[0]));
                    record.setCreateTime(LocalDateTime.now());
                    qaRecordMapper.insert(record);
                }
                emitter.complete();
            } catch (RestClientException e) {
                try {
                    emitter.send(SseEmitter.event().data("{\"error\":\"FastAPI unreachable\"}", MediaType.APPLICATION_JSON));
                } catch (Exception ignore) {}
                emitter.complete();
            } catch (Exception e) {
                emitter.completeWithError(e);
            }
        }).start();

        return emitter;
    }

    public SseEmitter chatStream(Long userId, String message, String sessionId) {
        SseEmitter emitter = new SseEmitter(600_000L);
        String masked = sensitiveWordFilterService.mask(message);
        String sid = (sessionId != null && !sessionId.isBlank()) ? sessionId : java.util.UUID.randomUUID().toString();

        new Thread(() -> {
            try {
                Map<String, Object> payload = new HashMap<>();
                payload.put("session_id", sid);
                payload.put("message", masked);
                String json = toJsonString(payload);

                restTemplate.execute(aiBaseUrl + "/ai/chat/stream", HttpMethod.POST,
                        req -> { req.getHeaders().setContentType(MediaType.APPLICATION_JSON);
                                 req.getBody().write(json.getBytes(StandardCharsets.UTF_8)); },
                        (ResponseExtractor<Void>) resp -> {
                            try (BufferedReader r = new BufferedReader(
                                    new InputStreamReader(resp.getBody(), StandardCharsets.UTF_8))) {
                                String line;
                                while ((line = r.readLine()) != null) {
                                    if (line.startsWith("data: ")) {
                                        try { emitter.send(SseEmitter.event()
                                                .data(line.substring(6), MediaType.APPLICATION_JSON));
                                        } catch (java.io.IOException e) { break; }
                                    }
                                }
                            }
                            return null;
                        });
                emitter.complete();
            } catch (Exception e) {
                emitter.completeWithError(e);
            }
        }).start();
        return emitter;
    }

    public JsonNode debug(String question) {
        String maskedQuestion = sensitiveWordFilterService.mask(question);
        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("question", maskedQuestion);
            String json = toJsonString(payload);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(List.of(MediaType.APPLICATION_JSON));
            HttpEntity<String> entity = new HttpEntity<>(json, headers);
            ResponseEntity<JsonNode> response =
                    restTemplate.postForEntity(aiBaseUrl + "/ai/qa/debug", entity, JsonNode.class);
            JsonNode body = response.getBody();
            return body != null ? body : objectMapper.createObjectNode();
        } catch (RestClientResponseException e) {
            byte[] bytes = e.getResponseBodyAsByteArray();
            String detail = (bytes != null && bytes.length > 0) ? new String(bytes, StandardCharsets.UTF_8) : null;
            String msg = (detail == null || detail.isBlank())
                    ? ("FastAPI error: " + e.getStatusCode())
                    : detail;
            throw new ApiException(HttpStatus.BAD_GATEWAY, msg);
        } catch (RestClientException e) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }
    }

    public List<QaResult> getSession(Long userId, String sessionId) {
        List<QaRecord> records = qaRecordMapper.listByUserIdAndSession(userId, sessionId);
        return records.stream()
                .map(r -> new QaResult(
                        r.getRecordId(),
                        r.getSessionId(),
                        r.getQuestion(),
                        r.getAnswer(),
                        parseJson(r.getSources()),
                        parseJson(r.getKnowledgePath()),
                        r.getCreateTime()))
                .toList();
    }

    public List<QaResult> history(Long userId, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 100));
        List<QaRecord> records = qaRecordMapper.listByUserId(userId, safeLimit);
        return records.stream()
                .map(r -> new QaResult(
                        r.getRecordId(),
                        r.getSessionId(),
                        r.getQuestion(),
                        r.getAnswer(),
                        parseJson(r.getSources()),
                        parseJson(r.getKnowledgePath()),
                        r.getCreateTime()))
                .toList();
    }

    public List<SessionGroup> listSessions(Long userId, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 100));
        List<QaRecord> all = qaRecordMapper.listByUserId(userId, safeLimit);

        Map<String, List<QaRecord>> grouped = all.stream()
                .filter(r -> r.getSessionId() != null && !r.getSessionId().isBlank())
                .collect(java.util.stream.Collectors.groupingBy(
                        QaRecord::getSessionId,
                        java.util.LinkedHashMap::new,
                        java.util.stream.Collectors.toList()));

        return grouped.values().stream()
                .map(recs -> {
                    QaRecord first = recs.get(recs.size() - 1); // oldest (sorted ASC after reversal below)
                    QaRecord last = recs.get(0); // newest

                    List<QaRecord> chronological = new java.util.ArrayList<>(recs);
                    java.util.Collections.reverse(chronological);

                    List<QaResult> results = chronological.stream()
                            .map(r -> new QaResult(
                                    r.getRecordId(),
                                    r.getSessionId(),
                                    r.getQuestion(),
                                    r.getAnswer(),
                                    parseJson(r.getSources()),
                                    parseJson(r.getKnowledgePath()),
                                    r.getCreateTime()))
                            .toList();

                    return new SessionGroup(
                            first.getSessionId(),
                            first.getQuestion(),
                            results.size(),
                            first.getCreateTime(),
                            last.getCreateTime(),
                            results);
                })
                .toList();
    }

    public void deleteSession(Long userId, String sessionId) {
        qaRecordMapper.deleteByUserIdAndSession(userId, sessionId);
    }

    public void deleteAllSessions(Long userId) {
        qaRecordMapper.deleteAllByUserId(userId);
    }

    private String toJsonString(JsonNode node) {
        try {
            return objectMapper.writeValueAsString(node);
        } catch (JsonProcessingException e) {
            return "[]";
        }
    }

    private QaRecord saveRecord(Long userId, String question, String answer, JsonNode sources, JsonNode knowledgePath) {
        QaRecord record = new QaRecord();
        record.setUserId(userId);
        record.setQuestion(question);
        record.setAnswer(answer);
        record.setSources(toJsonString(sources));
        record.setKnowledgePath(toJsonString(knowledgePath));
        record.setCreateTime(LocalDateTime.now());
        qaRecordMapper.insert(record);
        return record;
    }

    private String toJsonString(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            return "{}";
        }
    }

    private JsonNode parseJson(String json) {
        if (json == null || json.isBlank()) {
            return objectMapper.createArrayNode();
        }
        try {
            return objectMapper.readTree(json);
        } catch (JsonProcessingException e) {
            return objectMapper.createArrayNode();
        }
    }

    private String normalizeMode(String mode) {
        if (mode == null || mode.isBlank()) {
            return "direct";
        }
        return switch (mode.trim()) {
            case "direct", "guide", "plan" -> mode.trim();
            case "general", "compare" -> "direct";
            case "story" -> "guide";
            case "route" -> "plan";
            default -> "direct";
        };
    }
}
