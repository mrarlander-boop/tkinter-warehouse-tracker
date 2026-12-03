"""Главное окно приложения «Система учёта товаров» с горизонтальной формой и вкладками."""

from datetime import date
from decimal import Decimal
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .csv_store import (
    DEFAULT_GOODS_CSV,
    DEFAULT_HISTORY_CSV,
    CsvRepository,
    CsvStorageError,
)
from .entities import (
    ACTION_ADDED,
    ACTION_DISPATCHED,
    ACTION_EDITED,
    ACTION_RECEIVED,
    ACTION_REMOVED,
    ALL_ACTIONS,
    DATE_FMT,
    GOODS_CATEGORIES,
    MEASUREMENT_UNITS,
    SORT_MODES,
    STOCK_FILTERS,
    GoodsItem,
    fmt_currency,
    fmt_qty,
    to_decimal,
)
from .ledger import (
    LedgerInputError,
    WarehouseLedger,
    parse_decimal_field,
)
from .views import DocumentModal, ItemDetailsModal, StockMoveModal


APP_TITLE = "Система учёта товаров"
DEFAULT_WIDTH = 1180
DEFAULT_HEIGHT = 760
MIN_WIDTH = 900
MIN_HEIGHT = 650

BG_ROOT = "#FAF8F5"
BG_CARD = "#FFFFFF"
BG_HEADER = "#1E293B"
BG_FOOTER = "#EFECE6"
BG_TABLE_HEAD = "#E7E5E4"
BORDER = "#D6D3CD"

FG_PRIMARY = "#1C1917"
FG_SECONDARY = "#57534E"

ACCENT_GREEN = "#15803D"
ACCENT_GREEN_HOVER = "#166534"
ACCENT_SLATE = "#334155"
ACCENT_SLATE_HOVER = "#1E293B"
ACCENT_AMBER = "#B45309"
ACCENT_AMBER_HOVER = "#92400E"
ACCENT_RED = "#DC2626"
ACCENT_RED_HOVER = "#B91C1C"
ACCENT_NEUTRAL = "#E7E5E4"
ACCENT_NEUTRAL_HOVER = "#D6D3D1"

FONT_TITLE = ("Segoe UI", 14, "bold")
FONT_SECTION = ("Segoe UI", 9, "bold")
FONT_BASE = ("Segoe UI", 9)
FONT_BTN = ("Segoe UI", 9, "bold")
FONT_SMALL = ("Segoe UI", 8)


def setup_theme(root: tk.Tk) -> ttk.Style:
    """Настраивает тёплую светлую тему для виджетов ttk."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Warehouse.TNotebook",
        background=BG_ROOT,
        borderwidth=0,
    )
    style.configure(
        "Warehouse.TNotebook.Tab",
        background="#E7E5E4",
        foreground=FG_PRIMARY,
        font=FONT_SECTION,
        padding=(14, 6),
    )
    style.map(
        "Warehouse.TNotebook.Tab",
        background=[("selected", BG_CARD)],
        foreground=[("selected", ACCENT_GREEN)],
    )

    style.configure(
        "Warehouse.TCombobox",
        fieldbackground="#FFFFFF",
        background=ACCENT_NEUTRAL,
        foreground=FG_PRIMARY,
        bordercolor=BORDER,
        padding=3,
    )
    style.map(
        "Warehouse.TCombobox",
        fieldbackground=[("readonly", "#FFFFFF")],
        selectbackground=[("readonly", "#FFFFFF")],
        selectforeground=[("readonly", FG_PRIMARY)],
    )

    style.configure(
        "Warehouse.Treeview",
        background=BG_CARD,
        fieldbackground=BG_CARD,
        foreground=FG_PRIMARY,
        rowheight=25,
        font=FONT_BASE,
        bordercolor=BORDER,
    )
    style.configure(
        "Warehouse.Treeview.Heading",
        background=BG_TABLE_HEAD,
        foreground=FG_PRIMARY,
        font=FONT_SECTION,
        relief="flat",
        padding=(6, 5),
    )
    style.map(
        "Warehouse.Treeview",
        background=[("selected", "#D1FAE5")],
        foreground=[("selected", FG_PRIMARY)],
    )
    style.map(
        "Warehouse.Treeview.Heading",
        background=[("active", "#D6D3D1")],
    )
    return style


def center_main_window(root: tk.Tk, width: int, height: int) -> None:
    """Устанавливает размер главного окна и центрирует его на экране."""
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    final_w = min(width, max(MIN_WIDTH, sw - 40))
    final_h = min(height, max(MIN_HEIGHT, sh - 70))
    x = max(0, (sw - final_w) // 2)
    y = max(0, (sh - final_h) // 2)
    root.geometry(f"{final_w}x{final_h}+{x}+{y}")


def make_entry(
    parent: tk.Widget,
    var: tk.StringVar,
    width: int | None = None,
) -> tk.Entry:
    """Создаёт аккуратное поле Entry."""
    opts: dict = {
        "textvariable": var,
        "font": FONT_BASE,
        "bg": "#FFFFFF",
        "fg": FG_PRIMARY,
        "insertbackground": FG_PRIMARY,
        "relief": "solid",
        "bd": 1,
        "highlightthickness": 1,
        "highlightcolor": ACCENT_GREEN,
        "highlightbackground": BORDER,
    }
    if width is not None:
        opts["width"] = width
    return tk.Entry(parent, **opts)


class WarehouseWindow:
    """Главное окно приложения «Система учёта товаров»."""

    def __init__(
        self,
        root: tk.Tk,
        goods_csv: str | Path = DEFAULT_GOODS_CSV,
        history_csv: str | Path = DEFAULT_HISTORY_CSV,
    ) -> None:
        self.root = root
        self.repo = CsvRepository(goods_csv, history_csv)
        self.ledger = WarehouseLedger()
        self.editing_article: str | None = None

        # Переменные формы товара
        self.article_var = tk.StringVar()
        self.title_var = tk.StringVar()
        self.category_var = tk.StringVar(value="")
        self.brand_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.qty_var = tk.StringVar()
        self.unit_var = tk.StringVar(value="")
        self.date_var = tk.StringVar(value=date.today().strftime(DATE_FMT))
        self.min_level_var = tk.StringVar(value="5")
        self.line_cost_var = tk.StringVar(value="Стоимость позиции: 0 ₸")
        self.mode_hint_var = tk.StringVar(value="")

        # Переменные поиска, фильтрации и сортировки
        self.search_var = tk.StringVar()
        self.cat_filter_var = tk.StringVar(value="Все категории")
        self.stock_filter_var = tk.StringVar(value=STOCK_FILTERS[0])
        self.sort_var = tk.StringVar(value=SORT_MODES[0])
        self.history_action_filter_var = tk.StringVar(value="Все операции")

        # Переменные нижней панели сводки
        self.total_positions_var = tk.StringVar(value="Наименований: 0")
        self.total_units_var = tk.StringVar(value="Всего единиц: 0")
        self.total_value_var = tk.StringVar(value="Общая стоимость: 0 ₸")
        self.total_deficit_var = tk.StringVar(value="Ниже минимума: 0")
        self.shown_count_var = tk.StringVar(value="Показано: 0")

        self._setup_window()
        self._build_layout()
        self._connect_events()
        self.load_from_disk()

    def _setup_window(self) -> None:
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG_ROOT)
        self.root.minsize(MIN_WIDTH, MIN_HEIGHT)
        center_main_window(self.root, DEFAULT_WIDTH, DEFAULT_HEIGHT)
        self.style = setup_theme(self.root)

    def _build_layout(self) -> None:
        """Разделяет интерфейс на шапку, форму, панель поиска, вкладки и нижнюю сводку."""
        # 1. Верхняя шапка с быстрыми действиями
        self._build_top_bar()
        # 2. Нижняя панель итогов размещается ДО расширяемой области вкладок
        self._build_totals_footer()
        # 3. Горизонтальная форма добавления/редактирования товара
        self._build_product_form()
        # 4. Панель поиска, фильтрации и сортировки
        self._build_search_strip()
        # 5. Основная область с вкладками «Каталог товаров» и «Журнал операций»
        self._build_notebook_area()

    def _build_top_bar(self) -> None:
        bar = tk.Frame(self.root, bg=BG_HEADER, padx=14, pady=9)
        bar.pack(fill="x")

        tk.Label(
            bar,
            text=APP_TITLE,
            font=FONT_TITLE,
            bg=BG_HEADER,
            fg="#FFFFFF",
        ).pack(side="left")

        actions = tk.Frame(bar, bg=BG_HEADER)
        actions.pack(side="right")

        self.btn_report = tk.Button(
            actions,
            text="Отчёт",
            command=self.open_report_modal,
            font=FONT_BTN,
            bg="#0284C7",
            fg="#FFFFFF",
            activebackground="#0369A1",
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_report.pack(side="right", padx=(6, 0))

        self.btn_restock = tk.Button(
            actions,
            text="Список для закупки",
            command=self.open_restock_modal,
            font=FONT_BTN,
            bg="#475569",
            fg="#FFFFFF",
            activebackground="#334155",
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_restock.pack(side="right", padx=(6, 0))

        self.btn_dispatch = tk.Button(
            actions,
            text="Расход (-)",
            command=self.open_dispatch_modal,
            font=FONT_BTN,
            bg=ACCENT_AMBER,
            fg="#FFFFFF",
            activebackground=ACCENT_AMBER_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_dispatch.pack(side="right", padx=(6, 0))

        self.btn_receive = tk.Button(
            actions,
            text="Приход (+)",
            command=self.open_receive_modal,
            font=FONT_BTN,
            bg=ACCENT_GREEN,
            fg="#FFFFFF",
            activebackground=ACCENT_GREEN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_receive.pack(side="right", padx=(6, 0))

    def _build_product_form(self) -> None:
        form_box = tk.LabelFrame(
            self.root,
            text=" Регистрация и редактирование товара ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=FG_PRIMARY,
            relief="groove",
            bd=1,
            padx=10,
            pady=7,
        )
        form_box.pack(fill="x", padx=12, pady=(8, 6))

        for col in (1, 3, 5):
            form_box.columnconfigure(col, weight=1)

        # Строка 0: Артикул | Название | Категория | Производитель
        tk.Label(form_box, text="Артикул:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=0, column=0, sticky="w", padx=(0, 6), pady=3
        )
        self.article_entry = make_entry(form_box, self.article_var, width=14)
        self.article_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=3, ipady=1)

        tk.Label(form_box, text="Название:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=0, column=2, sticky="w", padx=(0, 6), pady=3
        )
        self.title_entry = make_entry(form_box, self.title_var, width=22)
        self.title_entry.grid(row=0, column=3, sticky="ew", padx=(0, 10), pady=3, ipady=1)

        tk.Label(form_box, text="Категория:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=0, column=4, sticky="w", padx=(0, 6), pady=3
        )
        self.category_combo = ttk.Combobox(
            form_box,
            textvariable=self.category_var,
            values=GOODS_CATEGORIES,
            state="readonly",
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        )
        self.category_combo.grid(row=0, column=5, sticky="ew", padx=(0, 10), pady=3)

        tk.Label(form_box, text="Производитель:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=0, column=6, sticky="w", padx=(0, 6), pady=3
        )
        self.brand_entry = make_entry(form_box, self.brand_var, width=18)
        self.brand_entry.grid(row=0, column=7, sticky="ew", pady=3, ipady=1)
        form_box.columnconfigure(7, weight=1)

        # Строка 1: Цена | Количество + Ед. | Мин. остаток | Дата поступления
        tk.Label(form_box, text="Цена (₸):*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=1, column=0, sticky="w", padx=(0, 6), pady=3
        )
        self.price_entry = make_entry(form_box, self.price_var, width=14)
        self.price_entry.grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=3, ipady=1)

        tk.Label(form_box, text="Кол-во / Ед.:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=1, column=2, sticky="w", padx=(0, 6), pady=3
        )
        qty_unit_box = tk.Frame(form_box, bg=BG_CARD)
        qty_unit_box.grid(row=1, column=3, sticky="ew", padx=(0, 10), pady=3)
        qty_unit_box.columnconfigure(0, weight=1)
        self.qty_entry = make_entry(qty_unit_box, self.qty_var, width=10)
        self.qty_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6), ipady=1)
        self.unit_combo = ttk.Combobox(
            qty_unit_box,
            textvariable=self.unit_var,
            values=MEASUREMENT_UNITS,
            state="readonly",
            width=7,
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        )
        self.unit_combo.grid(row=0, column=1)

        tk.Label(form_box, text="Мин. остаток:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=1, column=4, sticky="w", padx=(0, 6), pady=3
        )
        self.min_entry = make_entry(form_box, self.min_level_var, width=12)
        self.min_entry.grid(row=1, column=5, sticky="ew", padx=(0, 10), pady=3, ipady=1)

        tk.Label(form_box, text="Дата:*", font=FONT_BASE, bg=BG_CARD, fg=FG_PRIMARY).grid(
            row=1, column=6, sticky="w", padx=(0, 6), pady=3
        )
        date_wrap = tk.Frame(form_box, bg=BG_CARD)
        date_wrap.grid(row=1, column=7, sticky="ew", pady=3)
        date_wrap.columnconfigure(0, weight=1)
        self.date_entry = make_entry(date_wrap, self.date_var, width=12)
        self.date_entry.grid(row=0, column=0, sticky="ew", ipady=1)
        tk.Button(
            date_wrap,
            text="Сегодня",
            command=self.fill_today,
            font=FONT_SMALL,
            bg=ACCENT_NEUTRAL,
            fg=FG_PRIMARY,
            activebackground=ACCENT_NEUTRAL_HOVER,
            relief="flat",
            padx=7,
            pady=2,
            cursor="hand2",
        ).grid(row=0, column=1, padx=(5, 0))

        # Строка 2: расчёт стоимости позиции + кнопки «Добавить товар» и «Очистить»
        action_strip = tk.Frame(form_box, bg=BG_CARD)
        action_strip.grid(row=2, column=0, columnspan=8, sticky="ew", pady=(6, 0))

        tk.Label(
            action_strip,
            textvariable=self.line_cost_var,
            font=("Segoe UI", 10, "bold"),
            bg="#F0FDF4",
            fg=ACCENT_GREEN,
            padx=10,
            pady=4,
            relief="solid",
            bd=1,
        ).pack(side="left")

        tk.Label(
            action_strip,
            textvariable=self.mode_hint_var,
            font=FONT_SMALL,
            bg=BG_CARD,
            fg=ACCENT_AMBER,
        ).pack(side="left", padx=(12, 0))

        self.btn_clear_form = tk.Button(
            action_strip,
            text="Очистить",
            command=self.clear_form,
            font=FONT_BTN,
            bg=ACCENT_NEUTRAL,
            fg=FG_PRIMARY,
            activebackground=ACCENT_NEUTRAL_HOVER,
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        )
        self.btn_clear_form.pack(side="right", padx=(6, 0))

        self.btn_save_item = tk.Button(
            action_strip,
            text="Добавить товар",
            command=self.save_item_from_form,
            font=FONT_BTN,
            bg=ACCENT_GREEN,
            fg="#FFFFFF",
            activebackground=ACCENT_GREEN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=18,
            pady=5,
            cursor="hand2",
        )
        self.btn_save_item.pack(side="right")

    def _build_search_strip(self) -> None:
        strip = tk.LabelFrame(
            self.root,
            text=" Поиск, фильтрация и сортировка ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=FG_PRIMARY,
            relief="groove",
            bd=1,
            padx=10,
            pady=5,
        )
        strip.pack(fill="x", padx=12, pady=(0, 6))

        tk.Label(
            strip,
            text="Поиск (артикул / название / производитель):",
            font=FONT_BASE,
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(side="left", padx=(0, 6))

        self.search_entry = make_entry(strip, self.search_var, width=22)
        self.search_entry.pack(side="left", padx=(0, 6), ipady=1)

        self.btn_search = tk.Button(
            strip,
            text="Найти",
            command=self.refresh_catalog,
            font=FONT_BTN,
            bg=ACCENT_SLATE,
            fg="#FFFFFF",
            activebackground=ACCENT_SLATE_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        )
        self.btn_search.pack(side="left", padx=(0, 10))

        ttk.Combobox(
            strip,
            textvariable=self.cat_filter_var,
            values=("Все категории", *GOODS_CATEGORIES),
            state="readonly",
            width=19,
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        ).pack(side="left", padx=(0, 6))

        ttk.Combobox(
            strip,
            textvariable=self.stock_filter_var,
            values=STOCK_FILTERS,
            state="readonly",
            width=16,
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        ).pack(side="left", padx=(0, 6))

        ttk.Combobox(
            strip,
            textvariable=self.sort_var,
            values=SORT_MODES,
            state="readonly",
            width=24,
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        ).pack(side="left", padx=(0, 8))

        self.btn_show_all = tk.Button(
            strip,
            text="Показать все товары",
            command=self.reset_filters,
            font=FONT_BTN,
            bg=ACCENT_NEUTRAL,
            fg=FG_PRIMARY,
            activebackground=ACCENT_NEUTRAL_HOVER,
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        )
        self.btn_show_all.pack(side="right")

    def _build_notebook_area(self) -> None:
        self.notebook = ttk.Notebook(self.root, style="Warehouse.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        # --- Вкладка 1: Каталог товаров ---
        catalog_tab = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(catalog_tab, text="  Каталог товаров  ")

        # Панель действий по выбранному товару (side="bottom")
        cat_actions = tk.Frame(catalog_tab, bg=BG_CARD)
        cat_actions.pack(side="bottom", fill="x", pady=(8, 0))

        self.btn_details = tk.Button(
            cat_actions,
            text="Подробности",
            command=self.open_details_modal,
            font=FONT_BTN,
            bg=ACCENT_NEUTRAL,
            fg=FG_PRIMARY,
            activebackground=ACCENT_NEUTRAL_HOVER,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.btn_details.pack(side="left", padx=(0, 6))

        self.btn_edit = tk.Button(
            cat_actions,
            text="Изменить товар",
            command=self.load_selected_for_edit,
            font=FONT_BTN,
            bg=ACCENT_SLATE,
            fg="#FFFFFF",
            activebackground=ACCENT_SLATE_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.btn_edit.pack(side="left", padx=(0, 6))

        self.btn_delete = tk.Button(
            cat_actions,
            text="Удалить товар",
            command=self.delete_selected_item,
            font=FONT_BTN,
            bg=ACCENT_RED,
            fg="#FFFFFF",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.btn_delete.pack(side="left", padx=(0, 6))

        tk.Label(
            cat_actions,
            text="Красным выделены товары с остатком ниже минимального · Двойной клик — подробности",
            font=FONT_SMALL,
            bg=BG_CARD,
            fg=FG_SECONDARY,
        ).pack(side="left", padx=(12, 0))

        tk.Label(
            cat_actions,
            textvariable=self.shown_count_var,
            font=FONT_SMALL,
            bg=BG_CARD,
            fg=FG_SECONDARY,
        ).pack(side="right")

        cat_table_wrap = tk.Frame(catalog_tab, bg=BG_CARD)
        cat_table_wrap.pack(fill="both", expand=True)
        cat_table_wrap.rowconfigure(0, weight=1)
        cat_table_wrap.columnconfigure(0, weight=1)

        self.catalog_tree = ttk.Treeview(
            cat_table_wrap,
            columns=("article", "title", "category", "brand", "price", "qty", "total"),
            show="headings",
            selectmode="browse",
            style="Warehouse.Treeview",
        )
        for cid, caption, width, anchor, stretch in (
            ("article", "Артикул", 110, "center", False),
            ("title", "Название", 240, "w", True),
            ("category", "Категория", 170, "w", True),
            ("brand", "Производитель", 160, "w", True),
            ("price", "Цена", 115, "e", False),
            ("qty", "Количество", 120, "e", False),
            ("total", "Стоимость", 135, "e", False),
        ):
            self.catalog_tree.heading(cid, text=caption, anchor=anchor)
            self.catalog_tree.column(
                cid, width=width, minwidth=70, anchor=anchor, stretch=stretch
            )

        self.catalog_tree.tag_configure("row_even", background="#FFFFFF", foreground=FG_PRIMARY)
        self.catalog_tree.tag_configure("row_odd", background="#FAFAF9", foreground=FG_PRIMARY)
        self.catalog_tree.tag_configure("low_alert", background="#FEE2E2", foreground="#991B1B")
        self.catalog_tree.tag_configure("empty_alert", background="#FECACA", foreground="#7F1D1D")

        cy = ttk.Scrollbar(cat_table_wrap, orient="vertical", command=self.catalog_tree.yview)
        cx = ttk.Scrollbar(cat_table_wrap, orient="horizontal", command=self.catalog_tree.xview)
        self.catalog_tree.configure(yscrollcommand=cy.set, xscrollcommand=cx.set)
        self.catalog_tree.grid(row=0, column=0, sticky="nsew")
        cy.grid(row=0, column=1, sticky="ns")
        cx.grid(row=1, column=0, sticky="ew")

        # --- Вкладка 2: Журнал операций ---
        history_tab = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(history_tab, text="  Журнал операций  ")

        hist_top = tk.Frame(history_tab, bg=BG_CARD)
        hist_top.pack(fill="x", pady=(0, 6))
        tk.Label(
            hist_top,
            text="Фильтр по типу операции:",
            font=FONT_BASE,
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(side="left", padx=(0, 8))
        ttk.Combobox(
            hist_top,
            textvariable=self.history_action_filter_var,
            values=("Все операции", *ALL_ACTIONS),
            state="readonly",
            width=18,
            font=FONT_BASE,
            style="Warehouse.TCombobox",
        ).pack(side="left")

        hist_wrap = tk.Frame(history_tab, bg=BG_CARD)
        hist_wrap.pack(fill="both", expand=True)
        hist_wrap.rowconfigure(0, weight=1)
        hist_wrap.columnconfigure(0, weight=1)

        self.history_tree = ttk.Treeview(
            hist_wrap,
            columns=("date", "article", "title", "action", "amount", "balance"),
            show="headings",
            selectmode="browse",
            style="Warehouse.Treeview",
        )
        for cid, caption, width, anchor, stretch in (
            ("date", "Дата", 110, "center", False),
            ("article", "Артикул", 115, "center", False),
            ("title", "Название", 300, "w", True),
            ("action", "Операция", 145, "center", False),
            ("amount", "Количество", 130, "e", False),
            ("balance", "Остаток", 135, "e", False),
        ):
            self.history_tree.heading(cid, text=caption, anchor=anchor)
            self.history_tree.column(
                cid, width=width, minwidth=70, anchor=anchor, stretch=stretch
            )

        self.history_tree.tag_configure("act_add", background="#DCFCE7", foreground="#166534")
        self.history_tree.tag_configure("act_in", background="#DCFCE7", foreground="#166534")
        self.history_tree.tag_configure("act_out", background="#FEF3C7", foreground="#92400E")
        self.history_tree.tag_configure("act_edit", background="#DBEAFE", foreground="#1E3A8A")
        self.history_tree.tag_configure("act_del", background="#FEE2E2", foreground="#991B1B")

        hy = ttk.Scrollbar(hist_wrap, orient="vertical", command=self.history_tree.yview)
        hx = ttk.Scrollbar(hist_wrap, orient="horizontal", command=self.history_tree.xview)
        self.history_tree.configure(yscrollcommand=hy.set, xscrollcommand=hx.set)
        self.history_tree.grid(row=0, column=0, sticky="nsew")
        hy.grid(row=0, column=1, sticky="ns")
        hx.grid(row=1, column=0, sticky="ew")

    def _build_totals_footer(self) -> None:
        footer = tk.Frame(self.root, bg=BG_FOOTER, relief="raised", bd=1, padx=14, pady=7)
        footer.pack(side="bottom", fill="x")

        for var, fg_color in (
            (self.total_positions_var, FG_PRIMARY),
            (self.total_units_var, FG_PRIMARY),
            (self.total_value_var, ACCENT_GREEN),
        ):
            tk.Label(
                footer,
                textvariable=var,
                font=FONT_SECTION,
                bg=BG_FOOTER,
                fg=fg_color,
            ).pack(side="left", padx=(0, 22))

        self.deficit_footer_lbl = tk.Label(
            footer,
            textvariable=self.total_deficit_var,
            font=FONT_SECTION,
            bg=BG_FOOTER,
            fg=FG_SECONDARY,
        )
        self.deficit_footer_lbl.pack(side="right")

    def _connect_events(self) -> None:
        self.price_var.trace_add("write", self._update_line_preview)
        self.qty_var.trace_add("write", self._update_line_preview)

        self.search_entry.bind("<Return>", lambda _e: self.refresh_catalog())
        self.catalog_tree.bind("<Double-1>", lambda _e: self.open_details_modal())

        for var in (
            self.search_var,
            self.cat_filter_var,
            self.stock_filter_var,
            self.sort_var,
        ):
            var.trace_add("write", lambda *_a: self.refresh_catalog())

        self.history_action_filter_var.trace_add("write", lambda *_a: self.refresh_history())

    def load_from_disk(self) -> None:
        """Восстанавливает товары и журнал операций из двух CSV-файлов."""
        try:
            items = self.repo.load_goods()
        except CsvStorageError as exc:
            items = []
            messagebox.showerror("Ошибка загрузки товаров", str(exc))

        try:
            history = self.repo.load_history()
        except CsvStorageError as exc:
            history = []
            messagebox.showerror("Ошибка загрузки журнала", str(exc))

        self.ledger = WarehouseLedger(items=items, history=history)
        self.refresh_views()

    def _save_to_disk(self) -> bool:
        try:
            self.repo.save_goods(self.ledger.items)
            self.repo.save_history(self.ledger.history)
        except CsvStorageError as exc:
            messagebox.showerror("Ошибка сохранения данных", str(exc))
            return False
        return True

    def fill_today(self) -> None:
        self.date_var.set(date.today().strftime(DATE_FMT))

    def _update_line_preview(self, *_args: object) -> None:
        try:
            price = parse_decimal_field(self.price_var.get(), "Цена", allow_zero=True, places=2)
            qty = parse_decimal_field(self.qty_var.get(), "Количество", allow_zero=True, places=3)
            total = to_decimal(price * qty, 2)
            self.line_cost_var.set(f"Стоимость позиции: {fmt_currency(total)}")
        except LedgerInputError:
            self.line_cost_var.set("Стоимость позиции: 0 ₸")

    def save_item_from_form(self) -> bool:
        """Добавляет новый товар или сохраняет изменения существующего."""
        try:
            if self.editing_article is None:
                item = self.ledger.create_item(
                    article=self.article_var.get(),
                    title=self.title_var.get(),
                    category=self.category_var.get(),
                    brand=self.brand_var.get(),
                    price_raw=self.price_var.get(),
                    qty_raw=self.qty_var.get(),
                    unit=self.unit_var.get(),
                    received_on_raw=self.date_var.get(),
                    min_level_raw=self.min_level_var.get(),
                )
                title = "Товар добавлен"
                msg = (
                    f"Товар «{item.title}» ({item.article}) зарегистрирован.\n"
                    f"Стоимость позиции: {fmt_currency(item.line_total)}"
                )
            else:
                item = self.ledger.modify_item(
                    original_article=self.editing_article,
                    title=self.title_var.get(),
                    category=self.category_var.get(),
                    brand=self.brand_var.get(),
                    price_raw=self.price_var.get(),
                    qty_raw=self.qty_var.get(),
                    unit=self.unit_var.get(),
                    received_on_raw=self.date_var.get(),
                    min_level_raw=self.min_level_var.get(),
                )
                title = "Товар обновлён"
                msg = (
                    f"Изменения для «{item.title}» ({item.article}) сохранены.\n"
                    f"Новая стоимость позиции: {fmt_currency(item.line_total)}"
                )
        except LedgerInputError as exc:
            messagebox.showerror("Ошибка проверки данных", str(exc))
            return False

        self.refresh_views()
        self._save_to_disk()
        messagebox.showinfo(title, msg)
        if item.is_below_min:
            self._notify_low_stock(item)
        self.clear_form()
        return True

    def clear_form(self) -> None:
        self.editing_article = None
        self.mode_hint_var.set("")
        self.btn_save_item.configure(text="Добавить товар", bg=ACCENT_GREEN)
        self.btn_clear_form.configure(text="Очистить")
        self.article_entry.configure(state="normal")

        self.article_var.set("")
        self.title_var.set("")
        self.category_var.set("")
        self.brand_var.set("")
        self.price_var.set("")
        self.qty_var.set("")
        self.unit_var.set("")
        self.date_var.set(date.today().strftime(DATE_FMT))
        self.min_level_var.set("5")
        self.line_cost_var.set("Стоимость позиции: 0 ₸")

    def _selected_item(self) -> GoodsItem | None:
        sel = self.catalog_tree.selection()
        if not sel:
            return None
        return self.ledger.find(sel[0])

    def load_selected_for_edit(self) -> bool:
        """Переносит выбранный в таблице товар в форму для редактирования."""
        item = self._selected_item()
        if item is None:
            messagebox.showwarning("Товар не выбран", "Выберите строку в каталоге товаров.")
            return False

        self.editing_article = item.article
        self.mode_hint_var.set(f"Редактирование: {item.article} — {item.title}")
        self.btn_save_item.configure(text="Сохранить изменения", bg=ACCENT_SLATE)
        self.btn_clear_form.configure(text="Отмена")

        self.article_entry.configure(state="normal")
        self.article_var.set(item.article)
        self.article_entry.configure(state="disabled")

        self.title_var.set(item.title)
        self.category_var.set(item.category)
        self.brand_var.set(item.brand)
        self.price_var.set(str(item.unit_price.normalize()))
        self.qty_var.set(str(item.stock_qty.normalize()))
        self.unit_var.set(item.unit)
        self.date_var.set(item.received_on)
        self.min_level_var.set(str(item.min_level.normalize()))
        self._update_line_preview()
        return True

    def delete_selected_item(self) -> bool:
        """Удаляет выбранный товар после подтверждения через messagebox.askyesno."""
        item = self._selected_item()
        if item is None:
            messagebox.showwarning("Товар не выбран", "Выберите товар в таблице для удаления.")
            return False

        if not messagebox.askyesno(
            "Подтверждение удаления",
            f"Удалить товар «{item.title}» (артикул {item.article}) из каталога?",
        ):
            return False

        try:
            self.ledger.remove_item(item.article)
        except LedgerInputError as exc:
            messagebox.showerror("Ошибка удаления", str(exc))
            return False

        if self.editing_article and self.editing_article.casefold() == item.article.casefold():
            self.clear_form()

        self.refresh_views()
        self._save_to_disk()
        return True

    def open_receive_modal(self) -> StockMoveModal | None:
        if not self.ledger.items:
            messagebox.showwarning("Каталог пуст", "Сначала добавьте хотя бы один товар.")
            return None
        current = self._selected_item()
        return StockMoveModal(
            self.root,
            self.ledger.items,
            current.article if current else None,
            direction="receive",
            on_commit=self.commit_receive,
        )

    def open_dispatch_modal(self) -> StockMoveModal | None:
        if not self.ledger.items:
            messagebox.showwarning("Каталог пуст", "Сначала добавьте хотя бы один товар.")
            return None
        current = self._selected_item()
        return StockMoveModal(
            self.root,
            self.ledger.items,
            current.article if current else None,
            direction="dispatch",
            on_commit=self.commit_dispatch,
        )

    def commit_receive(self, article: str, amount_raw: str, event_date_raw: str) -> bool:
        try:
            item = self.ledger.receive_stock(article, amount_raw, event_date_raw)
        except LedgerInputError as exc:
            messagebox.showerror("Ошибка прихода", str(exc))
            return False

        self.refresh_views()
        self._save_to_disk()
        messagebox.showinfo(
            "Приход проведён",
            f"Остаток товара «{item.title}» увеличен до {fmt_qty(item.stock_qty)} {item.unit}.",
        )
        return True

    def commit_dispatch(self, article: str, amount_raw: str, event_date_raw: str) -> bool:
        try:
            item = self.ledger.dispatch_stock(article, amount_raw, event_date_raw)
        except LedgerInputError as exc:
            messagebox.showerror("Ошибка расхода", str(exc))
            return False

        self.refresh_views()
        self._save_to_disk()
        if item.is_below_min:
            self._notify_low_stock(item)
        else:
            messagebox.showinfo(
                "Расход проведён",
                f"Новый остаток товара «{item.title}»: {fmt_qty(item.stock_qty)} {item.unit}.",
            )
        return True

    def _notify_low_stock(self, item: GoodsItem) -> None:
        messagebox.showwarning(
            "Остаток ниже минимума",
            f"Товар «{item.title}» ({item.article}) опустился ниже минимального запаса!\n\n"
            f"Текущий остаток: {fmt_qty(item.stock_qty)} {item.unit}\n"
            f"Минимальный запас: {fmt_qty(item.min_level)} {item.unit}\n"
            f"Необходимо докупить: {fmt_qty(item.shortage)} {item.unit}",
        )

    def open_details_modal(self) -> ItemDetailsModal | None:
        item = self._selected_item()
        if item is None:
            messagebox.showwarning("Товар не выбран", "Выберите товар для просмотра подробностей.")
            return None
        recent = self.ledger.recent_history_for(item.article)
        return ItemDetailsModal(self.root, item, recent)

    def open_restock_modal(self) -> DocumentModal:
        text = self.ledger.build_restock_list()
        return DocumentModal(
            self.root,
            title="Список для закупки",
            heading="Товары ниже минимального остатка",
            body_text=text,
            suggested_file="restock_list.txt",
        )

    def open_report_modal(self) -> DocumentModal:
        text = self.ledger.build_summary_report()
        return DocumentModal(
            self.root,
            title="Отчёт по складу",
            heading="Сводный текстовый отчёт",
            body_text=text,
            suggested_file="warehouse_report.txt",
        )

    def reset_filters(self) -> None:
        self.search_var.set("")
        self.cat_filter_var.set("Все категории")
        self.stock_filter_var.set(STOCK_FILTERS[0])
        self.sort_var.set(SORT_MODES[0])
        self.refresh_catalog()

    def refresh_views(self) -> None:
        self.refresh_totals()
        self.refresh_catalog()
        self.refresh_history()

    def refresh_totals(self) -> None:
        totals = self.ledger.compute_totals()
        self.total_positions_var.set(f"Наименований: {totals.positions_count}")
        self.total_units_var.set(f"Всего единиц: {fmt_qty(totals.units_total)}")
        self.total_value_var.set(f"Общая стоимость: {fmt_currency(totals.inventory_value)}")
        self.total_deficit_var.set(
            f"Ниже минимума: {totals.below_min_count} (отсутствуют: {totals.zero_stock_count})"
        )
        self.deficit_footer_lbl.configure(
            fg=ACCENT_RED if totals.below_min_count > 0 else FG_SECONDARY
        )

    def refresh_catalog(self) -> None:
        selected = self.catalog_tree.selection()
        selected_art = selected[0] if selected else None

        for iid in self.catalog_tree.get_children():
            self.catalog_tree.delete(iid)

        visible = self.ledger.query_items(
            search_text=self.search_var.get(),
            category_filter=self.cat_filter_var.get(),
            stock_filter=self.stock_filter_var.get(),
            sort_mode=self.sort_var.get(),
        )
        for idx, item in enumerate(visible):
            if item.is_empty:
                tag = "empty_alert"
            elif item.is_below_min:
                tag = "low_alert"
            else:
                tag = "row_even" if idx % 2 == 0 else "row_odd"
            self.catalog_tree.insert(
                "",
                "end",
                iid=item.article,
                values=item.as_catalog_row(),
                tags=(tag,),
            )

        if selected_art and self.catalog_tree.exists(selected_art):
            self.catalog_tree.selection_set(selected_art)

        self.shown_count_var.set(f"Показано: {len(visible)} из {len(self.ledger.items)}")

    def refresh_history(self) -> None:
        for iid in self.history_tree.get_children():
            self.history_tree.delete(iid)

        action_filter = self.history_action_filter_var.get()
        tag_map = {
            ACTION_ADDED: "act_add",
            ACTION_RECEIVED: "act_in",
            ACTION_DISPATCHED: "act_out",
            ACTION_EDITED: "act_edit",
            ACTION_REMOVED: "act_del",
        }
        for entry in reversed(self.ledger.history):
            if action_filter != "Все операции" and entry.action != action_filter:
                continue
            self.history_tree.insert(
                "",
                "end",
                iid=str(entry.entry_id),
                values=entry.as_history_row(),
                tags=(tag_map.get(entry.action, "act_edit"),),
            )


def build_application(
    goods_csv: str | Path = DEFAULT_GOODS_CSV,
    history_csv: str | Path = DEFAULT_HISTORY_CSV,
) -> tuple[tk.Tk, WarehouseWindow]:
    """Создаёт и возвращает корневое окно Tk и контроллер приложения."""
    root = tk.Tk()
    window = WarehouseWindow(root, goods_csv=goods_csv, history_csv=history_csv)
    return root, window


def launch() -> None:
    """Запускает главный цикл приложения."""
    root, _win = build_application()
    root.mainloop()
