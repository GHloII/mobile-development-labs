package g433_v5.lab5;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Insets;
import android.os.Bundle;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.MimeTypeMap;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/** Native shell. The bundled page owns the form, AJAX request and result. */
public class MainActivity extends Activity {
    private WebView web;

    /** Настраивает нативный экран, диалог авторов и WebView. */
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_main);
        findViewById(R.id.root).setOnApplyWindowInsetsListener((view, insets) -> {
            Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            return insets;
        });
        findViewById(R.id.about).setOnClickListener(view -> new AlertDialog.Builder(this)
                .setTitle(R.string.about).setMessage(R.string.authors)
                .setPositiveButton(R.string.close, null).show());
        web = findViewById(R.id.web);
        loadPage();
    }

    /** Настраивает WebView и открывает встроенную страницу калькулятора. */
    @SuppressLint("SetJavaScriptEnabled") // Only the four bundled assets run in this WebView.
    private void loadPage() {
        String page = getString(R.string.page_url);
        String prefix = page.substring(0, page.lastIndexOf('/') + 1);
        String directory = getString(R.string.asset_directory);
        String encoding = getString(R.string.asset_encoding);
        Map<String, String> assets = new HashMap<>();
        for (String name : getResources().getStringArray(R.array.page_assets)) {
            assets.put(prefix + name, name);
        }

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient() {
            /** Блокирует навигацию за пределы встроенной страницы. */
            @Override public boolean shouldOverrideUrlLoading(WebView view,
                                                              WebResourceRequest request) {
                return !page.equals(request.getUrl().toString());
            }

            /** Отдаёт файлы калькулятора из ресурсов приложения. */
            @Override public WebResourceResponse shouldInterceptRequest(
                    WebView view, WebResourceRequest request) {
                String file = assets.get(request.getUrl().toString());
                // The local page shares its HTTPS origin with the real PHP endpoint.
                if (file == null) return null;
                String extension = file.substring(file.lastIndexOf('.') + 1);
                String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension);
                try {
                    return new WebResourceResponse(mime, encoding,
                            getAssets().open(directory + file));
                } catch (IOException e) {
                    return new WebResourceResponse(mime, encoding,
                            new ByteArrayInputStream(new byte[0]));
                }
            }
        });
        web.loadUrl(page);
    }

    /** Удаляет WebView с экрана и освобождает его ресурсы. */
    @Override protected void onDestroy() {
        ((ViewGroup) web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
