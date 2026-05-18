package com.aitravel.admin.doc.dto;

import java.util.List;

public record BatchDeleteRequest(List<Long> docIds) {
}
