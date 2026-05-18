package com.aitravel.mapper;

import com.aitravel.domain.OperationLog;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface OperationLogMapper {
    int insert(OperationLog log);

    List<OperationLog> list(@Param("limit") int limit);

    List<OperationLog> search(@Param("module") String module, @Param("offset") int offset, @Param("size") int size);

    int count(@Param("module") String module);
}
