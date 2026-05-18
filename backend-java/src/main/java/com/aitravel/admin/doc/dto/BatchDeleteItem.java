package com.aitravel.admin.doc.dto;

public record BatchDeleteItem(Long docId, boolean success, String error) {
}
