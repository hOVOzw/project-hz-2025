package com.aitravel.admin.dashboard.dto;

import com.aitravel.admin.dashboard.AdminDashboardAction;
import com.aitravel.admin.doc.dto.KbDocumentView;
import com.aitravel.admin.log.dto.OperationLogView;
import java.util.List;

public record AdminDashboardOverview(
        int docTotal,
        int processingDocs,
        int indexedDocs,
        int graphBuiltDocs,
        int failedDocs,
        int pendingFeedback,
        int sensitiveTotal,
        int sensitiveEnabled,
        List<AdminDashboardAction> actions,
        List<KbDocumentView> recentDocs,
        List<OperationLogView> recentLogs) {
}
