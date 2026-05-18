package com.aitravel.route.dto;

import java.util.List;

public class RouteListView {
    private Integer id;
    private String title;
    private String subtitle;
    private String coverPhoto;
    private Integer poiCount;
    private Double estimatedHours;
    private String areaName;
    private List<PoiSummary> pois;

    public RouteListView(Integer id, String title, String subtitle, String coverPhoto,
                         Integer poiCount, Double estimatedHours, String areaName,
                         List<PoiSummary> pois) {
        this.id = id;
        this.title = title;
        this.subtitle = subtitle;
        this.coverPhoto = coverPhoto;
        this.poiCount = poiCount;
        this.estimatedHours = estimatedHours;
        this.areaName = areaName;
        this.pois = pois;
    }

    public Integer getId() { return id; }
    public String getTitle() { return title; }
    public String getSubtitle() { return subtitle; }
    public String getCoverPhoto() { return coverPhoto; }
    public Integer getPoiCount() { return poiCount; }
    public Double getEstimatedHours() { return estimatedHours; }
    public String getAreaName() { return areaName; }
    public List<PoiSummary> getPois() { return pois; }
}
