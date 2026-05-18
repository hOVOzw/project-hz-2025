package com.aitravel.admin.dashboard;

import com.aitravel.admin.dashboard.dto.AdminDashboardOverview;
import com.aitravel.admin.doc.dto.KbDocumentView;
import com.aitravel.admin.log.OperationLogService;
import com.aitravel.domain.KbDocument;
import com.aitravel.domain.KbDocumentStatus;
import com.aitravel.mapper.FeedbackMapper;
import com.aitravel.mapper.KbDocumentMapper;
import com.aitravel.mapper.SensitiveWordMapper;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class AdminDashboardService {
    private final KbDocumentMapper kbDocumentMapper;
    private final FeedbackMapper feedbackMapper;
    private final SensitiveWordMapper sensitiveWordMapper;
    private final OperationLogService operationLogService;

    public AdminDashboardService(
            KbDocumentMapper kbDocumentMapper,
            FeedbackMapper feedbackMapper,
            SensitiveWordMapper sensitiveWordMapper,
            OperationLogService operationLogService) {
        this.kbDocumentMapper = kbDocumentMapper;
        this.feedbackMapper = feedbackMapper;
        this.sensitiveWordMapper = sensitiveWordMapper;
        this.operationLogService = operationLogService;
    }

    public AdminDashboardOverview overview() {
        int docTotal = kbDocumentMapper.countAll();
        int processingDocs = kbDocumentMapper.countByStatus(KbDocumentStatus.PROCESSING);
        int indexedDocs = kbDocumentMapper.countByStatus(KbDocumentStatus.INDEXED);
        int graphBuiltDocs = kbDocumentMapper.countByStatus(KbDocumentStatus.GRAPH_BUILT);
        int failedDocs = kbDocumentMapper.countByStatus(KbDocumentStatus.FAILED)
                + kbDocumentMapper.countByStatus(KbDocumentStatus.GRAPH_FAILED);
        int pendingFeedback = feedbackMapper.countByStatus(0);
        int sensitiveTotal = sensitiveWordMapper.countAll();
        int sensitiveEnabled = sensitiveWordMapper.countEnabled();

        return new AdminDashboardOverview(
                docTotal,
                processingDocs,
                indexedDocs,
                graphBuiltDocs,
                failedDocs,
                pendingFeedback,
                sensitiveTotal,
                sensitiveEnabled,
                AdminDashboardActionPlanner.plan(
                        docTotal, processingDocs, indexedDocs, failedDocs, pendingFeedback, false),
                recentDocs(),
                operationLogService.list(8));
    }

    private List<KbDocumentView> recentDocs() {
        return kbDocumentMapper.list(8).stream().map(this::toView).toList();
    }

    private KbDocumentView toView(KbDocument doc) {
        return new KbDocumentView(
                doc.getDocId(),
                doc.getAdminId(),
                doc.getTitle(),
                doc.getFilePath(),
                doc.getUploadTime(),
                doc.getStatus(),
                doc.getErrorMessage());
    }
}
