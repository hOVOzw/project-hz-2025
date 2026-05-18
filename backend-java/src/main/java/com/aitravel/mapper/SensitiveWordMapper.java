package com.aitravel.mapper;

import com.aitravel.domain.SensitiveWord;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface SensitiveWordMapper {
    int insert(SensitiveWord word);

    int update(SensitiveWord word);

    int deleteById(@Param("wordId") Long wordId);

    SensitiveWord findById(@Param("wordId") Long wordId);

    SensitiveWord findByWord(@Param("word") String word);

    List<SensitiveWord> list(@Param("limit") int limit);

    List<SensitiveWord> listEnabled();

    int countAll();

    int countEnabled();
}
