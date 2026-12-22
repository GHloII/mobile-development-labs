package g433_v5.lab5;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Insets;
import android.os.Bundle;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import java.net.URI;
import java.net.URISyntaxException;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebResourceError;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

/** Размещает веб-калькулятор в Android и управляет жизненным циклом WebView. */
public class MainActivity extends Activity {
    private WebView web;
    private EditText endpoint;
    private String currentOrigin;

    /** Настраивает нативный экран, диалог авторов и WebView. */
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_main);
        // Учитываем системные панели и клавиатуру, чтобы форма оставалась доступной.
        findViewById(R.id.root).setOnApplyWindowInsetsListener((view, insets) -> {
            Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            return insets;
        });
        // Подключаем диалог со сведениями об авторах.
        findViewById(R.id.about).setOnClickListener(view -> new AlertDialog.Builder(this)
                .setTitle(R.string.about).setMessage(R.string.authors)
                .setPositiveButton(R.string.close, null).show());
        web = findViewById(R.id.web);
        // Берём адрес из debug-ресурсов или ранее сохранённой настройки.
        endpoint = findViewById(R.id.endpoint);
        String defaultAddress = URI.create(getString(R.string.page_url)).resolve("/solve.php").toString();
        String address = getPreferences(MODE_PRIVATE).getString("endpoint", defaultAddress);
        currentOrigin = serverOrigin(address);
        if (currentOrigin == null) currentOrigin = serverOrigin(defaultAddress);
        endpoint.setText(currentOrigin + "/solve.php");
        findViewById(R.id.apply_endpoint).setOnClickListener(view -> applyEndpoint());
        loadPage(currentOrigin + "/lab5/index.html");
    }

    /** Проверяет адрес PHP-сервиса и выделяет HTTPS-origin для AJAX. */
    private String serverOrigin(String address) {
        try {
            URI uri = new URI(address.trim());
            int port = uri.getPort();
            if (!"https".equalsIgnoreCase(uri.getScheme()) || uri.getHost() == null
                    || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null
                    || !"/solve.php".equals(uri.getPath())
                    || (port != -1 && (port < 1 || port > 65535))) {
                return null;
            }
            return new URI("https", null, uri.getHost().toLowerCase(java.util.Locale.ROOT),
                    port == 443 ? -1 : port, null, null, null).toASCIIString();
        } catch (URISyntaxException e) {
            return null;
        }
    }

    /** Сохраняет новый адрес и открывает WebView с соответствующего HTTPS-origin. */
    private void applyEndpoint() {
        String origin = serverOrigin(endpoint.getText().toString());
        if (origin == null) {
            endpoint.setError(getString(R.string.endpoint_error));
            return;
        }
        endpoint.setText(origin + "/solve.php");
        endpoint.setError(null);
        getPreferences(MODE_PRIVATE).edit().putString("endpoint", origin + "/solve.php").apply();
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(endpoint.getWindowToken(), 0);
        endpoint.clearFocus();
        currentOrigin = origin;
        web.stopLoading();
        loadPage(origin + "/lab5/index.html");
    }

    /** Настраивает WebView для загрузки серверной страницы по HTTPS. */
    @SuppressLint("SetJavaScriptEnabled") // JavaScript нужен для серверной веб-формы.
    private void loadPage(String page) {
        // Включаем JavaScript и хранилище формы, ограничиваем доступ к файлам.
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);

        web.setWebViewClient(new WebViewClient() {
            /** Разрешает навигацию только на страницу калькулятора. */
            @Override public boolean shouldOverrideUrlLoading(WebView view,
                                                              WebResourceRequest request) {
                return !page.equals(request.getUrl().toString());
            }

            /** Показывает ошибку соединения при загрузке главной страницы. */
            @Override public void onReceivedError(WebView view, WebResourceRequest request,
                                                  WebResourceError error) {
                if (request.isForMainFrame()) showPageError();
            }

            /** Показывает HTTP-ошибку загрузки главной страницы. */
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request,
                                                      WebResourceResponse errorResponse) {
                if (request.isForMainFrame()) showPageError();
            }
        });
        // WebView получает HTML, CSS и JS с общего HTTPS-сервера.
        web.loadUrl(page);
    }

    /** Предлагает проверить адрес и повторить загрузку страницы кнопкой «Применить». */
    private void showPageError() {
        endpoint.setError(getString(R.string.page_error));
        Toast.makeText(this, R.string.page_error, Toast.LENGTH_LONG).show();
    }

    /** Удаляет WebView с экрана и освобождает его ресурсы. */
    @Override protected void onDestroy() {
        ((ViewGroup) web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
