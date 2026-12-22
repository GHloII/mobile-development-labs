package g433_v5.lab4;

import android.app.Activity;
import android.app.AlertDialog;
import android.net.ConnectivityManager;
import android.os.Bundle;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.SSLException;
import org.json.JSONException;

/** Управляет экраном калькулятора, проверяет ввод и отображает ответ сервера. */
public class MainActivity extends Activity {
    // Отдельный поток выполняет сетевые запросы без блокировки интерфейса.
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private TextView status, result;
    private Button calculate;
    private PyramidService service;
    private ConnectivityManager connectivity;
    private boolean busy;
    private volatile boolean disposed;

    /** Настраивает экран калькулятора и восстанавливает результат. */
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_main);
        // Учитываем системные панели, вырез экрана и клавиатуру.
        findViewById(R.id.root).setOnApplyWindowInsetsListener((view, insets) -> {
            android.graphics.Insets bars = insets.getInsets(android.view.WindowInsets.Type.systemBars()
                    | android.view.WindowInsets.Type.displayCutout() | android.view.WindowInsets.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return insets;
        });
        // Связываем элементы XML с Java и подключаем сетевые службы.
        status = findViewById(R.id.status);
        result = findViewById(R.id.result);
        calculate = findViewById(R.id.calculate);
        service = new PyramidService(this);
        connectivity = getSystemService(ConnectivityManager.class);
        // Назначаем действия кнопкам расчёта и сведений об авторах.
        calculate.setOnClickListener(view -> request());
        findViewById(R.id.about).setOnClickListener(view -> new AlertDialog.Builder(this)
                .setTitle(R.string.about).setMessage(R.string.authors)
                .setPositiveButton(R.string.close, null).show());
        // Восстанавливаем результат или отмечаем прерванный запрос после поворота.
        if (state != null) {
            result.setText(state.getCharSequence(getString(R.string.state_result), getString(R.string.empty)));
            status.setText(state.getBoolean(getString(R.string.state_busy)) ? getString(R.string.interrupted)
                    : state.getCharSequence(getString(R.string.state_status), getString(R.string.ready)));
        }
    }

    /** Читает число с точкой или запятой и проверяет допустимый диапазон. */
    private double positive(int id) {
        String text = ((EditText) findViewById(id)).getText().toString().trim().replace(',', '.');
        double value = Double.parseDouble(text);
        if (!Double.isFinite(value) || value <= 0 || value > 1_000_000) throw new NumberFormatException();
        return value;
    }

    /** Проверяет, доступна ли приложению активная сеть Android. */
    private boolean hasNetwork() {
        return connectivity != null && connectivity.getActiveNetwork() != null;
    }

    /** Проверяет форму, отправляет запрос в фоне и выводит результат. */
    private void request() {
        if (busy) return;
        // Проверяем размеры, HTTPS-адрес и доступность сети до отправки.
        final double a, b, h;
        try { a = positive(R.id.side_a); b = positive(R.id.side_b); h = positive(R.id.height); }
        catch (NumberFormatException e) { showError(getString(R.string.input_error)); return; }
        String endpoint = ((EditText) findViewById(R.id.endpoint)).getText().toString().trim();
        if (!service.validEndpoint(endpoint)) { showError(getString(R.string.url_error)); return; }
        if (!hasNetwork()) {
            showError(getString(R.string.offline_error));
            return;
        }
        // Блокируем повторный расчёт до завершения запроса.
        busy = true;
        calculate.setEnabled(false);
        result.setText(R.string.empty);
        status.setText(R.string.waiting);
        // Выполняем запрос и разбор ответа в рабочем потоке.
        worker.execute(() -> {
            double[] answer = null;
            String error = null;
            try { answer = service.calculate(endpoint, a, b, h); }
            // Различаем ошибки TLS, HTTP, JSON и недоступности сети.
            catch (SSLException e) {
                // Показываем причину отказа TLS в отладочной сборке.
                error = getString(R.string.tls_error);
                if ((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
                    Throwable cause = e;
                    while (cause.getCause() != null && cause.getCause() != cause) cause = cause.getCause();
                    error += "\n" + cause;
                }
            }
            catch (PyramidService.HttpFailure e) { error = getString(R.string.http_error, e.code); }
            catch (JSONException e) { error = getString(R.string.response_error); }
            catch (IOException | IllegalArgumentException e) {
                error = getString(hasNetwork() ? R.string.network_error : R.string.offline_error);
            }
            final double[] completed = answer;
            final String message = error;
            // Возвращаемся в главный поток для безопасного обновления экрана.
            runOnUiThread(() -> {
                if (disposed) return;
                busy = false;
                calculate.setEnabled(true);
                if (message != null) showError(message);
                else {
                    result.setText(getString(R.string.result_format, completed[0], completed[1]));
                    status.setText(R.string.done);
                }
            });
        });
    }

    /** Очищает результат и показывает ошибку в статусе и уведомлении. */
    private void showError(String message) {
        result.setText(R.string.empty);
        status.setText(message);
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }

    /** Сохраняет результат, статус и признак незавершённого запроса. */
    @Override protected void onSaveInstanceState(Bundle state) {
        state.putCharSequence(getString(R.string.state_result), result.getText());
        state.putCharSequence(getString(R.string.state_status), status.getText());
        state.putBoolean(getString(R.string.state_busy), busy);
        super.onSaveInstanceState(state);
    }

    /** Отменяет активный запрос и останавливает рабочий поток. */
    @Override protected void onDestroy() {
        disposed = true;
        service.cancel();
        worker.shutdownNow();
        super.onDestroy();
    }
}
