"use strict";

// Загружает подписи, восстанавливает форму и привязывает её обработчики.
async function start() {
    // Загружаем XML-ресурсы и преобразуем их в словарь строк.
    const labelsXml = await $.ajax({url: "strings.xml", dataType: "xml", timeout: 8000});
    const strings = Object.fromEntries(Array.from(
        labelsXml.querySelectorAll("string"),
        node => [node.getAttribute("name"), node.textContent]
    ));

    // Подставляем подписи в элементы HTML по атрибуту data-label.
    for (const element of document.querySelectorAll("[data-label]")) {
        element.textContent = strings[element.dataset.label];
    }

    // Получаем ссылки на поля, кнопку, статус и результат.
    const form = document.querySelector("#dimensions");
    const fields = Array.from(form.querySelectorAll("input"));
    const calculate = document.querySelector("#calculate");
    const status = document.querySelector("#status");
    const values = document.querySelector("#values");
    const surface = document.querySelector("#surface");
    const volume = document.querySelector("#volume");
    const numberFormat = new Intl.NumberFormat(strings.locale, {
        maximumSignificantDigits: 10,
        notation: "standard"
    });
    let answer = null;

    // Проверяет, что площадь и объём являются положительными конечными числами.
    function validAnswer(result) {
        return result && [result.surface, result.volume].every(
            value => Number.isFinite(value) && value > 0);
    }

    // Обновляет статус и отображает сохранённый результат.
    function render(message, error = false) {
        status.textContent = message;
        status.classList.toggle("error", error);
        values.hidden = !answer;
        if (answer) {
            surface.textContent = numberFormat.format(answer.surface);
            volume.textContent = numberFormat.format(answer.volume);
        }
    }

    // Сохраняет форму и соответствующий результат при пересоздании экрана.
    function save() {
        try {
            localStorage.setItem(strings.storage_key, JSON.stringify({
                inputs: fields.map(field => field.value),
                answer
            }));
        } catch (error) {
            // При недоступности хранилища расчёт продолжает работать.
        }
    }

    try {
        // Восстанавливаем сохранённые значения и проверяем результат.
        const saved = JSON.parse(localStorage.getItem(strings.storage_key));
        if (Array.isArray(saved?.inputs) && saved.inputs.length === fields.length) {
            fields.forEach((field, index) => {
                if (typeof saved.inputs[index] === "string") {
                    field.value = saved.inputs[index];
                }
            });
            if (validAnswer(saved.answer)) answer = saved.answer;
        }
    } catch (error) {
        // При повреждении сохранённых данных форма остаётся пустой.
    }
    render(answer ? strings.done : strings.ready);
    calculate.disabled = false;

    // Сбрасывает результат после изменения размеров.
    form.addEventListener("input", event => {
        event.target.removeAttribute("aria-invalid");
        answer = null;
        render(strings.ready);
        save();
    });

    // Проверяет размеры, отправляет запрос и обрабатывает ответ.
    form.addEventListener("submit", event => {
        event.preventDefault();
        if (calculate.disabled) return;
        answer = null;
        save();
        // Проверяем заполнение, формат и диапазон размеров; формируем тело POST.
        const body = new URLSearchParams();
        for (const field of fields) field.removeAttribute("aria-invalid");
        for (const field of fields) {
            const text = field.value.trim();
            let error;
            if (!text) {
                error = strings.missing;
            } else if (!/^-?(?:\d+(?:[.,]\d+)?|[.,]\d+)$/.test(text)) {
                error = strings.format;
            } else {
                const number = Number(text.replace(",", "."));
                if (number <= 0 || number > 1_000_000) error = strings.range;
                else body.set(field.name, String(number));
            }
            if (error) {
                field.setAttribute("aria-invalid", "true");
                render(error, true);
                return;
            }
        }

        // Блокируем редактирование и повторную отправку до получения ответа.
        calculate.disabled = true;
        fields.forEach(field => { field.readOnly = true; field.blur(); });
        render(strings.waiting);
        // jQuery отправляет асинхронный POST и ограничивает ожидание восемью секундами.
        $.ajax({
            url: strings.endpoint,
            method: strings.method,
            data: body.toString(),
            dataType: "json",
            timeout: 8000
        }).done(payload => {
            // Проверяем JSON сервера, отображаем и сохраняем результат.
            if (payload?.ok !== true || !validAnswer(payload.res)) {
                render(strings.response_error, true);
                return;
            }
            answer = payload.res;
            render(strings.done);
            save();
        }).fail((response, status) => {
            // Различаем HTTP-ошибку, тайм-аут, некорректный JSON и отсутствие связи.
            const message = status === "timeout" ? strings.timeout
                    : response.status >= 400 ? strings.http_error.replace("{code}", response.status)
                    : status === "parsererror" ? strings.response_error
                    : strings.network_error;
            render(message, true);
        }).always(() => {
            // Разблокируем форму при любом исходе запроса.
            fields.forEach(field => { field.readOnly = false; });
            calculate.disabled = false;
        });
    });
}

start();
