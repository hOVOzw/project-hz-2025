package com.aitravel.admin.dashboard;

import java.util.List;

public class AdminDashboardActionPlannerTest {
    public static void main(String[] args) {
        plansFailedDocsBeforeGraphBuildAndFeedback();
        plansEmptyKnowledgeBaseAction();
    }

    private static void plansFailedDocsBeforeGraphBuildAndFeedback() {
        List<AdminDashboardAction> actions =
                AdminDashboardActionPlanner.plan(6, 1, 2, 1, 3, false);

        assertEquals(4, actions.size(), "action count");
        assertEquals("failedDocs", actions.get(0).key(), "first action key");
        assertEquals("Review failed documents: 1", actions.get(0).title(), "failed docs title");
        assertEquals("graphReady", actions.get(1).key(), "second action key");
        assertEquals("Build graphs for indexed documents: 2", actions.get(1).title(), "graph action title");
        assertEquals("processingDocs", actions.get(2).key(), "third action key");
        assertEquals("pendingFeedback", actions.get(3).key(), "fourth action key");
    }

    private static void plansEmptyKnowledgeBaseAction() {
        List<AdminDashboardAction> actions =
                AdminDashboardActionPlanner.plan(0, 0, 0, 0, 0, false);

        assertEquals(1, actions.size(), "action count");
        assertEquals("emptyKnowledgeBase", actions.get(0).key(), "empty action key");
        assertEquals("/admin/docs", actions.get(0).path(), "empty action path");
    }

    private static void assertEquals(Object expected, Object actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label + ": expected <" + expected + "> but was <" + actual + ">");
        }
    }
}
