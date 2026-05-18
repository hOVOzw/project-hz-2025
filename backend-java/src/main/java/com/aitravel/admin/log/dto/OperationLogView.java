package com.aitravel.admin.log.dto;

import java.time.LocalDateTime;

public record OperationLogView(
        Long logId, Long adminId, String module, String action, String targetId, String detail, LocalDateTime createTime) {
}
