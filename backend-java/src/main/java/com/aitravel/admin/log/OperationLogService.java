package com.aitravel.admin.log;

import com.aitravel.admin.log.dto.OperationLogView;
import com.aitravel.domain.OperationLog;
import com.aitravel.mapper.OperationLogMapper;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OperationLogService {
    private final OperationLogMapper operationLogMapper;

    public OperationLogService(OperationLogMapper operationLogMapper) {
        this.operationLogMapper = operationLogMapper;
    }

    public void record(Long adminId, String module, String action, String targetId, String detail) {
        OperationLog log = new OperationLog();
        log.setAdminId(adminId);
        log.setModule(trim(module, 50));
        log.setAction(trim(action, 50));
        log.setTargetId(trim(targetId, 100));
        log.setDetail(trim(detail, 4000));
        log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);
    }

    public List<OperationLogView> list(int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 200));
        return operationLogMapper.list(safeLimit).stream().map(this::toView).toList();
    }

    public Map<String, Object> search(String module, int page, int size) {
        int limit = Math.max(5, Math.min(size, 100));
        int offset = Math.max(page - 1, 0) * limit;
        List<OperationLogView> rows = operationLogMapper.search(
                module != null && !module.isBlank() ? module : null, offset, limit)
                .stream().map(this::toView).toList();
        int total = operationLogMapper.count(module != null && !module.isBlank() ? module : null);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("rows", rows);
        result.put("total", total);
        return result;
    }

    private OperationLogView toView(OperationLog log) {
        return new OperationLogView(
                log.getLogId(),
                log.getAdminId(),
                log.getModule(),
                log.getAction(),
                log.getTargetId(),
                log.getDetail(),
                log.getCreateTime());
    }

    private String trim(String value, int maxLen) {
        if (value == null) {
            return null;
        }
        String normalized = value.trim();
        if (normalized.length() <= maxLen) {
            return normalized;
        }
        return normalized.substring(0, maxLen);
    }
}
