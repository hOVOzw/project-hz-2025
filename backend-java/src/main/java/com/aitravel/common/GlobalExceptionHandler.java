package com.aitravel.common;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.multipart.MultipartException;

@RestControllerAdvice
public class GlobalExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<ApiError> handleApiException(ApiException e) {
        log.warn("ApiException: status={}, message={}", e.getStatus(), e.getMessage());
        return ResponseEntity.status(e.getStatus()).body(ApiError.of(e.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException e) {
        String message = "Invalid request";
        if (e.getBindingResult().getFieldError() != null) {
            message = e.getBindingResult().getFieldError().getDefaultMessage();
        }
        return ResponseEntity.badRequest().body(ApiError.of(message));
    }

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ApiError> handleDataAccess(DataAccessException e) {
        log.error("Database error", e);
        String detail = null;
        if (e.getMostSpecificCause() != null && e.getMostSpecificCause().getMessage() != null) {
            detail = e.getMostSpecificCause().getMessage();
        } else if (e.getMessage() != null) {
            detail = e.getMessage();
        }
        if (detail != null) {
            detail = detail.replaceAll("\\s+", " ").trim();
            if (detail.length() > 240) {
                detail = detail.substring(0, 240) + "...";
            }
            return ResponseEntity.internalServerError().body(ApiError.of("Database error: " + detail));
        }
        return ResponseEntity.internalServerError().body(ApiError.of("Database error"));
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<ApiError> handleMaxUploadSize(MaxUploadSizeExceededException e) {
        return ResponseEntity.status(413).body(ApiError.of("File too large"));
    }

    @ExceptionHandler(MultipartException.class)
    public ResponseEntity<ApiError> handleMultipart(MultipartException e) {
        String msg = e.getMessage() != null ? e.getMessage().toLowerCase() : "";
        if (msg.contains("exceeds") || msg.contains("size")) {
            return ResponseEntity.status(413).body(ApiError.of("File too large"));
        }
        log.error("Multipart error", e);
        return ResponseEntity.badRequest().body(ApiError.of("Invalid multipart request"));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiError> handleUnexpected(Exception e) {
        log.error("Unhandled error", e);
        return ResponseEntity.internalServerError().body(ApiError.of("Internal error"));
    }
}
