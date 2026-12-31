package de.shapemygym.club.offline;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Bitmap;
import java.io.ByteArrayOutputStream;
import android.os.Bundle;
import android.webkit.ValueCallback;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Lesbare Referenz für den direkt in host.py erzeugten DEX-Code.
 * Das Fenster akzeptiert keine externen Adressen, Parameter oder Kontodaten.
 */
@SuppressWarnings({"deprecation", "rawtypes", "unchecked"})
public final class OfflineActivity extends Activity implements ValueCallback, Runnable {
    private WebView web;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        WebView page = new WebView(this);
        web = page;
        WebSettings settings = page.getSettings();
        settings.setBlockNetworkLoads(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setGeolocationEnabled(false);
        settings.setDomStorageEnabled(false);
        settings.setJavaScriptEnabled(true);
        page.setWebViewClient(new WebViewClient());
        setContentView(page);
        page.addJavascriptInterface(this, "GymCamera");
        page.loadUrl("file:///android_asset/club/index.html");
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("typeof window.shapemygymNativeBack==='function'&&window.shapemygymNativeBack()", this);
    }

    @Override public void onReceiveValue(Object handled) {
        if (!"true".equals(handled)) finish();
    }

    @android.webkit.JavascriptInterface public void takePhoto() {
        runOnUiThread(this);
    }

    @Override public void run() {
        if (!"file:///android_asset/club/index.html".equals(web.getUrl())) return;
        try {
            startActivityForResult(new Intent("android.media.action.IMAGE_CAPTURE"), 314);
        } catch (RuntimeException unavailable) {
            web.evaluateJavascript("window.gymPhotoTaken&&window.gymPhotoTaken(null)", null);
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != 314 || !"file:///android_asset/club/index.html".equals(web.getUrl())) return;
        String reply = "window.gymPhotoTaken&&window.gymPhotoTaken(null)";
        try {
            Object value = resultCode == RESULT_OK && data != null ? data.getParcelableExtra("data") : null;
            if (value instanceof Bitmap && ((Bitmap) value).getByteCount() <= 2097152) {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                if (((Bitmap) value).compress(Bitmap.CompressFormat.JPEG, 85, bytes)) {
                    reply = "window.gymPhotoTaken&&window.gymPhotoTaken(\"data:image/jpeg;base64,"
                        .concat(android.util.Base64.encodeToString(bytes.toByteArray(), 2)).concat("\")");
                }
            }
        } catch (RuntimeException ignored) {
            // Der Abbruch wird an das noch geöffnete Formular gemeldet.
        }
        web.evaluateJavascript(reply, null);
    }
}
