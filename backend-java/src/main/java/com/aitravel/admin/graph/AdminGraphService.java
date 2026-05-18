package com.aitravel.admin.graph;

import com.aitravel.admin.graph.dto.GraphBuildResponse;
import com.aitravel.admin.graph.dto.GraphQueryResponse;
import com.aitravel.common.ApiException;
import com.aitravel.config.AiHttpClients;
import com.aitravel.config.AiClientProperties;
import com.aitravel.config.StorageProperties;
import com.aitravel.domain.KbDocument;
import com.aitravel.domain.KbDocumentStatus;
import com.aitravel.mapper.KbDocumentMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;

@Service
public class AdminGraphService {
    private static final DateTimeFormatter DATE = DateTimeFormatter.BASIC_ISO_DATE;
    private static final Set<String> SUPPORTED_GRAPH_EXTENSIONS = Set.of(
            ".pdf", ".md", ".markdown", ".txt", ".csv", ".tsv", ".json", ".jsonl", ".html", ".htm", ".docx", ".xlsx");

    private final StorageProperties storageProperties;
    private final KbDocumentMapper kbDocumentMapper;
    private final String aiBaseUrl;
    private final RestTemplate restTemplate;
    private final ObjectMapper objectMapper;

    public AdminGraphService(
            StorageProperties storageProperties,
            KbDocumentMapper kbDocumentMapper,
            AiClientProperties aiClientProperties,
            ObjectMapper objectMapper) {
        this.storageProperties = storageProperties;
        this.kbDocumentMapper = kbDocumentMapper;
        this.aiBaseUrl = aiClientProperties.getBaseUrl();
        this.restTemplate = AiHttpClients.restTemplate(aiClientProperties);
        this.objectMapper = objectMapper;
    }

    public GraphBuildResponse build(Long docId) {
        KbDocument doc = kbDocumentMapper.findById(docId);
        if (doc == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "document not found");
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("doc_id", docId);
        try {
            GraphBuildResponse response =
                    postJson("/ai/graph/build", payload, GraphBuildResponse.class, "graph build");
            if ("ok".equalsIgnoreCase(response.status())) {
                kbDocumentMapper.updateStatus(docId, KbDocumentStatus.GRAPH_BUILT, null);
            } else {
                kbDocumentMapper.updateStatus(
                        docId,
                        KbDocumentStatus.GRAPH_FAILED,
                        response.message() != null ? response.message() : "graph build failed");
            }
            return response;
        } catch (ApiException e) {
            kbDocumentMapper.updateStatus(docId, KbDocumentStatus.GRAPH_FAILED, e.getMessage());
            throw e;
        }
    }

    public GraphBuildResponse uploadBuild(MultipartFile file, boolean force) {
        String extension = validateSupportedGraphFile(file);
        String datePart = LocalDate.now().format(DATE);
        String fileName = UUID.randomUUID() + extension;
        String relativePath = Path.of("data", "graph_uploads", datePart, fileName).toString().replace("\\", "/");

        Path projectRoot = Path.of(storageProperties.getProjectRoot()).toAbsolutePath().normalize();
        Path absolutePath = projectRoot.resolve(relativePath).normalize();
        if (!absolutePath.startsWith(projectRoot)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid file path");
        }
        try {
            Files.createDirectories(absolutePath.getParent());
            file.transferTo(absolutePath);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "file save failed");
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("file_path", relativePath);
        payload.put("force", force);
        return postJson("/ai/graph/build/file", payload, GraphBuildResponse.class, "graph file build");
    }

    public JsonNode sources() {
        return postJson("/ai/graph/sources", Map.of(), JsonNode.class, "graph sources");
    }

    public GraphQueryResponse query(String query) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("query", query);
        return postJson("/ai/graph/query", payload, GraphQueryResponse.class, "graph query");
    }

    public GraphQueryResponse expand(String entityId, String entityType) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("entity_id", entityId);
        payload.put("entity_type", entityType);
        return postJson("/ai/graph/expand", payload, GraphQueryResponse.class, "graph expand");
    }

    private <T> T postJson(String path, Object payload, Class<T> responseType, String actionName) {
        String json = toJson(payload);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        HttpEntity<String> entity = new HttpEntity<>(json, headers);

        try {
            ResponseEntity<T> response = restTemplate.postForEntity(aiBaseUrl + path, entity, responseType);
            if (response.getBody() == null) {
                throw new ApiException(HttpStatus.BAD_GATEWAY, actionName + " failed: empty response");
            }
            return response.getBody();
        } catch (RestClientResponseException e) {
            String detail = readBody(e);
            String message = detail == null || detail.isBlank()
                    ? ("FastAPI error: " + e.getStatusCode())
                    : detail;
            throw new ApiException(HttpStatus.BAD_GATEWAY, actionName + " failed: " + message);
        } catch (RestClientException e) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            return "{}";
        }
    }

    private String readBody(RestClientResponseException e) {
        byte[] bytes = e.getResponseBodyAsByteArray();
        if (bytes == null || bytes.length == 0) {
            return null;
        }
        return new String(bytes, StandardCharsets.UTF_8);
    }

    private String validateSupportedGraphFile(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "file is required");
        }
        String name = file.getOriginalFilename();
        if (!StringUtils.hasText(name)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "file name is required");
        }
        String lower = name.toLowerCase();
        int dot = lower.lastIndexOf('.');
        if (dot > -1) {
            String extension = lower.substring(dot);
            if (SUPPORTED_GRAPH_EXTENSIONS.contains(extension)) {
                return extension;
            }
        }
        throw new ApiException(
                HttpStatus.BAD_REQUEST,
                "supported file types: pdf, markdown, txt, csv, tsv, json, jsonl, html, docx, xlsx");
    }
}
