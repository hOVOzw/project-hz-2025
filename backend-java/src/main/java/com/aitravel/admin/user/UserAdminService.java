package com.aitravel.admin.user;

import com.aitravel.admin.user.dto.UserAdminView;
import com.aitravel.common.ApiException;
import com.aitravel.domain.OperationLog;
import com.aitravel.domain.User;
import com.aitravel.mapper.OperationLogMapper;
import com.aitravel.mapper.UserMapper;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Service
public class UserAdminService {
    private final UserMapper userMapper;
    private final OperationLogMapper operationLogMapper;
    private final PasswordEncoder passwordEncoder;

    public UserAdminService(UserMapper userMapper, OperationLogMapper operationLogMapper, PasswordEncoder passwordEncoder) {
        this.userMapper = userMapper;
        this.operationLogMapper = operationLogMapper;
        this.passwordEncoder = passwordEncoder;
    }

    public List<UserAdminView> list(int limit) {
        int safeLimit = Math.min(Math.max(limit, 1), 200);
        List<User> users = userMapper.findAll(safeLimit);
        return users.stream().map(this::toView).collect(Collectors.toList());
    }

    public Map<String, Object> search(String keyword, int page, int size) {
        String kw = keyword == null ? "" : keyword.trim();
        int limit = Math.min(Math.max(size, 5), 100);
        int offset = Math.max(page - 1, 0) * limit;
        List<UserAdminView> rows = userMapper.search(kw, offset, limit)
                .stream().map(this::toView).collect(Collectors.toList());
        int total = userMapper.countByKeyword(kw);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("rows", rows);
        result.put("total", total);
        result.put("page", page);
        result.put("size", limit);
        return result;
    }

    public Map<String, Object> stats() {
        int total = userMapper.countByKeyword("");
        int today = userMapper.countNewToday();
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("totalUsers", total);
        result.put("newToday", today);
        return result;
    }

    public List<UserAdminView> recent(int limit) {
        return userMapper.findRecent(Math.min(limit, 10))
                .stream().map(this::toView).collect(Collectors.toList());
    }

    public UserAdminView freezeUser(Long adminId, Long userId, Integer isFrozen) {
        User user = userMapper.findById(userId);
        if (user == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        }
        if (isFrozen != 0 && isFrozen != 1) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "isFrozen must be 0 or 1");
        }

        userMapper.updateFrozenStatus(userId, isFrozen);

        OperationLog log = new OperationLog();
        log.setAdminId(adminId);
        log.setModule("user");
        log.setAction("freeze");
        log.setTargetId(String.valueOf(userId));
        log.setDetail("isFrozen=" + isFrozen);
        log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);

        User updated = userMapper.findById(userId);
        return toView(updated);
    }

    public UserAdminView deleteUser(Long adminId, Long userId) {
        User user = userMapper.findById(userId);
        if (user == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        }

        userMapper.hardDelete(userId);

        OperationLog log = new OperationLog();
        log.setAdminId(adminId);
        log.setModule("user");
        log.setAction("delete");
        log.setTargetId(String.valueOf(userId));
        log.setDetail("soft delete user");
        log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);

        User updated = userMapper.findById(userId);
        return toView(updated);
    }

    private UserAdminView toView(User user) {
        return new UserAdminView(
                user.getUserId(), user.getUsername(), user.getEmail(), user.getAvatarUrl(),
                user.getRegistrationTime(), user.getLastLoginTime(),
                user.getIsFrozen(), user.getIsDeleted()
        );
    }

    public UserAdminView createUser(Long adminId, String username, String email, String password) {
        if (username == null || username.isBlank() || email == null || email.isBlank() || password == null || password.isBlank())
            throw new ApiException(HttpStatus.BAD_REQUEST, "username, email and password are required");
        User existing = userMapper.findByEmail(email.trim());
        if (existing != null) throw new ApiException(HttpStatus.CONFLICT, "email already exists");

        User user = new User();
        user.setUsername(username.trim());
        user.setEmail(email.trim());
        user.setPassword(passwordEncoder.encode(password.trim()));
        userMapper.insert(user);

        OperationLog log = new OperationLog();
        log.setAdminId(adminId); log.setModule("user"); log.setAction("create");
        log.setTargetId(String.valueOf(user.getUserId())); log.setDetail("created user " + email);
        log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);

        return toView(userMapper.findById(user.getUserId()));
    }

    public UserAdminView updateUser(Long adminId, Long userId, String username, String email) {
        User user = userMapper.findById(userId);
        if (user == null) throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        if (email != null && !email.isBlank()) {
            User conflict = userMapper.findByEmail(email.trim());
            if (conflict != null && !conflict.getUserId().equals(userId))
                throw new ApiException(HttpStatus.CONFLICT, "email already used by another user");
        }
        userMapper.updateUser(userId,
                username != null && !username.isBlank() ? username.trim() : user.getUsername(),
                email != null && !email.isBlank() ? email.trim() : user.getEmail());

        OperationLog log = new OperationLog();
        log.setAdminId(adminId); log.setModule("user"); log.setAction("update");
        log.setTargetId(String.valueOf(userId)); log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);

        return toView(userMapper.findById(userId));
    }

    public void resetPassword(Long adminId, Long userId, String password) {
        User user = userMapper.findById(userId);
        if (user == null) throw new ApiException(HttpStatus.NOT_FOUND, "user not found");
        if (password == null || password.isBlank())
            throw new ApiException(HttpStatus.BAD_REQUEST, "password is required");
        userMapper.updatePassword(userId, passwordEncoder.encode(password));

        OperationLog log = new OperationLog();
        log.setAdminId(adminId); log.setModule("user"); log.setAction("resetPassword");
        log.setTargetId(String.valueOf(userId)); log.setCreateTime(LocalDateTime.now());
        operationLogMapper.insert(log);
    }
}
