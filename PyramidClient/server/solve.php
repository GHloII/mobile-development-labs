<?php
declare(strict_types=1);
// Задаёт формат JSON-ответа и защитные HTTP-заголовки.
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

// Отправляет статус и JSON, затем завершает запрос.
function reply(int $status, array $body): never {
    http_response_code($status);
    echo json_encode($body, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE);
    exit;
}

// Проверяем метод POST, тип содержимого и размер запроса.
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    header('Allow: POST');
    reply(405, ['ok' => false, 'error' => 'method_not_allowed']);
}
if (!str_starts_with(strtolower($_SERVER['CONTENT_TYPE'] ?? ''), 'application/x-www-form-urlencoded')) {
    reply(415, ['ok' => false, 'error' => 'unsupported_media_type']);
}
if ((int)($_SERVER['CONTENT_LENGTH'] ?? 0) > 1024) {
    reply(413, ['ok' => false, 'error' => 'body_too_large']);
}

// Проверяем три размера и преобразуем их в числа допустимого диапазона.
$values = [];
foreach (['a', 'b', 'h'] as $key) {
    $raw = $_POST[$key] ?? null;
    if (!is_string($raw) || !is_numeric($raw)) {
        reply(422, ['ok' => false, 'error' => 'invalid_dimensions']);
    }
    $number = (float)$raw;
    if (!is_finite($number) || $number <= 0 || $number > 1000000) {
        reply(422, ['ok' => false, 'error' => 'invalid_dimensions']);
    }
    $values[] = $number;
}

// Считаем полную площадь и объём пирамиды с вершиной над центром основания.
[$a, $b, $h] = $values;
$surface = $a * $b + $a * hypot($h, $b / 2) + $b * hypot($h, $a / 2);
$volume = $a * $b * $h / 3;
// Отклоняем непредставимый результат, включая округление положительного числа до нуля.
if (!is_finite($surface) || !is_finite($volume) || $surface <= 0 || $volume <= 0) {
    reply(422, ['ok' => false, 'error' => 'unrepresentable_result']);
}
// Возвращаем подтверждённые площадь и объём в JSON.
reply(200, ['ok' => true, 'res' => ['surface' => $surface, 'volume' => $volume]]);
