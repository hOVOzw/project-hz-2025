package com.aitravel.mapper;

import com.aitravel.domain.User;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface UserMapper {
    User findByEmail(@Param("email") String email);

    User findById(@Param("userId") Long userId);

    int insert(User user);

    int updateLastLoginTime(@Param("userId") Long userId);

    List<User> findAll(@Param("limit") int limit);

    int updateFrozenStatus(@Param("userId") Long userId, @Param("isFrozen") Integer isFrozen);

    int updateDeletedStatus(@Param("userId") Long userId, @Param("isDeleted") Integer isDeleted);

    List<User> search(@Param("keyword") String keyword, @Param("offset") int offset, @Param("limit") int limit);

    int countByKeyword(@Param("keyword") String keyword);

    int countNewToday();

    List<User> findRecent(@Param("limit") int limit);

    int updateUser(@Param("userId") Long userId, @Param("username") String username, @Param("email") String email);

    int updatePassword(@Param("userId") Long userId, @Param("password") String password);

    int updateAvatar(@Param("userId") Long userId, @Param("avatarUrl") String avatarUrl);

    int hardDelete(@Param("userId") Long userId);
}

