package com.aitravel.admin.dashboard;

import java.util.ArrayList;
import java.util.List;

public final class AdminDashboardActionPlanner {
    private AdminDashboardActionPlanner() {
    }

    public static List<AdminDashboardAction> plan(
            int docTotal,
            int processingDocs,
            int indexedDocs,
            int failedDocs,
            int pendingFeedback,
            boolean serviceIssue) {
        int safeDocTotal = Math.max(0, docTotal);
        int safeProcessingDocs = Math.max(0, processingDocs);
        int safeIndexedDocs = Math.max(0, indexedDocs);
        int safeFailedDocs = Math.max(0, failedDocs);
        int safePendingFeedback = Math.max(0, pendingFeedback);

        List<AdminDashboardAction> actions = new ArrayList<>();
        if (serviceIssue) {
            actions.add(new AdminDashboardAction(
                    "serviceIssue",
                    "Check service status",
                    "Backend or AI service may be unavailable. Check health before processing the knowledge base.",
                    "/health",
                    "danger"));
        }
        if (safeFailedDocs > 0) {
            actions.add(new AdminDashboardAction(
                    "failedDocs",
                    "Review failed documents: " + safeFailedDocs,
                    "Inspect failure reasons, then rebuild indexes or upload replacement files.",
                    "/admin/docs",
                    "danger"));
        }
        if (safeIndexedDocs > 0) {
            actions.add(new AdminDashboardAction(
                    "graphReady",
                    "Build graphs for indexed documents: " + safeIndexedDocs,
                    "These documents are indexed and ready for entity-relation extraction.",
                    "/admin/docs",
                    "primary"));
        }
        if (safeProcessingDocs > 0) {
            actions.add(new AdminDashboardAction(
                    "processingDocs",
                    "Wait for indexing jobs: " + safeProcessingDocs,
                    "Indexing is still running. Refresh later to continue.",
                    "/admin/docs",
                    "warning"));
        }
        if (safePendingFeedback > 0) {
            actions.add(new AdminDashboardAction(
                    "pendingFeedback",
                    "Process pending feedback: " + safePendingFeedback,
                    "Reply to pending feedback and close resolved items.",
                    "/admin/feedback",
                    "warning"));
        }
        if (safeDocTotal == 0) {
            actions.add(new AdminDashboardAction(
                    "emptyKnowledgeBase",
                    "Upload the first knowledge-base documents",
                    "The knowledge base is empty. Upload documents to start parsing, indexing, and graph building.",
                    "/admin/docs",
                    "info"));
        }
        return List.copyOf(actions);
    }
}
