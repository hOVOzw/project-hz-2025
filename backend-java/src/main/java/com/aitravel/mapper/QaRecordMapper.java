package com.aitravel.mapper;

import com.aitravel.domain.QaRecord;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface QaRecordMapper {
    int insert(QaRecord record);

    List<QaRecord> listByUserId(@Param("userId") Long userId, @Param("limit") int limit);

    List<QaRecord> listByUserIdAndSession(@Param("userId") Long userId, @Param("sessionId") String sessionId);

    int deleteByUserIdAndSession(@Param("userId") Long userId, @Param("sessionId") String sessionId);

    int deleteAllByUserId(@Param("userId") Long userId);
}

