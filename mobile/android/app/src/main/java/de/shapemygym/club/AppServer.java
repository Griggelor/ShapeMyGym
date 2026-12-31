package de.shapemygym.club;

import android.os.SystemClock;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.net.ssl.HttpsURLConnection;

/** Nur der lokale App-Server. Eine Instanz pro WebView, im Demomodus keine. */
final class AppServer {
    static final class Result {
        final int status;
        final JSONObject body;

        Result(int status, JSONObject body) {
            this.status = status;
            this.body = body;
        }

        static Result error(int status, String text) {
            JSONObject body = new JSONObject();
            try {
                body.put("error", text);
                if (status == 401) body.put("code", "SESSION");
            } catch (JSONException impossible) {
                throw new AssertionError(impossible);
            }
            return new Result(status, body);
        }
    }

    private final int port;
    private final PilotPolicy.Session session = new PilotPolicy.Session();
    private boolean closed;
    private HttpsURLConnection active;

    AppServer(int port) {
        PilotPolicy.origin(port);
        this.port = port;
    }

    long remaining() {
        return session.remaining(SystemClock.elapsedRealtime());
    }

    synchronized void close() {
        closed = true;
        session.clear();
        // disconnect kann auf die Ein-/Ausgabe warten, daher nie im UI-Thread.
        if (active != null) new Thread(active::disconnect, "Club-Abbruch").start();
    }

    Result call(String op, JSONObject data) throws IOException, JSONException {
        boolean login = PilotPolicy.login(op);
        boolean logout = "logout".equals(op);
        long now = SystemClock.elapsedRealtime();
        String key = session.key(now);
        HttpsURLConnection connection = null;
        byte[] body = null;
        try {
            if (login && key != null)
                return Result.error(409, "Vor einem Kontowechsel bitte abmelden.");
            if (!login && key == null)
                return Result.error(401, "Bitte erneut anmelden.");
            body = data.toString().getBytes(StandardCharsets.UTF_8);
            if (body.length > PilotPolicy.bodyLimit(op))
                return Result.error(413, "Eingabe zu groß.");
            URL url = new URL(PilotPolicy.endpoint(port, op));
            // Der Manager verlangt TLS 1.3. Für Android bleibt der Systemtransport aktiv.
            // Ohne passende TLS-Version schlägt der Verbindungsaufbau fehl, die Demo bleibt nutzbar.
            connection = (HttpsURLConnection) url.openConnection(Proxy.NO_PROXY);
            synchronized (this) {
                if (closed) throw new IOException();
                active = connection;
            }
            connection.setInstanceFollowRedirects(false);
            connection.setAllowUserInteraction(false);
            connection.setUseCaches(false);
            connection.setConnectTimeout(6000);
            connection.setReadTimeout(10000);
            connection.setRequestMethod("POST");
            connection.setRequestProperty("Origin", PilotPolicy.origin(port));
            connection.setRequestProperty("Content-Type", "application/json");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("Cache-Control", "no-store");
            if (!login) connection.setRequestProperty("X-Device", key);
            connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream out = connection.getOutputStream()) {
                out.write(body);
            }
            int status = connection.getResponseCode();
            if (status == 401) {
                session.clear();
                return Result.error(401, "Bitte erneut anmelden.");
            }
            if (status != 200 && (status < 400 || status > 599)) throw new IOException();
            String mime = connection.getContentType();
            if (mime == null || !"application/json".equalsIgnoreCase(mime.split(";", 2)[0].trim()))
                throw new IOException();
            JSONObject value = read(status == 200 ? connection.getInputStream() : connection.getErrorStream());
            Object issued = value.remove("device");
            value.remove("session");
            if (login && status == 200) {
                Object ttl = value.opt("ttl");
                if (!(issued instanceof String) || !(ttl instanceof Integer)) throw new IOException();
                synchronized (this) {
                    if (closed) throw new IOException();
                    session.accept((String) issued, (Integer) ttl, now);
                }
                if (remaining() == 0) return Result.error(401, "Bitte erneut anmelden.");
                return new Result(200, new JSONObject().put("connected", true).put("ttl", ttl));
            }
            if (!login && !logout && remaining() == 0)
                return Result.error(401, "Bitte erneut anmelden.");
            return new Result(status, value);
        } finally {
            if (body != null) Arrays.fill(body, (byte) 0);
            if (logout) session.clear();
            synchronized (this) { active = null; }
            if (connection != null) connection.disconnect();
        }
    }

    private static JSONObject read(InputStream input) throws IOException, JSONException {
        if (input == null) throw new IOException();
        try (InputStream stream = input) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = stream.read(buffer)) != -1) {
                if (count > PilotPolicy.MAX_REPLY - bytes.size()) throw new IOException();
                bytes.write(buffer, 0, count);
            }
            return new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
        }
    }
}
