package com.aitravel.config;

import com.aitravel.security.JwtProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableConfigurationProperties({
        AiClientProperties.class,
        JwtProperties.class,
        BootstrapAdminProperties.class,
        StorageProperties.class
})
public class AppConfig {
    @Bean(name = "documentIngestExecutor")
    public ThreadPoolTaskExecutor documentIngestExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("doc-ingest-");
        executor.initialize();
        return executor;
    }
}
