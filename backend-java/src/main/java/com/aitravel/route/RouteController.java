package com.aitravel.route;

import com.aitravel.route.dto.RouteListView;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RouteController {
    private final RouteService service;

    public RouteController(RouteService service) {
        this.service = service;
    }

    @GetMapping("/api/routes")
    public List<RouteListView> list() {
        return service.listAll();
    }

    @GetMapping("/api/routes/{id}")
    public RouteListView get(@PathVariable Integer id) {
        return service.getById(id);
    }
}
