package com.aitravel.admin.sensitive.dto;

import java.time.LocalDateTime;

public record SensitiveWordView(
        Long wordId, String word, String replaceWord, Integer isEnabled, LocalDateTime createTime, LocalDateTime updateTime) {
}
