package com.aitravel.config;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.boot.web.client.ClientHttpRequestFactories;
import org.springframework.boot.web.client.ClientHttpRequestFactorySettings;
import org.springframework.http.converter.StringHttpMessageConverter;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

public final class AiHttpClients {
    private AiHttpClients() {
    }

    public static RestTemplate restTemplate(AiClientProperties properties) {
        RestTemplate restTemplate = new RestTemplate(requestFactory(properties));
        restTemplate.getMessageConverters().replaceAll(converter ->
                converter instanceof StringHttpMessageConverter
                        ? new StringHttpMessageConverter(StandardCharsets.UTF_8)
                        : converter);
        return restTemplate;
    }

    public static RestClient restClient(AiClientProperties properties) {
        return RestClient.builder()
                .baseUrl(properties.getBaseUrl())
                .requestFactory(requestFactory(properties))
                .build();
    }

    private static org.springframework.http.client.ClientHttpRequestFactory requestFactory(
            AiClientProperties properties) {
        Duration timeout = Duration.ofSeconds(Math.max(1, properties.getTimeoutSeconds()));
        ClientHttpRequestFactorySettings settings = ClientHttpRequestFactorySettings.DEFAULTS
                .withConnectTimeout(timeout)
                .withReadTimeout(timeout);
        return ClientHttpRequestFactories.get(settings);
    }
}
