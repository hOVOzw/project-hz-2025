package com.aitravel.admin.doc.dto;

import java.util.List;

public record BatchDeleteResponse(int total, int success, int failed, List<BatchDeleteItem> items) {
}
