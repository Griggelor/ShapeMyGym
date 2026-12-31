package de.shapemygym.club;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.WebView;
import android.widget.EditText;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** Gerätesmoke ohne Zugangsdaten, Serveraufrufe und zusätzliche Testbibliotheken. */
public final class PilotInstrumentation extends Instrumentation {
    private MainActivity activity;
    private String phase = "Start";

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start();
    }

    @SuppressWarnings("deprecation")
    @Override public void onStart() {
        Bundle report = new Bundle();
        int result = Activity.RESULT_CANCELED;
        try {
            activity = (MainActivity) startActivitySync(new Intent(getTargetContext(), MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
            phase = "Startseite und Sichtschutz";
            require(main(() -> (activity.getWindow().getAttributes().flags &
                    WindowManager.LayoutParams.FLAG_SECURE) != 0));
            phase = "Ungültiger Port";
            require(main(() -> {
                activity.findViewById(R.id.local).performClick();
                EditText port = activity.findViewById(R.id.port);
                port.setText("65536");
                activity.findViewById(R.id.connect).performClick();
                return port.getError() != null && page() == null;
            }));
            phase = "Offline-Demo und WebView";
            require(main(() -> activity.findViewById(R.id.demo).performClick()));
            waitJs("window.clubDemo===true && !!document.querySelector('[data-screen=home]')");
            require(main(() -> PilotPolicy.INDEX.equals(page().getUrl()) &&
                    page().getSettings().getBlockNetworkLoads() &&
                    !page().getSettings().getAllowContentAccess() &&
                    !page().getSettings().getAllowFileAccess()));
            phase = "Hinweis und synthetisches Vorschaubild";
            js("document.querySelector('button[data-tab=help]').click()");
            waitJs("typeof window.GymCamera.takePhoto==='function' && " +
                    "typeof window.GymCamera.choosePhoto==='function' && " +
                    "typeof window.gymPhotoTaken==='function' && !!document.querySelector('[data-pic=demo]')");
            js("document.querySelector('[data-pic=demo]').click()");
            waitJs("!!document.querySelector('.ch-picture:not([hidden]) img').naturalWidth");
            js("document.querySelector('[data-pic=remove]').click()");
            waitJs("document.querySelector('.ch-picture').hidden");
            Bitmap tile = Bitmap.createBitmap(480, 640, Bitmap.Config.ARGB_8888);
            tile.eraseColor(0xff13654b);
            String preview = PhotoInput.read(getTargetContext().getContentResolver(),
                    new Intent().putExtra("data", tile), true);
            require(preview != null && preview.startsWith("data:image/jpeg;base64,/9j/"));
            require(PhotoInput.read(getTargetContext().getContentResolver(),
                    new Intent().setData(Uri.parse("file:///bad.jpg")), false) == null);
            phase = "Ausweis ohne Zutrittscode";
            js("document.querySelector('button[data-tab=pass]').click()");
            waitJs("!!document.querySelector('[data-screen=pass]') && " +
                    "!document.querySelector('#club-ticket svg[role=img],button[data-move=issue]')");
            phase = "Zurück";
            main(() -> { activity.onBackPressed(); return null; });
            waitJs("!!document.querySelector('[data-screen=home]')");
            phase = "Demo verlassen";
            clickExit();
            await(() -> page() == null && activity.findViewById(R.id.demo) != null);
            phase = "Lokale Anmeldung ohne Versand";
            require(main(() -> {
                activity.findViewById(R.id.local).performClick();
                ((EditText) activity.findViewById(R.id.port)).setText("1024");
                return activity.findViewById(R.id.connect).performClick();
            }));
            waitJs("window.clubDemo===false && !!document.querySelector('#direct-app') && " +
                    "!!document.querySelector('#link-app') && !document.querySelector('[data-screen=home]')");
            phase = "Abbruch";
            clickExit();
            await(() -> page() == null && activity.findViewById(R.id.demo) != null);
            result = Activity.RESULT_OK;
            report.putString(REPORT_KEY_STREAMRESULT, "ShapeMyGym Android-Pilot OK\n");
        } catch (Exception | AssertionError error) {
            report.putString(REPORT_KEY_STREAMRESULT, "Fehler in " + phase + " (" +
                    error.getClass().getSimpleName() + ")\n");
        } finally {
            if (activity != null) runOnMainSync(activity::finish);
            finish(result, report);
        }
    }

    private static void require(boolean valid) {
        if (!valid) throw new AssertionError();
    }

    private <T> T main(Callable<T> code) throws Exception {
        FutureTask<T> task = new FutureTask<>(code);
        runOnMainSync(task);
        return task.get(5, TimeUnit.SECONDS);
    }

    private WebView page() {
        return find(activity.findViewById(android.R.id.content));
    }

    private WebView find(View v) {
        if (v instanceof WebView) return (WebView) v;
        if (v instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) v;
            for (int i = 0; i < group.getChildCount(); i++) {
                WebView web = find(group.getChildAt(i));
                if (web != null) return web;
            }
        }
        return null;
    }

    private void clickExit() throws Exception {
        // Das Fenster darf schon beim Klick mitsamt seinen Rückrufen verschwinden.
        main(() -> {
            page().evaluateJavascript("document.querySelector('button[data-move=exit]').click()", null);
            return null;
        });
    }

    private String js(String script) throws Exception {
        AtomicReference<String> result = new AtomicReference<>();
        CountDownLatch returned = new CountDownLatch(1);
        main(() -> {
            page().evaluateJavascript(script, text -> {
                result.set(text);
                returned.countDown();
            });
            return null;
        });
        require(returned.await(5, TimeUnit.SECONDS));
        return result.get();
    }

    private void waitJs(String script) throws Exception {
        long end = SystemClock.elapsedRealtime() + 12000;
        while (!"true".equals(js(script))) {
            require(SystemClock.elapsedRealtime() < end);
            SystemClock.sleep(120);
        }
    }

    private void await(Callable<Boolean> condition) throws Exception {
        long end = SystemClock.elapsedRealtime() + 5000;
        while (!main(condition)) {
            require(SystemClock.elapsedRealtime() < end);
            SystemClock.sleep(100);
        }
    }
}
