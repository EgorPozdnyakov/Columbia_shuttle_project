import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, font

BASE = Path(__file__).resolve().parent
CANVAS, WHITE, NAVY, TEXT = '#edf2f7', '#ffffff', '#101f34', '#142840'


def interpreter():
    local = BASE / '.venv' / 'Scripts' / 'python.exe'
    exe = local if local.exists() else Path(sys.executable)
    return str(exe.with_name('python.exe') if exe.name.lower() == 'pythonw.exe' else exe)


def frame(parent, bg=WHITE, inner_x=0, inner_y=0, **pack):
    widget = tk.Frame(parent, bg=bg, padx=inner_x, pady=inner_y)
    widget.pack(**pack)
    return widget


class Panel:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.running = False
        self.closing = False
        self.launch_widgets = []
        root.title('Columbia STS-1 — управление полётом')
        root.configure(bg=CANVAS)
        font.nametofont('TkDefaultFont').configure(family='Segoe UI', size=10)
        root.geometry('960x660')
        root.minsize(760, 620)
        self.configure_styles()
        body = frame(root, CANVAS, 16, 14, fill='both', expand=True)
        self.build_header(body)
        self.build_controls(body)
        self.build_log(body)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.after(100, self.poll)

    def configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('TButton', padding=(12, 8), font=('Segoe UI', 10))
        style.map('TButton', foreground=[('disabled', '#657185')])
        for name, bg, fg, active in (
            ('Action', '#1954bb', WHITE, '#16479d'),
            ('Secondary', '#edf3fa', TEXT, '#dfeafb'),
            ('Stop', '#fbeceb', '#8c252c', '#f7d8d9'),
        ):
            name += '.TButton'
            style.configure(name, background=bg, foreground=fg, bordercolor=bg)
            style.map(name, background=[('disabled', '#eff2f6'), ('pressed', active), ('active', active)])
        style.configure('Action.TButton', font=('Segoe UI', 10, 'bold'))

    def build_header(self, parent):
        header = frame(parent, NAVY, fill='x')
        title = frame(header, NAVY, 24, 21, side='left')
        tk.Label(title, text='Columbia STS-1', bg=NAVY, fg=WHITE, font=('Segoe UI', 28, 'bold')).pack(anchor='w')
        tk.Label(title, text='Запусти KSP и включи сервер kRPC.', bg=NAVY, fg='#c5d4e8').pack(anchor='w', pady=(4, 0))
        try:
            self.shuttle_photo = tk.PhotoImage(file=str(BASE / 'docs' / 'columbia_sts1.png'))
            tk.Label(header, image=self.shuttle_photo, bg=NAVY, bd=0).pack(side='right', padx=9, pady=9)
            tk.Label(header, text='Фото NASA', bg=NAVY, fg=WHITE,
                     font=('Segoe UI', 8)).place(relx=1, rely=1, x=-16, y=-16, anchor='se')
        except tk.TclError:
            self.shuttle_photo = None

    def button(self, row, text, callback, style='Secondary', padx=0, idle_only=True, side='left'):
        button = ttk.Button(row, text=text, command=callback, style=style + '.TButton')
        button.pack(side=side, padx=padx)
        if idle_only:
            self.launch_widgets.append(button)
        return button

    def build_controls(self, parent):
        controls = frame(parent, inner_x=14, inner_y=12, fill='x', pady=(12, 11))
        row = frame(controls, fill='x')
        self.button(row, 'Вывести на орбиту', self.start, 'Action')
        tk.Label(row, text='Время: 1×', bg=WHITE, fg='#486079').pack(side='left', padx=(14, 6))
        self.stop_button = self.button(row, 'Остановить', self.stop, 'Stop', padx=(10, 0), idle_only=False)
        self.button(row, 'Результаты', self.results, idle_only=False, side='right')
        self.update_buttons()

    def build_log(self, parent):
        journal = frame(parent, inner_x=14, inner_y=12, fill='both', expand=True)
        bar = frame(journal, fill='x', pady=(0, 9))
        tk.Label(bar, text='Журнал полёта', bg=WHITE, fg=TEXT, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.status = tk.StringVar(value='Готово')
        tk.Label(bar, textvariable=self.status, bg=WHITE, fg='#244d7a',
                 font=('Segoe UI', 10, 'bold')).pack(side='right')
        scrollbar = ttk.Scrollbar(journal)
        scrollbar.pack(side='right', fill='y')
        self.log = tk.Text(journal, wrap='word', font='TkFixedFont', state='disabled',
                           bg='#f6f9fc', fg=TEXT, relief='flat', highlightthickness=1,
                           highlightbackground='#d7e1ec', padx=11, pady=9, yscrollcommand=scrollbar.set)
        scrollbar.configure(command=self.log.yview)
        self.log.pack(fill='both', expand=True)

    def update_buttons(self):
        for widget in self.launch_widgets:
            widget.state(['disabled'] if self.running else ['!disabled'])
        self.stop_button.configure(state='normal' if self.running else 'disabled')

    def append(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    def command(self, module):
        path = BASE.joinpath(*module.split('.')).with_suffix('.py')
        if not path.exists():
            raise FileNotFoundError('Нет файла ' + str(path))
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
        flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        with subprocess.Popen([interpreter(), '-u', '-m', module], cwd=BASE, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              encoding='utf-8', errors='replace', creationflags=flags) as process:
            for line in process.stdout:
                self.events.put(line.rstrip())
            return process.wait()

    def work(self):
        code = 1
        try:
            code = self.command('autopilot.mission')
        except Exception as exc:
            code = 1
            self.events.put('Ошибка: ' + str(exc))
        finally:
            self.events.put(code)

    def start(self):
        if self.running:
            return
        try:
            (BASE / 'STOP').unlink(missing_ok=True)
        except OSError as exc:
            self.append('Не удалось подготовить запуск: ' + str(exc))
            return
        self.running = True
        self.update_buttons()
        self.status.set('Выполняется…')
        threading.Thread(target=self.work, daemon=False).start()

    def stop(self):
        if not self.running:
            return
        # Файл STOP позволяет контроллеру завершить работу с очисткой настроек.
        try:
            (BASE / 'STOP').write_text('stop requested by panel', encoding='utf-8')
        except OSError as exc:
            self.append('Не удалось отправить остановку: ' + str(exc))
            return
        self.status.set('Ожидаю завершения автопилота…')
        self.append('Отправлена остановка. Поставь KSP на паузу, если аппарат теряет устойчивость.')

    def poll(self):
        # Только этот метод читает очередь; рабочий поток добавляет сообщения.
        while not self.events.empty():
            value = self.events.get_nowait()
            if isinstance(value, str):
                self.append(value)
            else:  # Поток завершил выполнение.
                self.running = False
                self.update_buttons()
                self.status.set('Орбита подтверждена' if value == 0 else 'Проверь сообщение в журнале')
                if self.closing:
                    self.root.destroy()
                    return
        self.root.after(100, self.poll)

    def results(self):
        path = BASE / 'results'
        path.mkdir(exist_ok=True)
        if os.name == 'nt':
            os.startfile(path)

    def close(self):
        if not self.running:
            self.root.destroy()
            return
        self.closing = True
        self.stop()


if __name__ == '__main__':
    app = tk.Tk()
    Panel(app)
    app.mainloop()
