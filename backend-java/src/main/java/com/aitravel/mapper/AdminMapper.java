package com.aitravel.mapper;

import com.aitravel.domain.Admin;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface AdminMapper {
    Admin findByUsername(@Param("username") String username);

    Admin findById(@Param("adminId") Long adminId);

    long countAll();

    int insert(Admin admin);

    int updateLastLoginTime(@Param("adminId") Long adminId);

    int updatePassword(@Param("adminId") Long adminId, @Param("password") String password);

    List<Admin> listAll(@Param("limit") int limit);

    int deleteById(@Param("adminId") Long adminId);
}
