package com.aitravel.feedback;

import com.aitravel.admin.log.OperationLogService;
import com.aitravel.common.ApiException;
import com.aitravel.domain.Feedback;
import com.aitravel.feedback.dto.FeedbackView;
import com.aitravel.mapper.FeedbackMapper;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Service
public class FeedbackService {
    private final FeedbackMapper feedbackMapper;
    private final OperationLogService operationLogService;

    public FeedbackService(FeedbackMapper feedbackMapper, OperationLogService operationLogService) {
        this.feedbackMapper = feedbackMapper;
        this.operationLogService = operationLogService;
    }

    public FeedbackView submit(Long userId, String content, String feedbackType, String contact) {
        Feedback feedback = new Feedback();
        feedback.setUserId(userId);
        feedback.setContent(content.trim());
        feedback.setFeedbackType(feedbackType != null && !feedbackType.isBlank() ? feedbackType : "bug");
        feedback.setContact(contact != null && !contact.isBlank() ? contact.trim() : null);
        feedback.setStatus(0);
        feedback.setReplyContent(null);
        feedback.setCreateTime(LocalDateTime.now());
        feedback.setProcessTime(null);
        feedback.setProcessAdminId(null);
        feedbackMapper.insert(feedback);
        return toView(feedback);
    }

    public List<FeedbackView> myList(Long userId, int limit) {
        return feedbackMapper.listByUserId(userId, Math.min(limit, 100)).stream().map(this::toView).toList();
    }

    public List<FeedbackView> adminList(Integer status, int limit) {
        return feedbackMapper.listForAdmin(status, Math.min(limit, 200)).stream().map(this::toView).toList();
    }

    public FeedbackView process(Long feedbackId, Integer status, String replyContent, Long processAdminId) {
        if (status == null || (status != 1 && status != 2))
            throw new ApiException(HttpStatus.BAD_REQUEST, "status must be 1 or 2");
        Feedback exists = feedbackMapper.findById(feedbackId);
        if (exists == null) throw new ApiException(HttpStatus.NOT_FOUND, "feedback not found");
        feedbackMapper.process(feedbackId, status, replyContent.trim(), processAdminId);
        operationLogService.record(processAdminId, "feedback", "process", String.valueOf(feedbackId), "status=" + status);
        return toView(feedbackMapper.findById(feedbackId));
    }

    public void rate(Long userId, Long feedbackId, Integer satisfaction) {
        if (satisfaction == null || (satisfaction != 0 && satisfaction != 1))
            throw new ApiException(HttpStatus.BAD_REQUEST, "satisfaction must be 0 or 1");
        Feedback fb = feedbackMapper.findById(feedbackId);
        if (fb == null || !fb.getUserId().equals(userId))
            throw new ApiException(HttpStatus.NOT_FOUND, "feedback not found");
        if (fb.getStatus() != 2)
            throw new ApiException(HttpStatus.BAD_REQUEST, "can only rate processed feedback");
        feedbackMapper.updateSatisfaction(feedbackId, userId, satisfaction);
    }

    public Map<String, Object> stats(Long userId) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("total", feedbackMapper.listByUserId(userId, 200).size());
        result.put("resolved", (int) feedbackMapper.listByUserId(userId, 200).stream().filter(f -> f.getStatus() == 2).count());
        result.put("processing", (int) feedbackMapper.listByUserId(userId, 200).stream().filter(f -> f.getStatus() == 1).count());
        return result;
    }

    private FeedbackView toView(Feedback f) {
        return new FeedbackView(
                f.getFeedbackId(), f.getUserId(), f.getContent(), f.getStatus(), f.getReplyContent(),
                f.getCreateTime(), f.getProcessTime(), f.getProcessAdminId(),
                f.getFeedbackType(), f.getContact(), f.getSatisfaction());
    }
}
