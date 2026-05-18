package com.aitravel.security;

import com.aitravel.domain.User;
import com.aitravel.mapper.UserMapper;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class JwtAuthenticationFilter extends OncePerRequestFilter {
    private final JwtTokenService tokenService;
    private final UserMapper userMapper;

    public JwtAuthenticationFilter(JwtTokenService tokenService, UserMapper userMapper) {
        this.tokenService = tokenService;
        this.userMapper = userMapper;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
            throws ServletException, IOException {
        String auth = request.getHeader(HttpHeaders.AUTHORIZATION);
        if (auth != null && auth.startsWith("Bearer ")) {
            String token = auth.substring("Bearer ".length()).trim();
            try {
                Claims claims = tokenService.parseClaims(token);
                String role = String.valueOf(claims.get("role"));
                String sub = claims.getSubject();
                Long id = parseId(sub);
                if (id != null && role != null) {
                    // Check frozen status for regular users (not admins)
                    if ("user".equals(role)) {
                        User user = userMapper.findById(id);
                        if (user != null && user.getIsFrozen() != null && user.getIsFrozen() == 1) {
                            response.setStatus(HttpStatus.FORBIDDEN.value());
                            response.setContentType("application/json;charset=UTF-8");
                            response.getWriter().write("{\"status\":403,\"error\":\"Forbidden\",\"message\":\"Account is frozen\"}");
                            return;
                        }
                    }
                    var authorities = List.of(new SimpleGrantedAuthority("ROLE_" + role.toUpperCase()));
                    var principal = new AuthPrincipal(id, role);
                    var authentication = new UsernamePasswordAuthenticationToken(principal, token, authorities);
                    SecurityContextHolder.getContext().setAuthentication(authentication);
                }
            } catch (JwtException ignored) {
                // invalid token -> treat as unauthenticated
            }
        }
        filterChain.doFilter(request, response);
    }

    private Long parseId(String sub) {
        if (sub == null) return null;
        int idx = sub.indexOf(':');
        if (idx < 0 || idx == sub.length() - 1) return null;
        try {
            return Long.parseLong(sub.substring(idx + 1));
        } catch (NumberFormatException e) {
            return null;
        }
    }
}

