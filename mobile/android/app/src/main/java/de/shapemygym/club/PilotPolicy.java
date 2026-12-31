package de.shapemygym.club;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Pattern;

/** Ohne Android-Abhängigkeiten testbarer Rahmen der Pilotsitzung. */
final class PilotPolicy {
    static final String ORIGIN = "https://appassets.androidplatform.net";
    static final String INDEX = ORIGIN + "/index.html";
    static final int MAX_FILE = 2 * 1024 * 1024;
    static final int MAX_PHOTO = 12 * 1024 * 1024;
    static final int MAX_BODY = 32768;
    static final int MAX_REPLY = 4 * 1024 * 1024;
    static final int MAX_TTL = 3600;
    private static final Pattern STATIC = Pattern.compile(
            Pattern.quote(ORIGIN) + "/static/[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,80}\\.(js|css|svg)");
    private static final Set<String> ROUTES = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(
            "link", "signin", "logout", "home", "ticket", "receipt", "booking", "calendar",
            "inbox", "message", "read", "followup", "workout", "logWorkout", "progress",
            "privacy", "exportData", "deletion")));

    private PilotPolicy() {}

    static int bodyLimit(String op) {
        return "message".equals(op) ? 344064 : MAX_BODY;
    }

    static boolean photoType(String type) {
        return "image/jpeg".equals(type) || "image/png".equals(type) || "image/webp".equals(type);
    }

    /** Ziel nach Anwendung der EXIF-Ausrichtung. Keine Vergrößerung. */
    static int[] preview(int width, int height) {
        int first = Math.max(width, height), second = Math.min(width, height);
        if (second <= 0 || first > 12288 || (long) width * height > 36000000)
            throw new IllegalArgumentException();
        double scale = Math.min(1, Math.min(320.0 / first, 240.0 / second));
        return new int[]{Math.max(1, (int) Math.round(width * scale)),
                Math.max(1, (int) Math.round(height * scale))};
    }

    static String asset(String method, String url, boolean mainFrame) {
        if (!"GET".equals(method) || url == null) return null;
        if (mainFrame ? !INDEX.equals(url) : !STATIC.matcher(url).matches()) return null;
        return "club" + url.substring(ORIGIN.length());
    }

    static int port(String value) {
        if (value == null || !value.matches("[1-9][0-9]{3,4}")) return -1;
        int n = Integer.parseInt(value);
        return (n >= 1024 && n <= 65535) ? n : -1;
    }

    static String origin(int port) {
        if (port < 1024 || port > 65535) throw new IllegalArgumentException();
        return "https://127.0.0.1:" + port;
    }

    static boolean allowed(String op) {
        return ROUTES.contains(op);
    }

    static String endpoint(int port, String op) {
        if (!allowed(op)) throw new IllegalArgumentException();
        return origin(port) + "/v1/" + op;
    }

    static boolean login(String op) {
        return "link".equals(op) || "signin".equals(op);
    }

    /** Nur der aktuelle Dialog darf seine Bytes einmal an das gewählte Ziel übergeben. */
    static final class PendingExport {
        final int code;
        private final int generation;
        private byte[] bytes;

        PendingExport(int code, int generation, byte[] bytes) {
            this.code = code;
            this.generation = generation;
            this.bytes = bytes;
        }

        void cancel() {
            if (bytes != null) Arrays.fill(bytes, (byte) 0);
            bytes = null;
        }

        byte[] take(int liveGeneration, boolean connected) {
            if (!connected || generation != liveGeneration) cancel();
            byte[] result = bytes;
            bytes = null;
            return result;
        }
    }

    static final class Session {
        private String device;
        private long deadline;

        synchronized void accept(String key, int ttl, long startedAt) {
            clear();
            if (key == null || !key.matches("[A-Za-z0-9_-]{43}") || ttl < 1 || ttl > MAX_TTL)
                throw new IllegalArgumentException();
            device = key;
            deadline = startedAt + ttl * 1000L;
        }

        synchronized String key(long now) {
            if (now >= deadline) clear();
            return device;
        }

        synchronized long remaining(long now) {
            return key(now) == null ? 0 : deadline - now;
        }

        synchronized void clear() {
            device = null;
            deadline = 0;
        }
    }
}
