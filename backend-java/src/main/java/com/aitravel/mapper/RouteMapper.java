package com.aitravel.mapper;

import com.aitravel.domain.ThemeRoute;
import com.aitravel.domain.ThemeRoutePoi;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface RouteMapper {
    List<ThemeRoute> listAll();
    ThemeRoute findById(@Param("id") Integer id);
    List<ThemeRoutePoi> listPoisByRouteId(@Param("routeId") Integer routeId);
}
