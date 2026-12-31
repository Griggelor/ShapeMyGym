package de.shapemygym.club;

import android.annotation.SuppressLint;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.os.Build;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/** Ein einziges Hauptdokument und seine lokalen Ressourcen, ohne Fallback ins Netz. */
final class ClubPage extends WebViewClient {
    private final MainActivity owner;
    private final ClubBridge bridge;
    private final AssetManager assets;

    @SuppressLint("SetJavaScriptEnabled")
    ClubPage(MainActivity owner, WebView web, ClubBridge bridge) {
        this.owner = owner;
        this.bridge = bridge;
        this.assets = owner.getAssets();

        WebView.setWebContentsDebuggingEnabled(false);
        CookieManager.getInstance().setAcceptCookie(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setSaveEnabled(false);
        web.setSaveFromParentEnabled(false);
        web.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        if (Build.VERSION.SDK_INT >= 30)
            web.setImportantForContentCapture(View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
        web.setFilterTouchesWhenObscured(true);
        web.setDownloadListener((url, agent, disposition, mime, size) -> {});
        WebSettings settings = web.getSettings();
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setBlockNetworkLoads(true);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setGeolocationEnabled(false);
        settings.setDomStorageEnabled(false);
        settings.setJavaScriptEnabled(true);
        web.setWebViewClient(this);
        web.addJavascriptInterface(bridge, "AndroidBridge");
    }

    @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
        return !request.isForMainFrame() ||
                PilotPolicy.asset(request.getMethod(), request.getUrl().toString(), true) == null;
    }

    @Override public void onPageStarted(WebView view, String url, Bitmap favicon) {
        if (!PilotPolicy.INDEX.equals(url)) {
            view.stopLoading();
            owner.failed(bridge);
            return;
        }
        bridge.newPage();
    }

    @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
        if (request.isForMainFrame()) owner.failed(bridge);
    }

    @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
        owner.failed(bridge);
        return true;
    }

    @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
        String path = PilotPolicy.asset(request.getMethod(), request.getUrl().toString(), request.isForMainFrame());
        if (path != null) {
            try {
                InputStream stream = assets.open(path);
                String mime = path.endsWith(".js") ? "application/javascript" :
                        path.endsWith(".css") ? "text/css" :
                        path.endsWith(".svg") ? "image/svg+xml" : "text/html";
                return new WebResourceResponse(mime, "UTF-8", 200, "OK", headers(), stream);
            } catch (IOException missing) {
                owner.runOnUiThread(() -> owner.failed(bridge));
            }
        }
        return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", headers(),
                new ByteArrayInputStream(new byte[0]));
    }

    private static Map<String, String> headers() {
        Map<String, String> h = new HashMap<>();
        h.put("Content-Security-Policy", "default-src 'none'; script-src 'self'; " +
                "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none'; " +
                "frame-src 'none'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'");
        h.put("X-Content-Type-Options", "nosniff");
        h.put("Referrer-Policy", "no-referrer");
        h.put("Cache-Control", "no-store");
        return h;
    }
}
