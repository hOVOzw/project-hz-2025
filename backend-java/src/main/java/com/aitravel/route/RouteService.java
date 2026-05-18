package com.aitravel.route;

import com.aitravel.common.ApiException;
import com.aitravel.domain.ThemeRoute;
import com.aitravel.domain.ThemeRoutePoi;
import com.aitravel.mapper.RouteMapper;
import com.aitravel.route.dto.PoiSummary;
import com.aitravel.route.dto.RouteListView;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class RouteService {
    private final RouteMapper routeMapper;
    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public RouteService(RouteMapper routeMapper, JdbcTemplate jdbc) {
        this.routeMapper = routeMapper;
        this.jdbc = jdbc;
    }

    public List<RouteListView> listAll() {
        List<ThemeRoute> routes = routeMapper.listAll();
        List<RouteListView> result = new ArrayList<>();
        for (ThemeRoute route : routes) {
            List<ThemeRoutePoi> routePois = routeMapper.listPoisByRouteId(route.getId());
            List<PoiSummary> pois = new ArrayList<>();
            for (ThemeRoutePoi rp : routePois) {
                Map<String, Object> poiData = fetchPoi(rp.getPoiId());
                if (poiData == null) continue;
                pois.add(toPoiSummary(rp, poiData));
            }
            String coverPhoto = resolveCoverPhoto(route.getCoverPoiId(), pois);
            result.add(new RouteListView(
                route.getId(), route.getTitle(), route.getSubtitle(), coverPhoto,
                route.getPoiCount(), route.getEstimatedHours(), route.getAreaName(), pois
            ));
        }
        return result;
    }

    public RouteListView getById(Integer id) {
        ThemeRoute route = routeMapper.findById(id);
        if (route == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "route not found");
        }
        List<ThemeRoutePoi> routePois = routeMapper.listPoisByRouteId(id);
        List<PoiSummary> pois = new ArrayList<>();
        for (ThemeRoutePoi rp : routePois) {
            Map<String, Object> poiData = fetchPoi(rp.getPoiId());
            if (poiData == null) continue;
            pois.add(toPoiSummary(rp, poiData));
        }
        String coverPhoto = resolveCoverPhoto(route.getCoverPoiId(), pois);
        return new RouteListView(
            route.getId(), route.getTitle(), route.getSubtitle(), coverPhoto,
            route.getPoiCount(), route.getEstimatedHours(), route.getAreaName(), pois
        );
    }

    private Map<String, Object> fetchPoi(String poiId) {
        List<Map<String, Object>> rows = jdbc.queryForList(
            "SELECT poi_id, name, address, rating, tag_text, photos_json FROM tourism_poi WHERE poi_id = ?",
            poiId
        );
        return rows.isEmpty() ? null : rows.get(0);
    }

    private PoiSummary toPoiSummary(ThemeRoutePoi rp, Map<String, Object> poiData) {
        String photoUrl = firstPhoto(stringVal(poiData.get("photos_json")));
        return new PoiSummary(
            stringVal(poiData.get("poi_id")),
            stringVal(poiData.get("name")),
            stringVal(poiData.get("address")),
            stringVal(poiData.get("rating")),
            stringVal(poiData.get("tag_text")),
            photoUrl,
            rp.getSortOrder(),
            rp.getEstimatedTime()
        );
    }

    private String resolveCoverPhoto(String coverPoiId, List<PoiSummary> pois) {
        for (PoiSummary p : pois) {
            if (p.getId().equals(coverPoiId) && p.getPhotoUrl() != null && !p.getPhotoUrl().isEmpty()) {
                return p.getPhotoUrl();
            }
        }
        for (PoiSummary p : pois) {
            if (p.getPhotoUrl() != null && !p.getPhotoUrl().isEmpty()) {
                return p.getPhotoUrl();
            }
        }
        return "";
    }

    private String firstPhoto(String photosJson) {
        if (photosJson == null || photosJson.isEmpty()) return "";
        try {
            List<Map<String, Object>> photos = objectMapper.readValue(
                photosJson, new TypeReference<List<Map<String, Object>>>() {}
            );
            if (photos != null && !photos.isEmpty()) {
                Object url = photos.get(0).get("url");
                return url != null ? url.toString() : "";
            }
        } catch (JsonProcessingException e) {
            // ignore malformed JSON
        }
        return "";
    }

    private String stringVal(Object obj) {
        return obj == null ? "" : obj.toString();
    }
}
