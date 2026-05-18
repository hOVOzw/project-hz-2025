package com.aitravel.safety;

import com.aitravel.domain.SensitiveWord;
import com.aitravel.mapper.SensitiveWordMapper;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

@Service
public class SensitiveWordFilterService {
    private final SensitiveWordMapper sensitiveWordMapper;

    // Simple cache: TTL 60s, invalidated on CRUD
    private volatile List<SensitiveWord> cachedWords;
    private volatile long cachedAt;

    public SensitiveWordFilterService(SensitiveWordMapper sensitiveWordMapper) {
        this.sensitiveWordMapper = sensitiveWordMapper;
    }

    public String mask(String text) {
        if (!StringUtils.hasText(text)) {
            return text;
        }
        List<SensitiveWord> words = getEnabledWords();
        if (words.isEmpty()) {
            return text;
        }
        String masked = text;
        for (SensitiveWord word : words) {
            if (!StringUtils.hasText(word.getWord())) {
                continue;
            }
            String replacement = StringUtils.hasText(word.getReplaceWord())
                    ? word.getReplaceWord() : "***";
            // Word-boundary regex to avoid substring false positives
            String regex = "\\b" + Pattern.quote(word.getWord()) + "\\b";
            masked = masked.replaceAll(regex, replacement);
        }
        return masked;
    }

    private List<SensitiveWord> getEnabledWords() {
        long now = System.currentTimeMillis();
        if (cachedWords != null && (now - cachedAt) < 60_000) {
            return cachedWords;
        }
        cachedWords = sensitiveWordMapper.listEnabled();
        cachedAt = now;
        return cachedWords;
    }

    /** Invalidate cache — called by AdminSensitiveService on add/update/delete. */
    public void invalidateCache() {
        cachedWords = null;
        cachedAt = 0;
    }
}
