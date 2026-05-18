package com.aitravel.domain;

public class ThemeRoutePoi {
    private Integer id;
    private Integer routeId;
    private String poiId;
    private Integer sortOrder;
    private String estimatedTime;

    public Integer getId() { return id; }
    public void setId(Integer id) { this.id = id; }
    public Integer getRouteId() { return routeId; }
    public void setRouteId(Integer routeId) { this.routeId = routeId; }
    public String getPoiId() { return poiId; }
    public void setPoiId(String poiId) { this.poiId = poiId; }
    public Integer getSortOrder() { return sortOrder; }
    public void setSortOrder(Integer sortOrder) { this.sortOrder = sortOrder; }
    public String getEstimatedTime() { return estimatedTime; }
    public void setEstimatedTime(String estimatedTime) { this.estimatedTime = estimatedTime; }
}
