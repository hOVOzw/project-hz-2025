-- AI 文旅导览系统 MVP
-- MySQL 8.0 schema (可复现)
-- 使用方式（示例）：
--   mysql -u root -p < sql/schema.sql

CREATE DATABASE IF NOT EXISTS ai_travel_mvp
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE ai_travel_mvp;

-- 用户表（邮箱作为登录账号）
CREATE TABLE IF NOT EXISTS `user` (
  `user_id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(50) NOT NULL,
  `password` VARCHAR(255) NOT NULL,
  `email` VARCHAR(100) NOT NULL,
  `avatar_url` VARCHAR(500) NULL,
  `registration_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_login_time` DATETIME NULL,
  `is_frozen` TINYINT NOT NULL DEFAULT 0,
  `is_deleted` TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_user_email` (`email`),
  KEY `idx_user_registration_time` (`registration_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 管理员表
CREATE TABLE IF NOT EXISTS `admin` (
  `admin_id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(50) NOT NULL,
  `password` VARCHAR(255) NOT NULL,
  `role` TINYINT NOT NULL DEFAULT 1,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_login_time` DATETIME NULL,
  PRIMARY KEY (`admin_id`),
  UNIQUE KEY `uk_admin_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 问答记录表（session_id 用于按会话分组）
CREATE TABLE IF NOT EXISTS `qa_record` (
  `record_id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `session_id` VARCHAR(36) NOT NULL,
  `question` TEXT NOT NULL,
  `answer` TEXT NOT NULL,
  `sources` JSON NULL,
  `knowledge_path` JSON NULL,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`record_id`),
  KEY `idx_qa_record_user_time` (`user_id`, `create_time`),
  KEY `idx_qa_record_session` (`user_id`, `session_id`, `create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 知识库文档表（PDF 上传与处理）
CREATE TABLE IF NOT EXISTS `kb_document` (
  `doc_id` INT NOT NULL AUTO_INCREMENT,
  `admin_id` INT NOT NULL,
  `title` VARCHAR(255) NOT NULL,
  `file_path` VARCHAR(500) NOT NULL,
  `content` LONGTEXT NULL,
  `upload_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` TINYINT NOT NULL DEFAULT 0,
  `error_message` TEXT NULL,
  PRIMARY KEY (`doc_id`),
  KEY `idx_kb_doc_admin_time` (`admin_id`, `upload_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- user feedback
CREATE TABLE IF NOT EXISTS `feedback` (
  `feedback_id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `content` TEXT NOT NULL,
  `status` TINYINT NOT NULL DEFAULT 0,
  `reply_content` TEXT NULL,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `process_time` DATETIME NULL,
  `process_admin_id` INT NULL,
  PRIMARY KEY (`feedback_id`),
  KEY `idx_feedback_user_time` (`user_id`, `create_time`),
  KEY `idx_feedback_status_time` (`status`, `create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- sensitive words
CREATE TABLE IF NOT EXISTS `sensitive_word` (
  `word_id` INT NOT NULL AUTO_INCREMENT,
  `word` VARCHAR(100) NOT NULL,
  `replace_word` VARCHAR(100) NOT NULL DEFAULT '***',
  `is_enabled` TINYINT NOT NULL DEFAULT 1,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`word_id`),
  UNIQUE KEY `uk_sensitive_word_word` (`word`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- admin operation logs
CREATE TABLE IF NOT EXISTS `operation_log` (
  `log_id` INT NOT NULL AUTO_INCREMENT,
  `admin_id` INT NOT NULL,
  `module` VARCHAR(50) NOT NULL,
  `action` VARCHAR(50) NOT NULL,
  `target_id` VARCHAR(100) NULL,
  `detail` TEXT NULL,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`log_id`),
  KEY `idx_operation_log_admin_time` (`admin_id`, `create_time`),
  KEY `idx_operation_log_module_time` (`module`, `create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
