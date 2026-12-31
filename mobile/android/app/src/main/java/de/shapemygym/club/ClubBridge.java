package de.shapemygym.club;

import android.webkit.JavascriptInterface;
import android.os.SystemClock;
import org.json.JSONException;
import org.json.JSONObject;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import de.shapemygym.club.AppServer.Result;

/** Nur send ist im WebView sichtbar. Alle Antworten sind an das aufrufende Dokument gebunden. */
public final class ClubBridge {
    private final MainActivity owner;
    private final AppServer server;
    private final AtomicInteger page = new AtomicInteger();
    // Ein Seiten- oder Kontowechsel verwirft alle offenen Systemdialoge, auch Exporte.
    private final AtomicInteger photoGeneration = new AtomicInteger();
    private final ThreadPoolExecutor requests = new ThreadPoolExecutor(
            1, 1, 0, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(12));

    ClubBridge(MainActivity owner, int port) {
        this.owner = owner;
        server = port == 0 ? null : new AppServer(port);
    }

    void newPage() {
        page.incrementAndGet();
        photoGeneration.incrementAndGet();
    }

    int photoGeneration() {
        return photoGeneration.get();
    }

    boolean canShowPhoto(int generation) {
        return generation == photoGeneration() && !requests.isShutdown() &&
                (server == null || remaining() > 0);
    }

    void close() {
        newPage();
        requests.shutdownNow();
        if (server != null) server.close();
    }

    long remaining() {
        return server == null ? 0 : server.remaining();
    }

    @JavascriptInterface
    public void send(String raw) {
        int document = page.get();
        if (requests.isShutdown() || raw == null || raw.length() > PilotPolicy.MAX_FILE * 6 + 256)
            return;
        int id = 0;
        try {
            JSONObject request = new JSONObject(raw);
            Object index = request.opt("id");
            if (!(index instanceof Integer) || (Integer) index < 1) return;
            id = (Integer) index;
            Object action = request.opt("op");
            JSONObject body = request.optJSONObject("body");
            if (request.length() != 3 || !(action instanceof String) || body == null)
                throw new IllegalArgumentException();
            handle(document, id, (String) action, body);
        } catch (JSONException | IllegalArgumentException bad) {
            if (id > 0) answer(document, id, Result.error(400, "App-Aufruf prüfen."));
        }
    }

    private boolean valid(int document) {
        return page.get() == document && !requests.isShutdown();
    }

    private void handle(int document, int id, String op, JSONObject body) throws JSONException {
        switch (op) {
            case "boot":
                if (body.length() != 0) throw new IllegalArgumentException();
                answer(document, id, new Result(200, new JSONObject()
                        .put("mode", server == null ? "demo" : "live")
                        .put("connected", remaining() > 0)));
                return;
            case "exit":
                if (body.length() != 0) throw new IllegalArgumentException();
                owner.runOnUiThread(() -> {
                    if (valid(document)) owner.exit(this);
                });
                return;
            case "file":
                export(document, id, body);
                return;
            default:
                if (!PilotPolicy.allowed(op)) throw new IllegalArgumentException();
                if (server == null) {
                    answer(document, id, Result.error(403, "Die Demo läuft offline."));
                    return;
                }
                if (body.toString().length() > PilotPolicy.bodyLimit(op) && !"logout".equals(op)) {
                    answer(document, id, Result.error(413, "Eingabe zu groß."));
                    return;
                }
                try {
                    if (PilotPolicy.login(op) || "logout".equals(op)) photoGeneration.incrementAndGet();
                    long queued = SystemClock.elapsedRealtime();
                    requests.execute(() -> {
                        if (!valid(document)) return;
                        // Das gemeinsame Fenster erwartet nach 20 Sekunden Klarheit.
                        // Alte Aufträge nicht nachträglich absenden.
                        if (SystemClock.elapsedRealtime() - queued >= 4000 && !"logout".equals(op)) {
                            answer(document, id, Result.error(0, "Aufruf nicht gestartet. Letzten Stand prüfen."));
                            return;
                        }
                        Result result;
                        try {
                            result = server.call(op, body);
                        } catch (IOException | JSONException | RuntimeException error) {
                            result = Result.error(0, "Verbindung unklar. Port, Zertifikat und letzten Stand prüfen.");
                        }
                        answer(document, id, result);
                    });
                } catch (RejectedExecutionException full) {
                    answer(document, id, Result.error(429, "Bitte kurz warten."));
                }
        }
    }

    private void export(int document, int id, JSONObject body) throws JSONException {
        int generation = photoGeneration();
        if (remaining() == 0) {
            answer(document, id, Result.error(401, "Bitte erneut anmelden."));
            return;
        }
        Object format = body.opt("kind");
        if (body.length() != 2 || !(body.opt("text") instanceof String) ||
                !("ics".equals(format) || "json".equals(format))) throw new IllegalArgumentException();
        byte[] bytes = body.getString("text").getBytes(StandardCharsets.UTF_8);
        if (bytes.length == 0 || bytes.length > PilotPolicy.MAX_FILE) {
            Arrays.fill(bytes, (byte) 0);
            answer(document, id, Result.error(413, "Dateigröße prüfen."));
            return;
        }
        Result started = new Result(200, new JSONObject().put("ok", true));
        owner.runOnUiThread(() -> {
            boolean ready = valid(document) && owner.pickFile(this, generation, "ics".equals(format), bytes);
            if (!ready) Arrays.fill(bytes, (byte) 0);
            answer(document, id, ready ? started : Result.error(409, "Dateiauswahl derzeit nicht möglich."));
        });
    }

    private void answer(int document, int id, Result result) {
        if (!valid(document)) return;
        // Keinen Objektinhalt als JavaScript-Code ausführen, auch keine Sonderzeichen.
        String quoted = JSONObject.quote(result.body.toString())
                .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029");
        String script = "window.shapemygymNativeResult(" + id + "," + result.status + ",JSON.parse(" + quoted + "))";
        owner.runOnUiThread(() -> {
            if (valid(document)) owner.answer(this, script);
        });
    }
}
