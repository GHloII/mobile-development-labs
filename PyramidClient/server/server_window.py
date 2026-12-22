"""Local controls and live logs for the Lab 4 development server."""
from queue import Empty, SimpleQueue
from threading import Event, Thread
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText


# Открывает окно управления локальным PHP-сервисом и HTTPS-шлюзом.
def show_controls(php_path, serve):
    # Создаём окно управления со статусом и журналом.
    window = tk.Tk()
    window.title('Сервер лабораторной № 4')
    window.minsize(590, 360)
    toolbar = ttk.Frame(window, padding=12)
    toolbar.pack(fill=tk.X)
    status = tk.StringVar()
    ttk.Label(toolbar, textvariable=status).pack(side=tk.LEFT, padx=(0, 16))
    journal = ScrolledText(window, width=84, height=20, wrap=tk.WORD, state=tk.DISABLED)
    journal.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
    # Очередь безопасно передаёт сообщения из рабочего потока в интерфейс.
    messages = SimpleQueue()
    stop, ready = Event(), Event()
    worker = None
    closing = False

    # Запускает стенд в рабочем потоке и передаёт ошибки в журнал.
    def run():
        try:
            serve(php_path, stop, ready, messages.put)
        except (OSError, RuntimeError, ValueError) as error:
            messages.put(f'Ошибка запуска или работы сервера: {error}')

    # Запускает новый экземпляр после завершения предыдущего.
    def start():
        nonlocal worker
        stop.clear()
        ready.clear()
        worker = Thread(target=run)
        worker.start()
        start_button.state(['disabled'])
        stop_button.state(['!disabled'])

    # Останавливает сервер перед закрытием окна.
    def close():
        nonlocal closing
        closing = True
        stop.set()

    # Выводит новые сообщения и обновляет кнопки в потоке интерфейса.
    def refresh():
        # Забираем сообщения порциями и оставляем последние 500 строк журнала.
        lines = []
        for _ in range(200):
            try:
                lines.append(messages.get_nowait())
            except Empty:
                break
        if lines:
            journal.configure(state=tk.NORMAL)
            journal.insert(tk.END, '\n'.join(lines) + '\n')
            journal.delete('1.0', 'end - 501 lines')
            journal.see(tk.END)
            journal.configure(state=tk.DISABLED)

        # По состоянию рабочего потока обновляем кнопки и статус сервера.
        running = worker is not None and worker.is_alive()
        if closing and not running:
            window.destroy()
            return
        start_button.state(['disabled' if running else '!disabled'])
        stop_button.state(['!disabled' if running and not stop.is_set() else 'disabled'])
        if not running:
            status.set('Сервер остановлен')
        elif stop.is_set():
            status.set('Остановка…')
        elif ready.is_set():
            status.set('Сервер запущен')
        else:
            status.set('Запуск…')
        window.after(100, refresh)

    # Подключаем управление запуском, остановкой и закрытием окна.
    start_button = ttk.Button(toolbar, text='Запустить', command=start)
    start_button.pack(side=tk.LEFT, padx=(0, 8))
    stop_button = ttk.Button(toolbar, text='Остановить', command=stop.set)
    stop_button.pack(side=tk.LEFT)
    window.protocol('WM_DELETE_WINDOW', close)
    refresh()
    window.mainloop()
