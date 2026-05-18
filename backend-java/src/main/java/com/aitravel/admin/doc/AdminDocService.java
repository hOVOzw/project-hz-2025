package com.aitravel.admin.doc;

import com.aitravel.admin.doc.dto.BatchDeleteItem;
import com.aitravel.admin.doc.dto.BatchDeleteResponse;
import com.aitravel.admin.doc.dto.BatchUploadItem;
import com.aitravel.admin.doc.dto.BatchUploadResponse;
import com.aitravel.admin.doc.dto.IngestResponse;
import com.aitravel.admin.doc.dto.KbDocumentView;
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
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;

@Service
public class AdminDocService {
    private static final DateTimeFormatter DATE = DateTimeFormatter.BASIC_ISO_DATE;
    private static final Map<String, String> SUPPORTED_DOCUMENT_EXTENSIONS = Map.ofEntries(
            Map.entry(".pdf", ".pdf"),
            Map.entry(".md", ".md"),
            Map.entry(".markdown", ".markdown"),
            Map.entry(".txt", ".txt"),
            Map.entry(".csv", ".csv"),
            Map.entry(".tsv", ".tsv"),
            Map.entry(".json", ".json"),
            Map.entry(".jsonl", ".jsonl"),
            Map.entry(".html", ".html"),
            Map.entry(".htm", ".htm"),
            Map.entry(".docx", ".docx"),
            Map.entry(".xlsx", ".xlsx"));

    private final StorageProperties storageProperties;
    private final KbDocumentMapper kbDocumentMapper;
    private final String aiBaseUrl;
    private final RestTemplate restTemplate;
    private final ObjectMapper objectMapper;
    private final TaskExecutor documentIngestExecutor;

    public AdminDocService(
            StorageProperties storageProperties,
            KbDocumentMapper kbDocumentMapper,
            AiClientProperties aiClientProperties,
            ObjectMapper objectMapper,
            @Qualifier("documentIngestExecutor") TaskExecutor documentIngestExecutor) {
        this.storageProperties = storageProperties;
        this.kbDocumentMapper = kbDocumentMapper;
        this.aiBaseUrl = aiClientProperties.getBaseUrl();
        this.restTemplate = AiHttpClients.restTemplate(aiClientProperties);
        this.objectMapper = objectMapper;
        this.documentIngestExecutor = documentIngestExecutor;
    }

    public UploadResult uploadDocument(Long adminId, MultipartFile file, String title) {
        String extension = validateSupportedDocument(file);

        String finalTitle = (title == null || title.isBlank()) ? safeName(file.getOriginalFilename()) : title.trim();
        String datePart = LocalDate.now().format(DATE);
        String fileName = UUID.randomUUID() + extension;
        String relativePath = Path.of(storageProperties.getUploadDir(), datePart, fileName).toString().replace("\\", "/");

        Path projectRoot = Path.of(storageProperties.getProjectRoot()).toAbsolutePath().normalize();
        Path absolutePath = projectRoot.resolve(relativePath).normalize();
        try {
            Files.createDirectories(absolutePath.getParent());
            file.transferTo(absolutePath);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "file save failed");
        }

        KbDocument doc = new KbDocument();
        doc.setAdminId(adminId);
        doc.setTitle(finalTitle);
        doc.setFilePath(relativePath);
        doc.setContent(null);
        doc.setUploadTime(LocalDateTime.now());
        doc.setStatus(KbDocumentStatus.PROCESSING);
        doc.setErrorMessage(null);
        kbDocumentMapper.insert(doc);

        documentIngestExecutor.execute(() -> ingestDocument(doc.getDocId()));
        return new UploadResult(toView(doc), null);
    }

    public BatchUploadResponse uploadBatch(Long adminId, MultipartFile[] files, String titlePrefix) {
        if (files == null || files.length == 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "files are required");
        }
        List<BatchUploadItem> items = new ArrayList<>();
        int success = 0;
        for (MultipartFile file : files) {
            String fileName = file != null ? file.getOriginalFilename() : "";
            try {
                String title = batchTitle(titlePrefix, fileName);
                UploadResult result = uploadDocument(adminId, file, title);
                items.add(new BatchUploadItem(fileName, true, result.document(), result.ingest(), null));
                success++;
            } catch (ApiException e) {
                items.add(new BatchUploadItem(fileName, false, null, null, e.getMessage()));
            } catch (RuntimeException e) {
                items.add(new BatchUploadItem(fileName, false, null, null, "upload failed"));
            }
        }
        return new BatchUploadResponse(files.length, success, files.length - success, items);
    }

    public List<KbDocumentView> list(int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 200));
        return kbDocumentMapper.list(safeLimit).stream().map(this::toView).toList();
    }

    public JsonNode indexStats() {
        try {
            ResponseEntity<JsonNode> response = restTemplate.getForEntity(aiBaseUrl + "/ai/index/stats", JsonNode.class);
            JsonNode body = response.getBody();
            return body != null ? body : objectMapper.createObjectNode();
        } catch (RestClientException e) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }
    }

    public UploadResult rebuild(Long docId) {
        KbDocument doc = requireDocument(docId);
        kbDocumentMapper.updateStatus(docId, KbDocumentStatus.PROCESSING, null);
        doc.setStatus(KbDocumentStatus.PROCESSING);
        doc.setErrorMessage(null);

        IngestResponse ingest = callIngest(doc);
        if (ingest == null || !"ok".equalsIgnoreCase(ingest.status())) {
            kbDocumentMapper.updateStatus(
                    docId, KbDocumentStatus.FAILED, ingest != null ? ingest.message() : "ingest failed");
            throw new ApiException(HttpStatus.BAD_GATEWAY, "ingest failed");
        }

        kbDocumentMapper.updateStatus(docId, KbDocumentStatus.INDEXED, null);
        doc.setStatus(KbDocumentStatus.INDEXED);
        return new UploadResult(toView(doc), ingest);
    }

    private void ingestDocument(Long docId) {
        KbDocument doc = kbDocumentMapper.findById(docId);
        if (doc == null) {
            return;
        }
        try {
            IngestResponse ingest = callIngest(doc);
            if (ingest == null || !"ok".equalsIgnoreCase(ingest.status())) {
                kbDocumentMapper.updateStatus(
                        docId, KbDocumentStatus.FAILED, ingest != null ? ingest.message() : "ingest failed");
                return;
            }
            kbDocumentMapper.updateStatus(docId, KbDocumentStatus.INDEXED, null);
        } catch (ApiException e) {
            // callIngest already writes the detailed failure reason.
        } catch (RuntimeException e) {
            kbDocumentMapper.updateStatus(docId, KbDocumentStatus.FAILED, "ingest failed");
        }
    }

    public Map<String, Object> delete(Long docId) {
        KbDocument doc = requireDocument(docId);
        JsonNode indexResult = deleteIndex(docId);
        JsonNode graphResult = deleteGraph(docId);
        kbDocumentMapper.deleteById(docId);
        boolean fileDeleted = deleteLocalFile(doc.getFilePath());
        return Map.of(
                "status", "ok",
                "doc_id", docId,
                "index", indexResult,
                "graph", graphResult,
                "file_deleted", fileDeleted);
    }

    public BatchDeleteResponse deleteBatch(List<Long> docIds) {
        if (docIds == null || docIds.isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "docIds are required");
        }

        List<BatchDeleteItem> items = new ArrayList<>();
        int success = 0;
        for (Long docId : docIds.stream().distinct().toList()) {
            try {
                delete(docId);
                items.add(new BatchDeleteItem(docId, true, null));
                success++;
            } catch (ApiException e) {
                items.add(new BatchDeleteItem(docId, false, e.getMessage()));
            } catch (RuntimeException e) {
                items.add(new BatchDeleteItem(docId, false, "delete failed"));
            }
        }
        return new BatchDeleteResponse(items.size(), success, items.size() - success, items);
    }

    private KbDocument requireDocument(Long docId) {
        KbDocument doc = kbDocumentMapper.findById(docId);
        if (doc == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "document not found");
        }
        return doc;
    }

    private IngestResponse callIngest(KbDocument doc) {
        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("doc_id", doc.getDocId());
            payload.put("file_path", doc.getFilePath());
            String json = toJson(payload);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(List.of(MediaType.APPLICATION_JSON));
            HttpEntity<String> entity = new HttpEntity<>(json, headers);

            ResponseEntity<IngestResponse> response =
                    restTemplate.postForEntity(aiBaseUrl + "/ai/ingest", entity, IngestResponse.class);
            return response.getBody();
        } catch (RestClientResponseException e) {
            byte[] bytes = e.getResponseBodyAsByteArray();
            String detail = (bytes != null && bytes.length > 0) ? new String(bytes, StandardCharsets.UTF_8) : null;
            String msg = (detail == null || detail.isBlank())
                    ? ("FastAPI error: " + e.getStatusCode() + " (empty body)")
                    : detail;
            kbDocumentMapper.updateStatus(doc.getDocId(), KbDocumentStatus.FAILED, msg);
            throw new ApiException(HttpStatus.BAD_GATEWAY, "ingest failed: " + msg);
        } catch (RestClientException e) {
            kbDocumentMapper.updateStatus(doc.getDocId(), KbDocumentStatus.FAILED, "FastAPI unreachable");
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }
    }

    private JsonNode deleteIndex(Long docId) {
        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("doc_id", docId);
            String json = toJson(payload);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(List.of(MediaType.APPLICATION_JSON));
            HttpEntity<String> entity = new HttpEntity<>(json, headers);
            ResponseEntity<JsonNode> response =
                    restTemplate.postForEntity(aiBaseUrl + "/ai/index/delete", entity, JsonNode.class);
            JsonNode body = response.getBody();
            return body != null ? body : objectMapper.createObjectNode();
        } catch (RestClientException e) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "FastAPI unreachable");
        }
    }

    private JsonNode deleteGraph(Long docId) {
        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("doc_id", docId);
            String json = toJson(payload);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(List.of(MediaType.APPLICATION_JSON));
            HttpEntity<String> entity = new HttpEntity<>(json, headers);
            ResponseEntity<JsonNode> response =
                    restTemplate.postForEntity(aiBaseUrl + "/ai/graph/delete", entity, JsonNode.class);
            JsonNode body = response.getBody();
            return body != null ? body : objectMapper.createObjectNode();
        } catch (RestClientException e) {
            // Graph deletion is best-effort; don't fail the whole delete
            return objectMapper.createObjectNode().put("status", "skipped").put("reason", "FastAPI unreachable");
        }
    }

    private boolean deleteLocalFile(String filePath) {
        if (filePath == null || filePath.isBlank()) {
            return false;
        }
        Path projectRoot = Path.of(storageProperties.getProjectRoot()).toAbsolutePath().normalize();
        Path target = projectRoot.resolve(filePath).normalize();
        if (!target.startsWith(projectRoot)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid file path");
        }
        try {
            return Files.deleteIfExists(target);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "file delete failed");
        }
    }

    private KbDocumentView toView(KbDocument doc) {
        return new KbDocumentView(
                doc.getDocId(),
                doc.getAdminId(),
                doc.getTitle(),
                doc.getFilePath(),
                doc.getUploadTime(),
                doc.getStatus(),
                doc.getErrorMessage());
    }

    private String validateSupportedDocument(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "file is required");
        }
        String name = file.getOriginalFilename();
        if (name == null) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "file name is required");
        }
        String lower = name.toLowerCase();
        int dot = lower.lastIndexOf('.');
        if (dot > -1) {
            String extension = lower.substring(dot);
            String supported = SUPPORTED_DOCUMENT_EXTENSIONS.get(extension);
            if (supported != null) return supported;
        }
        throw new ApiException(
                HttpStatus.BAD_REQUEST,
                "supported file types: pdf, markdown, txt, csv, tsv, json, jsonl, html, docx, xlsx");
    }

    private String safeName(String name) {
        if (!StringUtils.hasText(name)) return "document";
        String trimmed = name.trim();
        int dot = trimmed.lastIndexOf('.');
        if (dot > 0) trimmed = trimmed.substring(0, dot);
        trimmed = trimmed.replaceAll("[\\\\/:*?\"<>|]+", "_");
        return trimmed.isBlank() ? "document" : trimmed;
    }

    private String batchTitle(String titlePrefix, String fileName) {
        String name = safeName(fileName);
        if (titlePrefix == null || titlePrefix.isBlank()) {
            return name;
        }
        return titlePrefix.trim() + "-" + name;
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            // should never happen for a simple map
            return "{}";
        }
    }

    public record UploadResult(KbDocumentView document, IngestResponse ingest) {
    }
}
