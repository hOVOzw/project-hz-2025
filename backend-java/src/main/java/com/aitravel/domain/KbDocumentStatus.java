package com.aitravel.domain;

public final class KbDocumentStatus {
    public static final int PROCESSING = 0;
    public static final int INDEXED = 1;
    public static final int GRAPH_BUILT = 2;
    public static final int FAILED = 3;
    public static final int GRAPH_FAILED = 4;

    private KbDocumentStatus() {
    }
}
