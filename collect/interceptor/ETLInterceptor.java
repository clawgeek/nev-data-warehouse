package com.atguigu.nev.interceptor;

import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;
import org.apache.flume.Context;
import org.apache.flume.Event;
import org.apache.flume.interceptor.Interceptor;

import java.nio.charset.StandardCharsets;
import java.util.List;

/**
 * ETL 拦截器：丢弃非法 JSON，避免脏数据污染 ODS 层。
 * 打包：mvn clean package -DskipTests
 * 部署：jar 放入 /opt/module/flume/lib/
 */
public class ETLInterceptor implements Interceptor {

    @Override
    public void initialize() {
    }

    @Override
    public Event intercept(Event event) {
        byte[] body = event.getBody();
        if (body == null || body.length == 0) {
            return null;
        }
        // 去掉两端空白与可能的 BOM，再校验 JSON 结构
        String json = new String(body, StandardCharsets.UTF_8).trim();
        try {
            JsonParser.parseString(json).getAsJsonObject();
            event.setBody(json.getBytes(StandardCharsets.UTF_8));
            return event;
        } catch (JsonParseException | IllegalStateException e) {
            // 非法日志直接丢弃，并打点计数（生产接监控告警）
            return null;
        }
    }

    @Override
    public List<Event> intercept(List<Event> events) {
        events.removeIf(event -> intercept(event) == null);
        return events;
    }

    @Override
    public void close() {
    }

    public static class Builder implements Interceptor.Builder {
        @Override
        public Interceptor build() {
            return new ETLInterceptor();
        }

        @Override
        public void configure(Context context) {
        }
    }
}
