package de.shapemygym.club;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebSettings;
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
    private String failure = "CHECK";
    private static final String CLOCK = "document.querySelector('#ti-clock').textContent";
    private static final String ACTIVE = "document.querySelector('.ti-dial [role=status]')?.textContent==='Aktiv'";
    private static final String READY = "document.visibilityState==='visible' && !!document.querySelector('#root[aria-busy=false]')";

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
            phase = "Startfenster im Vordergrund";
            runOnMainSync(() -> activity.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON));
            await(() -> activity.hasWindowFocus() && activity.getWindow().getDecorView().isShown());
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
            phase = "Flüchtige Mitgliederansicht";
            require(main(() -> !page().isSaveEnabled() && !page().isSaveFromParentEnabled() &&
                    page().getImportantForAutofill() == View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS &&
                    (Build.VERSION.SDK_INT < 30 ||
                        page().getImportantForContentCapture() == View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS) &&
                    !CookieManager.getInstance().acceptCookie() &&
                    !CookieManager.getInstance().acceptThirdPartyCookies(page()) &&
                    !page().getSettings().getDomStorageEnabled() &&
                    page().getSettings().getCacheMode() == WebSettings.LOAD_NO_CACHE &&
                    page().getSettings().getMixedContentMode() == WebSettings.MIXED_CONTENT_NEVER_ALLOW));
            phase = "Hinweis öffnen";
            js("document.querySelector('button[data-tab=help]').click()");
            phase = "Bildauswahl verfügbar";
            waitJs("typeof window.GymCamera.takePhoto==='function' && " +
                    "typeof window.GymCamera.choosePhoto==='function' && " +
                    "typeof window.gymPhotoTaken==='function' && !!document.querySelector('[data-pic=demo]')");
            phase = "Testbild auswählen";
            js("document.querySelector('[data-pic=demo]').click()");
            phase = "Testbild geladen";
            waitJs("!!document.querySelector('.ch-picture:not([hidden]) img')?.naturalWidth");
            phase = "Testbild entfernen";
            js("document.querySelector('[data-pic=remove]').click()");
            waitJs("document.querySelector('.ch-picture').hidden");
            phase = "Vorschaubild nativ prüfen";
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
            phase = "Zurück vom Ausweis zur Startseite";
            main(() -> { activity.onBackPressed(); return null; });
            waitJs("!!document.querySelector('[data-screen=home]')");
            openInterval("Intervall");
            phase = "Timer starten";
            clickReady("button[data-ti=start]");
            phase = "Timer zeigt Aktiv";
            waitJs(ACTIVE + " && !!document.querySelector('#ti-clock')");
            String initial = readClock();
            phase = "Timer zählt ab und gibt Rundenende frei";
            waitTick(initial);
            coverAndReturn();
            phase = "Timer nach Rückkehr angehalten";
            waitJs("document.querySelector('.ti-dial [role=status]')?.textContent==='Angehalten'");
            phase = "Timer bleibt nach Rückkehr stehen";
            String held = readClock();
            SystemClock.sleep(1200);
            require(held.equals(readClock()));
            phase = "Timer bewusst fortsetzen";
            clickReady("button[data-ti=toggle]");
            phase = "Timer zählt nach Fortsetzen ab";
            waitTick(held);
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
            phase = "Neue Demo öffnen";
            openDemo();
            openInterval("Neustart");
            phase = "Neue Demo ohne alten Timer";
            require("true".equals(js("!document.querySelector('#ti-clock')")));
            phase = "Neue Demo verlassen";
            clickExit();
            awaitMenu();
            result = Activity.RESULT_OK;
            report.putString("smgStatus", "ok");
            report.putString(REPORT_KEY_STREAMRESULT, "ShapeMyGym Android-Pilot OK\n");
        } catch (Exception | AssertionError error) {
            report.putString("smgStatus", "failed");
            report.putString("smgPhase", phase);
            report.putString("smgReason", error instanceof AssertionError ? failure : "EXCEPTION");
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
        waitJs(READY + " && window.clubDemo===true && !!document.querySelector('[data-screen=home]') && " +
                "!document.querySelector('#direct-app,#link-app')");
    }

    private void openInterval(String stage) throws Exception {
        phase = stage + " Startseite sichtbar";
        await(() -> activity.hasWindowFocus() && page() != null && page().isShown());
        waitJs(READY + " && !!document.querySelector('[data-screen=home]')");
        phase = stage + " Schnellzugriff anklicken";
        clickReady("button[data-move=interval]");
        phase = stage + " Trainingsseite öffnen";
        waitJs("!!document.querySelector('[data-screen=plan] #wk-panel')");
        phase = stage + " Trainingsbuch geladen";
        waitJs(READY + " && !!document.querySelector('#wk-panel[aria-busy=false]')");
        phase = stage + " Timer bereit";
        waitJs("!!document.querySelector('button[data-ti=start]:enabled')");
    }

    private void clickReady(String selector) throws Exception {
        // Nur den echten, freigegebenen Button bedienen. Während des Ladens ignoriert die App Klicks.
        String element = "document.querySelector('" + selector + "')";
        waitJs(READY + " && " + element + "?.disabled===false && !" + element +
                ".closest('[aria-busy=true]') && " + element + ".getClientRects().length>0");
        require("true".equals(js("(()=>{const b=" + element + ";if(!b || b.disabled || document.hidden " +
                "|| b.closest('[aria-busy=true]'))return false;b.click();return true})()")));
    }

    private String readClock() throws Exception {
        String value = js(CLOCK);
        require(value != null && value.matches("\"[0-9]{2}:[0-5][0-9]\""));
        return value;
    }

    private void waitTick(String previous) throws Exception {
        waitJs(READY + " && " + ACTIVE + " && !!document.querySelector('button[data-ti=stop]:enabled') && " +
                CLOCK + "!==" + previous);
        require(readClock().compareTo(previous) < 0);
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
        phase = "Zweites Android-Fenster starten";
        WebView original = main(this::page);
        ActivityMonitor monitor = addMonitor(MainActivity.class.getName(), null, false);
        main(() -> {
            activity.startActivity(new Intent(activity, MainActivity.class));
            return null;
        });
        Activity cover = waitForMonitorWithTimeout(monitor, 15000);
        require(cover != null && cover != activity);
        try {
            phase = "Erste WebView im Hintergrund unsichtbar";
            await(() -> cover.hasWindowFocus() && cover.findViewById(R.id.demo) != null &&
                    page() == original && original.getVisibility() == View.INVISIBLE);
        } finally {
            runOnMainSync(cover::finish);
        }
        phase = "Dieselbe WebView im Vordergrund sichtbar";
        await(() -> activity.hasWindowFocus() && page() == original && original.isShown());
        waitJs(READY);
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
        // Beim Kaltstart kann der Renderer einige Sekunden für die erste Zeichnung brauchen.
        // Jeder Aufruf wartet auf genau seine Antwort. Einen Klick nie wiederholen.
        if (!returned.await(20, TimeUnit.SECONDS)) {
            failure = "WEB_CALLBACK";
            throw new AssertionError();
        }
        return result.get();
    }

    private void waitJs(String script) throws Exception {
        long end = SystemClock.elapsedRealtime() + 25000;
        while (!"true".equals(js(script))) {
            if (SystemClock.elapsedRealtime() >= end) {
                failure = "WEB_WAIT";
                throw new AssertionError();
            }
            SystemClock.sleep(120);
        }
    }

    private void await(Callable<Boolean> condition) throws Exception {
        long end = SystemClock.elapsedRealtime() + 12000;
        while (!main(condition)) {
            if (SystemClock.elapsedRealtime() >= end) {
                failure = "WINDOW_WAIT";
                throw new AssertionError();
            }
            SystemClock.sleep(100);
        }
    }
}
