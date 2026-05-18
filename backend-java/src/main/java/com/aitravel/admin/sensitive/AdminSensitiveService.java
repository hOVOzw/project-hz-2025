package com.aitravel.admin.sensitive;

import com.aitravel.admin.log.OperationLogService;
import com.aitravel.admin.sensitive.dto.SensitiveWordView;
import com.aitravel.common.ApiException;
import com.aitravel.domain.SensitiveWord;
import com.aitravel.mapper.SensitiveWordMapper;
import com.aitravel.safety.SensitiveWordFilterService;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

@Service
public class AdminSensitiveService {
    private final SensitiveWordMapper sensitiveWordMapper;
    private final OperationLogService operationLogService;
    private final SensitiveWordFilterService filterService;

    public AdminSensitiveService(SensitiveWordMapper sensitiveWordMapper,
                                  OperationLogService operationLogService,
                                  SensitiveWordFilterService filterService) {
        this.sensitiveWordMapper = sensitiveWordMapper;
        this.operationLogService = operationLogService;
        this.filterService = filterService;
    }

    public List<SensitiveWordView> list(int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 500));
        return sensitiveWordMapper.list(safeLimit).stream().map(this::toView).toList();
    }

    public SensitiveWordView add(Long adminId, String word, String replaceWord) {
        String cleanWord = normalizeWord(word);
        SensitiveWord exists = sensitiveWordMapper.findByWord(cleanWord);
        if (exists != null) {
            throw new ApiException(HttpStatus.CONFLICT, "word already exists");
        }

        SensitiveWord entity = new SensitiveWord();
        entity.setWord(cleanWord);
        entity.setReplaceWord(normalizeReplaceWord(replaceWord));
        entity.setIsEnabled(1);
        sensitiveWordMapper.insert(entity);
        filterService.invalidateCache();
        operationLogService.record(adminId, "sensitive_word", "add", String.valueOf(entity.getWordId()), cleanWord);
        return toView(entity);
    }

    public SensitiveWordView update(Long adminId, Long wordId, String word, String replaceWord, boolean enabled) {
        SensitiveWord exists = sensitiveWordMapper.findById(wordId);
        if (exists == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "word not found");
        }

        String cleanWord = normalizeWord(word);
        SensitiveWord duplicate = sensitiveWordMapper.findByWord(cleanWord);
        if (duplicate != null && !duplicate.getWordId().equals(wordId)) {
            throw new ApiException(HttpStatus.CONFLICT, "word already exists");
        }

        exists.setWord(cleanWord);
        exists.setReplaceWord(normalizeReplaceWord(replaceWord));
        exists.setIsEnabled(enabled ? 1 : 0);
        sensitiveWordMapper.update(exists);
        filterService.invalidateCache();
        SensitiveWord updated = sensitiveWordMapper.findById(wordId);
        if (updated == null) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "word update failed");
        }
        operationLogService.record(
                adminId,
                "sensitive_word",
                "update",
                String.valueOf(wordId),
                "enabled=" + updated.getIsEnabled());
        return toView(updated);
    }

    public void delete(Long adminId, Long wordId) {
        SensitiveWord exists = sensitiveWordMapper.findById(wordId);
        if (exists == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "word not found");
        }
        sensitiveWordMapper.deleteById(wordId);
        filterService.invalidateCache();
        operationLogService.record(adminId, "sensitive_word", "delete", String.valueOf(wordId), exists.getWord());
    }

    private String normalizeWord(String word) {
        if (!StringUtils.hasText(word)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "word is required");
        }
        return word.trim();
    }

    private String normalizeReplaceWord(String replaceWord) {
        if (!StringUtils.hasText(replaceWord)) {
            return "***";
        }
        return replaceWord.trim();
    }

    private SensitiveWordView toView(SensitiveWord word) {
        return new SensitiveWordView(
                word.getWordId(),
                word.getWord(),
                word.getReplaceWord(),
                word.getIsEnabled(),
                word.getCreateTime(),
                word.getUpdateTime());
    }
}
