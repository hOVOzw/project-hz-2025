package com.aitravel.admin.doc.dto;

import java.util.List;

public record BatchUploadResponse(int total, int success, int failed, List<BatchUploadItem> items) {
}

