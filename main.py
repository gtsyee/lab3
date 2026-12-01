"""Оконный интерфейс финансового калькулятора."""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, DecimalException
from tkinter import messagebox, ttk

from finance import InputError, deposit, loan, savings


MIN_WIDTH, MIN_HEIGHT = 760, 460
DEFAULT_SIZE = (960, 560)
MAX_WIDTH, MAX_HEIGHT = 4096, 2160
FONT = 'Segoe UI'


@dataclass(frozen=True)
class Mode:
    title: str
    fields: tuple[tuple[str, str, str], ...]
    results: tuple[str, str, str]
    note: str
    calculate: Callable[..., tuple[Decimal, Decimal, Decimal]]


COMMON_FIELDS = (
    ('rate', 'Ставка, % годовых', '12'),
    ('months', 'Срок, месяцев', '12'),
)
MODES = (
    Mode(
        'Вклад',
        (('principal', 'Сумма вклада, ₽', '100 000'), *COMMON_FIELDS),
        ('Сумма к концу срока', 'Начальная сумма', 'Начисленные проценты'),
        'С ежемесячной капитализацией и без пополнений.',
        deposit,
    ),
    Mode(
        'Кредит',
        (('principal', 'Сумма кредита, ₽', '100 000'), *COMMON_FIELDS),
        ('Ежемесячный платёж', 'Всего к выплате', 'Переплата'),
        'Аннуитет. Итог рассчитан по неокруглённому платежу.',
        loan,
    ),
    Mode(
        'Накопления',
        (('initial', 'Начальная сумма, ₽', '10 000'),
         ('contribution', 'Взнос в месяц, ₽', '5 000'), *COMMON_FIELDS),
        ('Сумма к концу срока', 'Всего внесено', 'Начисленные проценты'),
        'Проценты начисляются до взноса за текущий месяц.',
        savings,
    ),
)


def format_money(value: Decimal) -> str:
    return f'{value:,.2f}'.replace(',', '\u00a0').replace('.', ',') + '\u00a0₽'


class CalculationPage(ttk.Frame):
    """Одна вкладка с формой, обработкой ошибки и результатами."""

    def __init__(self, parent: ttk.Notebook, mode: Mode) -> None:
        super().__init__(parent, padding=12)
        self.mode = mode
        self.entries: dict[str, ttk.Entry] = {}
        self.variables: dict[str, tk.StringVar] = {}
        self.amounts: list[ttk.Label] = []
        self.error = tk.StringVar(self)
        self.invalid: ttk.Entry | None = None

        self.columnconfigure((0, 1), weight=1, uniform='panels')
        self.rowconfigure(0, weight=1)
        self._build_form()
        self._build_results()
        for variable in self.variables.values():
            variable.trace_add('write', self._clear_feedback)

    def _build_form(self) -> None:
        form = ttk.LabelFrame(self, text='Исходные данные', padding=14)
        form.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        form.columnconfigure(1, weight=1)
        for row, (key, title, default) in enumerate(self.mode.fields):
            ttk.Label(form, text=title).grid(row=row, column=0, sticky='w')
            variable = tk.StringVar(self, default)
            entry = ttk.Entry(form, textvariable=variable, width=12)
            entry.grid(row=row, column=1, sticky='ew', padx=(12, 0), pady=4)
            entry.bind('<Return>', lambda _event: self.show_result())
            self.variables[key] = variable
            self.entries[key] = entry

        buttons = ttk.Frame(form)
        buttons.grid(
            row=len(self.entries), columnspan=2, sticky='w', pady=(10, 4)
        )
        ttk.Button(buttons, text='Рассчитать', command=self.show_result,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(buttons, text='Сбросить', command=self.reset).pack(
            side='left', padx=8
        )
        error = ttk.Label(form, textvariable=self.error, style='Error.TLabel',
                          wraplength=275)
        error.grid(row=len(self.entries) + 1, columnspan=2, sticky='w')

    def _build_results(self) -> None:
        card = ttk.LabelFrame(self, text='Результат', padding=14)
        card.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        for title in self.mode.results:
            ttk.Label(card, text=title, style='Muted.TLabel').pack(anchor='w')
            amount = ttk.Label(card, text='—', style='Result.TLabel')
            amount.pack(anchor='w', pady=(2, 8))
            self.amounts.append(amount)
        ttk.Label(card, text=self.mode.note, style='Muted.TLabel',
                  wraplength=275).pack(anchor='w', pady=(4, 0))

    def _clear_feedback(self, *_trace_args: str) -> None:
        if self.invalid is not None:
            self.invalid.configure(style='TEntry')
            self.invalid = None
        self.error.set('')
        for amount in self.amounts:
            amount.configure(text='—', style='Result.TLabel')

    def show_result(self) -> None:
        self._clear_feedback()
        try:
            result = self.mode.calculate(**{
                key: value.get() for key, value in self.variables.items()
            })
        except InputError as error:
            self.invalid = self.entries[error.field]
            self.invalid.configure(style='Invalid.TEntry')
            self.invalid.focus_set()
            self.invalid.selection_range(0, tk.END)
            self.error.set(str(error))
        except DecimalException:
            self.error.set('Ошибка вычисления. Проверьте введённые числа.')
        else:
            for label, amount in zip(self.amounts, result):
                value = format_money(amount)
                style = 'Result.TLabel'
                if len(value) > 32:
                    style = 'LongResult.TLabel'
                elif len(value) > 20:
                    style = 'SmallResult.TLabel'
                label.configure(text=value, style=style)

    def reset(self) -> None:
        for variable in self.variables.values():
            variable.set('')
        next(iter(self.entries.values())).focus_set()

    def fill_example(self) -> None:
        for key, _, default in self.mode.fields:
            self.variables[key].set(default)


class SizeDialog(tk.Toplevel):
    """Диалог ввода размеров в пикселях с локальным сообщением об ошибке."""

    def __init__(self, parent: 'CalculatorApp') -> None:
        super().__init__(parent)
        self.parent = parent
        self.title('Размер окна')
        self.transient(parent)
        self.resizable(False, False)
        self.error = tk.StringVar(self)
        panel = ttk.Frame(self, padding=16)
        panel.pack(fill='both', expand=True)
        self.entries = []
        fields = [('Ширина, px', parent.winfo_width()),
                  ('Высота, px', parent.winfo_height())]
        for row, (title, size) in enumerate(fields):
            ttk.Label(panel, text=title).grid(row=row, column=0, sticky='w')
            entry = ttk.Entry(panel, width=12)
            entry.insert(0, str(size))
            entry.grid(row=row, column=1, sticky='ew', padx=(12, 0), pady=4)
            self.entries.append(entry)
        hint = ttk.Label(panel, text=f'Минимум {MIN_WIDTH} × {MIN_HEIGHT} px',
                         style='Muted.TLabel')
        hint.grid(row=2, columnspan=2, sticky='w', pady=(4, 0))
        error = ttk.Label(panel, textvariable=self.error, style='Error.TLabel',
                          wraplength=260)
        error.grid(row=3, columnspan=2, sticky='w')
        apply = ttk.Button(panel, text='Применить', command=self.apply,
                           style='Accent.TButton')
        apply.grid(row=4, column=0, pady=(8, 0), sticky='w')
        ttk.Button(panel, text='Отмена', command=self.destroy).grid(
            row=4, column=1, pady=(8, 0), sticky='e')
        self.bind('<Return>', lambda _event: self.apply())
        self.bind('<Escape>', lambda _event: self.destroy())
        self.wait_visibility()
        self.grab_set()
        self.entries[0].focus_set()
        self.entries[0].selection_range(0, tk.END)

    def apply(self) -> None:
        limits = [('Ширина', MIN_WIDTH, MAX_WIDTH),
                  ('Высота', MIN_HEIGHT, MAX_HEIGHT)]
        dimensions = []
        for entry, (label, low, high) in zip(self.entries, limits):
            try:
                raw = entry.get().strip()
                if not raw.isascii() or not raw.isdecimal() or len(raw) > 4:
                    raise ValueError
                size = int(raw)
                if not low <= size <= high:
                    raise ValueError
            except ValueError:
                self.error.set(f'{label} — целое число от {low} до {high} px.')
                entry.focus_set()
                entry.selection_range(0, tk.END)
                return
            dimensions.append(size)
        self.parent.resize_to(*dimensions)
        self.destroy()


class CalculatorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title('Финансовый калькулятор')
        self.geometry(f'{DEFAULT_SIZE[0]}x{DEFAULT_SIZE[1]}')
        self.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.maxsize(MAX_WIDTH, MAX_HEIGHT)
        self._configure_style()
        self._build_menu()

        body = ttk.Frame(self, padding=(18, 14, 18, 16))
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Финансовый калькулятор',
                  style='Heading.TLabel').pack(anchor='w', pady=(0, 10))
        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill='both', expand=True)
        for mode in MODES:
            page = CalculationPage(self.notebook, mode)
            self.notebook.add(page, text=mode.title)
        self.notebook.enable_traversal()
        self.bind('<F1>', lambda _event: self._show_help())

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('.', font=(FONT, 10),
                        background='#f6f8f9', foreground='#152c3b')
        style.configure('Heading.TLabel', font=(FONT, 21, 'bold'))
        style.configure('Result.TLabel', font=(FONT, 20, 'bold'))
        style.configure('SmallResult.TLabel', font=(FONT, 13, 'bold'))
        style.configure('LongResult.TLabel', font=(FONT, 9, 'bold'))
        style.configure('Muted.TLabel', foreground='#455e6e')
        style.configure('Error.TLabel', foreground='#963129')
        style.configure('Invalid.TEntry', fieldbackground='#fff0ed')
        style.map('Invalid.TEntry', fieldbackground=[('focus', '#fff0ed')])
        style.configure('TNotebook.Tab', padding=(12, 6))
        style.map('TNotebook.Tab', background=[('selected', '#dce9ef')])
        style.configure('TButton', padding=(8, 5))
        style.configure('Accent.TButton',
                        background='#1a536b', foreground='white')
        style.map('Accent.TButton', background=[('pressed', '#163f55'),
                                                ('active', '#215f79')])

    def _active_page(self) -> CalculationPage:
        return self.nametowidget(self.notebook.select())

    def resize_to(self, width: int, height: int) -> None:
        if self.state() == 'zoomed':
            self.state('normal')
        self.geometry(f'{width}x{height}')

    def _build_menu(self) -> None:
        menu = tk.Menu(self, tearoff=False)
        calculation = tk.Menu(menu, tearoff=False)
        calculation.add_command(
            label='Рассчитать',
            command=lambda: self._active_page().show_result(),
        )
        calculation.add_command(
            label='Заполнить пример',
            command=lambda: self._active_page().fill_example(),
        )
        calculation.add_command(
            label='Сбросить поля', command=lambda: self._active_page().reset()
        )
        calculation.add_separator()
        calculation.add_command(label='Выход', command=self.destroy)
        menu.add_cascade(label='Расчёт', menu=calculation)

        window = tk.Menu(menu, tearoff=False)
        for width, height in ((800, 500), DEFAULT_SIZE, (1120, 680)):
            window.add_command(
                label=f'{width} × {height}',
                command=lambda w=width, h=height: self.resize_to(w, h),
            )
        window.add_separator()
        window.add_command(label='Свой размер…',
                           command=lambda: SizeDialog(self))
        menu.add_cascade(label='Окно', menu=window)

        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label='Как пользоваться', accelerator='F1',
                              command=self._show_help)
        help_menu.add_command(label='О программе', command=self._show_about)
        menu.add_cascade(label='Справка', menu=help_menu)
        self.configure(menu=menu)

    def _show_help(self) -> None:
        messagebox.showinfo(
            'Как пользоваться',
            'Выберите вкладку, заполните поля и нажмите «Рассчитать». '
            'Суммы вводятся в рублях, ставка — в процентах годовых. '
            'Дробную часть можно отделять запятой или точкой.\n\n'
            'Модель предполагает постоянную ставку. Налоги, комиссии '
            'и досрочные платежи в расчёт не входят.',
            parent=self,
        )

    def _show_about(self) -> None:
        messagebox.showinfo(
            'О программе',
            'Финансовый калькулятор\nЛабораторная работа № 3, вариант № 26.',
            parent=self,
        )


if __name__ == '__main__':
    CalculatorApp().mainloop()
