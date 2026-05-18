-- AI 文旅导览系统 MVP
-- 可复现初始化数据（不写入明文密码）
-- 使用方式（示例）：
--   mysql -u root -p ai_travel_mvp < sql/seed.sql

USE ai_travel_mvp;

-- 说明：
-- - 本项目不在 SQL 中写死管理员/用户明文密码。
-- - 管理员建议通过 Spring Boot 的 bootstrap 机制创建（见 README / 配置项）。

-- 默认管理员（可复现）
-- 注意：为满足“先入库再登录”的需求，这里暂时以明文写入初始密码。
-- 系统会在管理员首次登录成功后自动将该密码升级为 BCrypt hash（避免长期明文存储）。
-- INSERT INTO `admin` (username, password, role, create_time, last_login_time)
-- SELECT 'admin', 'CHANGE_ME', 99, NOW(), NULL
-- WHERE NOT EXISTS (SELECT 1 FROM `admin` WHERE username = 'admin');
-- 管理员密码由 Spring Boot BootstrapAdminRunner 从环境变量 BOOTSTRAP_ADMIN_PASSWORD 读取
