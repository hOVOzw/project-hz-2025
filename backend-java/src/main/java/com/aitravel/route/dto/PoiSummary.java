package com.aitravel.route.dto;

public class PoiSummary {
    private String id;
    private String name;
    private String address;
    private String rating;
    private String tagText;
    private String photoUrl;
    private Integer sortOrder;
    private String estimatedTime;

    public PoiSummary(String id, String name, String address, String rating,
                      String tagText, String photoUrl, Integer sortOrder, String estimatedTime) {
        this.id = id;
        this.name = name;
        this.address = address;
        this.rating = rating;
        this.tagText = tagText;
        this.photoUrl = photoUrl;
        this.sortOrder = sortOrder;
        this.estimatedTime = estimatedTime;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getAddress() { return address; }
    public String getRating() { return rating; }
    public String getTagText() { return tagText; }
    public String getPhotoUrl() { return photoUrl; }
    public Integer getSortOrder() { return sortOrder; }
    public String getEstimatedTime() { return estimatedTime; }
}
