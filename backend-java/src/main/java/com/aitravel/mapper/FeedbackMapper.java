package com.aitravel.mapper;

import com.aitravel.domain.Feedback;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface FeedbackMapper {
    int insert(Feedback feedback);

    List<Feedback> listByUserId(@Param("userId") Long userId, @Param("limit") int limit);

    List<Feedback> listForAdmin(@Param("status") Integer status, @Param("limit") int limit);

    int countByStatus(@Param("status") Integer status);

    Feedback findById(@Param("feedbackId") Long feedbackId);

    int process(
            @Param("feedbackId") Long feedbackId,
            @Param("status") Integer status,
            @Param("replyContent") String replyContent,
            @Param("processAdminId") Long processAdminId);

    int updateSatisfaction(@Param("feedbackId") Long feedbackId, @Param("userId") Long userId, @Param("satisfaction") Integer satisfaction);

    int countByStatusAndType(@Param("status") Integer status, @Param("feedbackType") String feedbackType);
}
