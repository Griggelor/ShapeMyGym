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

/** Android-Bedienprobe ohne Zugangsdaten, Serveraufrufe und zusätzliche Testbibliotheken. */
public final class PilotInstrumentation extends Instrumentation {
    private MainActivity activity;
    private String phase = "Start";
    private static final String CLOCK = "document.querySelector('#ti-clock').textContent";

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
            openDemo();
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
            waitJs("!!document.querySelector('.ch-picture:not([hidden]) img')?.naturalWidth");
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
            phase = "Intervalltraining";
            js("document.querySelector('[data-move=interval]').click()");
            waitJs("!!document.querySelector('button[data-ti=start]')");
            js("document.querySelector('button[data-ti=start]').click()");
            waitJs("!!document.querySelector('button[data-ti=stop]:enabled')");
            phase = "Trainingspause im Hintergrund";
            coverAndReturn();
            waitJs("document.querySelector('.ti-dial [role=status]')?.textContent==='Angehalten'");
            String held = js(CLOCK);
            require(held != null && held.matches("\"[0-9]{2}:[0-9]{2}\""));
            SystemClock.sleep(1200);
            require(held.equals(js(CLOCK)));
            phase = "Timer bewusst fortsetzen";
            js("document.querySelector('button[data-ti=toggle]').click()");
            waitJs("document.querySelector('.ti-dial [role=status]')?.textContent==='Aktiv' && " +
                    CLOCK + "!==" + held);
            phase = "Demo verlassen";
            clickExit();
            awaitMenu();
            phase = "Lokale Anmeldung ohne Versand";
            openLogin("1024");
            // Nur ein Entwurf, kein Absenden des Formulars und keine Verbindung.
            js("document.querySelector('#direct-app [name=label]').value='Entwurf 330'");
            waitJs("document.querySelector('#direct-app [name=label]').value==='Entwurf 330'");
            phase = "Abbruch";
            clickExit();
            awaitMenu();
            phase = "Neuer Testzugang ohne alten Entwurf";
            openLogin("65535");
            clickExit();
            awaitMenu();
            phase = "Neue Demo ohne alten Timer";
            openDemo();
            js("document.querySelector('[data-move=interval]').click()");
            waitJs("!!document.querySelector('button[data-ti=start]') && !document.querySelector('#ti-clock')");
            clickExit();
            awaitMenu();
            result = Activity.RESULT_OK;
            report.putString("smgStatus", "ok");
            report.putString(REPORT_KEY_STREAMRESULT, "ShapeMyGym Android-Pilot OK\n");
        } catch (Exception | AssertionError error) {
            report.putString("smgStatus", "failed");
            report.putString("smgPhase", phase);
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

    private void awaitMenu() throws Exception {
        await(() -> page() == null && activity.findViewById(R.id.demo) != null &&
                activity.findViewById(R.id.panel).getVisibility() == View.GONE &&
                ((EditText) activity.findViewById(R.id.port)).getText().length() == 0);
    }

    private void openDemo() throws Exception {
        require(main(() -> activity.findViewById(R.id.demo).performClick()));
        waitJs("window.clubDemo===true && !!document.querySelector('[data-screen=home]') && " +
                "!document.querySelector('#direct-app,#link-app')");
    }

    private void openLogin(String port) throws Exception {
        require(main(() -> {
            activity.findViewById(R.id.local).performClick();
            ((EditText) activity.findViewById(R.id.port)).setText(port);
            return activity.findViewById(R.id.connect).performClick();
        }));
        waitJs("window.clubDemo===false && !document.querySelector('[data-screen],#ti-clock') && " +
                "document.querySelector('#direct-app [name=login]')?.value==='' && " +
                "document.querySelector('#direct-app [name=password]')?.value==='' && " +
                "document.querySelector('#direct-app [name=label]')?.value==='Mein Testgerät' && " +
                "document.querySelector('#link-app [name=code]')?.value===''");
    }

    private void coverAndReturn() throws Exception {
        // Android selbst pausiert die erste Activity. Die zweite bleibt im nativen Menü.
        WebView original = main(this::page);
        ActivityMonitor monitor = addMonitor(MainActivity.class.getName(), null, false);
        main(() -> {
            activity.startActivity(new Intent(activity, MainActivity.class));
            return null;
        });
        Activity cover = waitForMonitorWithTimeout(monitor, 15000);
        require(cover != null && cover != activity);
        try {
            await(() -> cover.hasWindowFocus() && cover.findViewById(R.id.demo) != null &&
                    page() == original && original.getVisibility() == View.INVISIBLE);
        } finally {
            runOnMainSync(cover::finish);
        }
        await(() -> activity.hasWindowFocus() && page() == original && original.isShown());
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
        long end = SystemClock.elapsedRealtime() + 25000;
        while (!"true".equals(js(script))) {
            require(SystemClock.elapsedRealtime() < end);
            SystemClock.sleep(120);
        }
    }

    private void await(Callable<Boolean> condition) throws Exception {
        long end = SystemClock.elapsedRealtime() + 12000;
        while (!main(condition)) {
            require(SystemClock.elapsedRealtime() < end);
            SystemClock.sleep(100);
        }
    }
}
