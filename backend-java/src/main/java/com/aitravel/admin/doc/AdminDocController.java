package com.aitravel.admin.doc;

import com.aitravel.admin.doc.dto.BatchDeleteRequest;
import com.aitravel.admin.doc.dto.BatchDeleteResponse;
import com.aitravel.admin.doc.dto.BatchUploadResponse;
import com.aitravel.admin.doc.dto.KbDocumentView;
import com.aitravel.admin.doc.dto.UploadResponse;
import com.aitravel.common.ApiException;
import com.aitravel.security.AuthPrincipal;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/admin/doc")
public class AdminDocController {
    private final AdminDocService service;

    public AdminDocController(AdminDocService service) {
        this.service = service;
    }

    @PostMapping("/upload")
    public UploadResponse upload(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "title", required = false) String title,
            Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        var result = service.uploadDocument(principal.id(), file, title);
        return new UploadResponse(result.document(), result.ingest());
    }

    @PostMapping("/upload/batch")
    public BatchUploadResponse uploadBatch(
            @RequestParam("files") MultipartFile[] files,
            @RequestParam(value = "titlePrefix", required = false) String titlePrefix,
            Authentication authentication) {
        AuthPrincipal principal = requireAdmin(authentication);
        return service.uploadBatch(principal.id(), files, titlePrefix);
    }

    @GetMapping("/list")
    public List<KbDocumentView> list(
            @RequestParam(name = "limit", defaultValue = "20") int limit, Authentication authentication) {
        requireAdmin(authentication);
        return service.list(limit);
    }

    @GetMapping("/index/stats")
    public JsonNode indexStats(Authentication authentication) {
        requireAdmin(authentication);
        return service.indexStats();
    }

    @PostMapping("/{docId}/rebuild")
    public UploadResponse rebuild(@PathVariable("docId") Long docId, Authentication authentication) {
        requireAdmin(authentication);
        var result = service.rebuild(docId);
        return new UploadResponse(result.document(), result.ingest());
    }

    @DeleteMapping("/{docId}")
    public Map<String, Object> delete(@PathVariable("docId") Long docId, Authentication authentication) {
        requireAdmin(authentication);
        return service.delete(docId);
    }

    @PostMapping("/delete/batch")
    public BatchDeleteResponse deleteBatch(
            @RequestBody BatchDeleteRequest request, Authentication authentication) {
        requireAdmin(authentication);
        return service.deleteBatch(request.docIds());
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
