package de.shapemygym.club;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;
import android.window.OnBackInvokedDispatcher;

import java.io.IOException;
import java.io.OutputStream;
import java.util.Arrays;

public final class MainActivity extends Activity {
    private static final String LIFECYCLE =
            "typeof window.shapemygymNativeLifecycle==='function' && window.shapemygymNativeLifecycle";
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable expiry = this::checkExpiry;
    private FrameLayout root;
    private View panel;
    private WebView web;
    private ClubBridge bridge;
    private AlertDialog quit;
    private PilotPolicy.PendingExport pending;
    private boolean foreground;
    private boolean signedIn;
    private int lastDialogCode = 310;
    private PhotoRequest photo;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        root = new FrameLayout(this);
        root.setFilterTouchesWhenObscured(true);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                var safe = insets.getInsets(WindowInsets.Type.systemBars() |
                        WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::goBack);
        root.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            if (bridge == null && root.getChildCount() == 1) resizeMenu(root.getChildAt(0));
        });
        setContentView(root);
        startMenu();
    }

    private void startMenu() {
        root.removeAllViews();
        View menu = getLayoutInflater().inflate(R.layout.start, root, false);
        root.addView(menu, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER_HORIZONTAL));
        resizeMenu(menu);
        panel = menu.findViewById(R.id.panel);
        EditText port = menu.findViewById(R.id.port);
        View connect = menu.findViewById(R.id.connect);
        menu.findViewById(R.id.demo).setOnClickListener(v -> open(0));
        menu.findViewById(R.id.local).setOnClickListener(v -> {
            boolean show = panel.getVisibility() != View.VISIBLE;
            panel.setVisibility(show ? View.VISIBLE : View.GONE);
            if (show) port.requestFocus();
            else hideKeyboard();
        });
        connect.setOnClickListener(v -> {
            int value = PilotPolicy.port(port.getText().toString());
            if (value < 0) port.setError(getString(R.string.invalid_port));
            else open(value);
        });
        port.setOnEditorActionListener((v, action, event) ->
                action == EditorInfo.IME_ACTION_DONE && connect.performClick());
    }

    private void resizeMenu(View menu) {
        int available = root.getWidth() - root.getPaddingLeft() - root.getPaddingRight();
        int max = (int) (560 * getResources().getDisplayMetrics().density);
        int width = available > max ? max : -1;
        if (menu.getLayoutParams().width != width)
            menu.setLayoutParams(new FrameLayout.LayoutParams(width, -1, Gravity.CENTER_HORIZONTAL));
    }

    private void hideKeyboard() {
        InputMethodManager keyboard = getSystemService(InputMethodManager.class);
        if (keyboard != null) keyboard.hideSoftInputFromWindow(root.getWindowToken(), 0);
    }

    private void open(int port) {
        if (bridge != null) return;
        hideKeyboard();
        root.removeAllViews();
        panel = null;
        bridge = new ClubBridge(this, port);
        try {
            web = new WebView(this);
            new ClubPage(this, web, bridge);
            web.addJavascriptInterface(new GymCamera(bridge), "GymCamera");
            root.addView(web, new FrameLayout.LayoutParams(-1, -1));
            web.loadUrl(PilotPolicy.INDEX);
        } catch (RuntimeException error) {
            failed(bridge);
        }
    }

    void answer(ClubBridge source, String script) {
        if (source != bridge) return;
        signedIn = source.remaining() > 0;
        checkExpiry();
        if (source == bridge) web.evaluateJavascript(script, null);
    }

    private void checkExpiry() {
        ui.removeCallbacks(expiry);
        if (!signedIn || bridge == null) return;
        long remaining = bridge.remaining();
        if (remaining > 0) {
            ui.postDelayed(expiry, remaining);
        } else {
            exit(bridge);
            note(R.string.expired);
        }
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        goBack();
    }

    private void goBack() {
        if (bridge == null) {
            if (panel.getVisibility() == View.VISIBLE) panel.setVisibility(View.GONE);
            else finish();
            return;
        }
        ClubBridge current = bridge;
        web.evaluateJavascript("typeof window.shapemygymNativeBack==='function' && window.shapemygymNativeBack()", result -> {
            if (current != bridge || "true".equals(result) || !foreground || quit != null) return;
            quit = new AlertDialog.Builder(this)
                    .setTitle(R.string.quit)
                    .setMessage(R.string.quit_detail)
                    .setNegativeButton(R.string.cancel, null)
                    .setPositiveButton(R.string.quit_action, (dialog, which) -> exit(current))
                    .setOnDismissListener(dialog -> quit = null)
                    .show();
        });
    }

    @Override protected void onPause() {
        foreground = false;
        if (web != null) {
            web.setVisibility(View.INVISIBLE);
            web.evaluateJavascript(LIFECYCLE + "('pause')", null);
            web.onPause();
        }
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        checkExpiry();
        if (web != null) {
            WebView page = web;
            page.onResume();
            page.evaluateJavascript(LIFECYCLE + "('resume')", ignored -> {
                if (foreground && page == web) {
                    page.setVisibility(View.VISIBLE);
                    deliverPhoto();
                }
            });
        }
    }

    void exit(ClubBridge source) {
        if (source != bridge) return;
        dispose();
        startMenu();
    }

    void failed(ClubBridge source) {
        if (source != bridge) return;
        exit(source);
        note(R.string.unavailable);
    }

    private void dispose() {
        ui.removeCallbacks(expiry);
        photo = null;
        signedIn = false;
        if (quit != null) quit.dismiss();
        if (pending != null) pending.cancel();
        pending = null;
        if (bridge != null) bridge.close();
        bridge = null;
        if (web != null) {
            WebView page = web;
            web = null;
            root.removeView(page);
            page.removeJavascriptInterface("AndroidBridge");
            page.removeJavascriptInterface("GymCamera");
            page.destroy();
        }
    }

    @Override protected void onDestroy() {
        dispose();
        super.onDestroy();
    }

    @SuppressWarnings("deprecation")
    boolean pickFile(ClubBridge source, int generation, boolean calendar, byte[] bytes) {
        if (!foreground || pending != null || photo != null || lastDialogCode >= 65535 ||
                !current(source, generation) || source.remaining() == 0) return false;
        Intent picker = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .putExtra(Intent.EXTRA_LOCAL_ONLY, true)
                .setType(calendar ? "text/calendar" : "application/json")
                .putExtra(Intent.EXTRA_TITLE, calendar ? "ShapeMyGym-Termine.ics" : "ShapeMyGym-Daten.json");
        pending = new PilotPolicy.PendingExport(++lastDialogCode, generation, bytes);
        try {
            startActivityForResult(picker, pending.code);
            return true;
        } catch (RuntimeException unavailable) {
            pending.cancel();
            pending = null;
            return false;
        }
    }

    /** Ausschließlich die beiden lokalen Auswahldialoge der eingebetteten Mitgliederseite. */
    public final class GymCamera {
        private final ClubBridge source;

        private GymCamera(ClubBridge source) {
            this.source = source;
        }

        @JavascriptInterface public void takePhoto() { request(true); }
        @JavascriptInterface public void choosePhoto() { request(false); }

        private void request(boolean camera) {
            int generation = source.photoGeneration();
            ui.post(() -> openPhoto(source, generation, camera));
        }
    }

    private static final class PhotoRequest {
        final ClubBridge source;
        final int generation;
        final int code;
        final boolean camera;
        boolean ready;
        String preview;

        PhotoRequest(ClubBridge source, int generation, int code, boolean camera) {
            this.source = source;
            this.generation = generation;
            this.code = code;
            this.camera = camera;
        }
    }

    private boolean current(ClubBridge source, int generation) {
        return source == bridge && !isFinishing() && !isDestroyed() && web != null &&
                PilotPolicy.INDEX.equals(web.getUrl()) && source.canShowPhoto(generation);
    }

    @SuppressWarnings("deprecation")
    private void openPhoto(ClubBridge source, int generation, boolean camera) {
        if (!foreground || !current(source, generation)) return;
        if (photo != null || pending != null || !hasWindowFocus() || lastDialogCode >= 65535) {
            photo = null;
            photoCallback(null);
            return;
        }
        photo = new PhotoRequest(source, generation, ++lastDialogCode, camera);
        try {
            startActivityForResult(PhotoInput.picker(camera), photo.code);
        } catch (RuntimeException unavailable) {
            finishPhoto(photo, null);
        }
    }

    private void photoResult(int requestCode, int resultCode, Intent result) {
        PhotoRequest request = photo;
        if (request == null || request.code != requestCode) return;
        if (!current(request.source, request.generation) || resultCode != RESULT_OK || result == null) {
            finishPhoto(request, null);
            return;
        }
        ContentResolver resolver = getContentResolver();
        new Thread(() -> {
            String preview = PhotoInput.read(resolver, result, request.camera);
            ui.post(() -> finishPhoto(request, preview));
        }, "ShapeMyGym-Foto").start();
    }

    private void finishPhoto(PhotoRequest request, String preview) {
        if (request != photo) return;
        request.preview = preview;
        request.ready = true;
        deliverPhoto();
    }

    private void deliverPhoto() {
        PhotoRequest request = photo;
        if (request == null || !request.ready || !foreground) return;
        photo = null;
        if (current(request.source, request.generation)) photoCallback(request.preview);
    }

    private void photoCallback(String preview) {
        String argument = preview == null ? "null" : org.json.JSONObject.quote(preview);
        web.evaluateJavascript("typeof window.gymPhotoTaken==='function' && window.gymPhotoTaken(" +
                argument + ")", null);
    }

    @SuppressWarnings("deprecation")
    @Override protected void onActivityResult(int requestCode, int resultCode, Intent result) {
        super.onActivityResult(requestCode, resultCode, result);
        if (pending == null || requestCode != pending.code) {
            photoResult(requestCode, resultCode, result);
            return;
        }
        // Android kann das Ergebnis vor onResume liefern. Frist daher hier erneut prüfen.
        byte[] bytes = pending.take(bridge == null ? -1 : bridge.photoGeneration(),
                bridge != null && !isFinishing() && !isDestroyed() && bridge.remaining() > 0);
        pending = null;
        Uri uri = result == null ? null : result.getData();
        if (bytes == null || resultCode != RESULT_OK || uri == null ||
                !ContentResolver.SCHEME_CONTENT.equals(uri.getScheme()) ||
                (result.getFlags() & Intent.FLAG_GRANT_WRITE_URI_PERMISSION) == 0) {
            if (bytes != null) Arrays.fill(bytes, (byte) 0);
            note(R.string.save_cancel);
            return;
        }
        ContentResolver resolver = getContentResolver();
        new Thread(() -> {
            int message = R.string.save_ok;
            try (OutputStream out = resolver.openOutputStream(uri, "wt")) {
                if (out == null) throw new IOException();
                out.write(bytes);
            } catch (IOException | RuntimeException error) {
                message = R.string.save_failed;
            } finally {
                Arrays.fill(bytes, (byte) 0);
            }
            int text = message;
            ui.post(() -> {
                if (!isDestroyed()) note(text);
            });
        }, "Club-Export").start();
    }

    private void note(int message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }
}
