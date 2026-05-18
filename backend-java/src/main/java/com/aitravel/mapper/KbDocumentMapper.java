package com.aitravel.mapper;

import com.aitravel.domain.KbDocument;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface KbDocumentMapper {
    int insert(KbDocument doc);

    int updateStatus(
            @Param("docId") Long docId, @Param("status") int status, @Param("errorMessage") String errorMessage);

    KbDocument findById(@Param("docId") Long docId);

    List<KbDocument> list(@Param("limit") int limit);

    int countAll();

    int countByStatus(@Param("status") int status);

    int deleteById(@Param("docId") Long docId);
}
