"""Всплывающие окна Toplevel: приход/расход, подробности товара, закупка и отчёт."""

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Sequence

from .entities import DATE_FMT, GoodsItem, LedgerEntry, fmt_currency, fmt_qty


PALETTE_BG = "#FAF8F5"
PALETTE_CARD = "#FFFFFF"
PALETTE_BORDER = "#D6D3CD"
PALETTE_TEXT = "#1C1917"
PALETTE_MUTED = "#57534E"
PALETTE_EMERALD = "#15803D"
PALETTE_EMERALD_DARK = "#166534"
PALETTE_AMBER = "#B45309"
PALETTE_AMBER_DARK = "#92400E"
PALETTE_SLATE = "#334155"
PALETTE_SLATE_DARK = "#1E293B"
PALETTE_NEUTRAL = "#E7E5E4"
PALETTE_NEUTRAL_DARK = "#D6D3D1"

FONT_HEADING = ("Segoe UI", 13, "bold")
FONT_BOLD = ("Segoe UI", 9, "bold")
FONT_BODY = ("Segoe UI", 9)
FONT_MONO = ("Consolas", 9)


def place_centered(win: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    """Размещает диалог по центру родительского окна."""
    win.update_idletasks()
    x = max(0, parent.winfo_rootx() + (parent.winfo_width() - width) // 2)
    y = max(0, parent.winfo_rooty() + (parent.winfo_height() - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")


class StockMoveModal(tk.Toplevel):
    """Окно Toplevel для проведения прихода или расхода товара."""

    def __init__(
        self,
        parent: tk.Tk,
        items: Sequence[GoodsItem],
        initial_article: str | None,
        direction: str,
        on_commit: Callable[[str, str, str], bool],
    ) -> None:
        super().__init__(parent)
        self._on_commit = on_commit
        self._by_label: dict[str, GoodsItem] = {}

        is_in = direction == "receive"
        heading = "Приход товара на склад" if is_in else "Расход / списание товара"
        btn_text = "Провести приход" if is_in else "Провести расход"
        btn_bg = PALETTE_EMERALD if is_in else PALETTE_AMBER
        btn_active = PALETTE_EMERALD_DARK if is_in else PALETTE_AMBER_DARK

        self.title(heading)
        self.configure(bg=PALETTE_BG)
        self.resizable(False, False)
        self.transient(parent)

        labels: list[str] = []
        default_label = ""
        for item in items:
            lbl = f"{item.article} — {item.title}"
            self._by_label[lbl] = item
            labels.append(lbl)
            if initial_article and item.article.casefold() == initial_article.casefold():
                default_label = lbl
        if not default_label and labels:
            default_label = labels[0]

        self.item_var = tk.StringVar(value=default_label)
        self.amount_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().strftime(DATE_FMT))
        self.balance_hint_var = tk.StringVar()

        # Нижняя панель кнопок размещается первой (side="bottom")
        footer = tk.Frame(self, bg=PALETTE_BG)
        footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))

        tk.Button(
            footer,
            text="Отмена",
            command=self.destroy,
            font=FONT_BOLD,
            bg=PALETTE_NEUTRAL,
            fg=PALETTE_TEXT,
            activebackground=PALETTE_NEUTRAL_DARK,
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            footer,
            text=btn_text,
            command=self._submit,
            font=FONT_BOLD,
            bg=btn_bg,
            fg="#FFFFFF",
            activebackground=btn_active,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        ).pack(side="right")

        tk.Label(
            self,
            text=heading,
            font=FONT_HEADING,
            bg=PALETTE_BG,
            fg=PALETTE_TEXT,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        card = tk.Frame(self, bg=PALETTE_CARD, relief="groove", bd=1, padx=14, pady=12)
        card.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        card.columnconfigure(1, weight=1)

        tk.Label(card, text="Товар:", font=FONT_BOLD, bg=PALETTE_CARD, fg=PALETTE_TEXT).grid(
            row=0, column=0, sticky="w", padx=(0, 10), pady=4
        )
        ttk.Combobox(
            card,
            textvariable=self.item_var,
            values=labels,
            state="readonly",
            font=FONT_BODY,
        ).grid(row=0, column=1, sticky="ew", pady=4)

        tk.Label(
            card,
            textvariable=self.balance_hint_var,
            font=FONT_BODY,
            bg="#F5F5F4",
            fg=PALETTE_TEXT,
            anchor="w",
            padx=8,
            pady=5,
            relief="solid",
            bd=1,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))

        tk.Label(card, text="Количество:", font=FONT_BOLD, bg=PALETTE_CARD, fg=PALETTE_TEXT).grid(
            row=2, column=0, sticky="w", padx=(0, 10), pady=4
        )
        self.amount_entry = tk.Entry(
            card,
            textvariable=self.amount_var,
            font=FONT_BODY,
            relief="solid",
            bd=1,
            bg="#FFFFFF",
        )
        self.amount_entry.grid(row=2, column=1, sticky="ew", pady=4, ipady=2)

        tk.Label(card, text="Дата (ДД.ММ.ГГГГ):", font=FONT_BOLD, bg=PALETTE_CARD, fg=PALETTE_TEXT).grid(
            row=3, column=0, sticky="w", padx=(0, 10), pady=4
        )
        tk.Entry(
            card,
            textvariable=self.date_var,
            font=FONT_BODY,
            relief="solid",
            bd=1,
            bg="#FFFFFF",
        ).grid(row=3, column=1, sticky="ew", pady=4, ipady=2)

        self.item_var.trace_add("write", self._refresh_hint)
        self._refresh_hint()

        place_centered(self, parent, 510, 315)
        self.grab_set()
        self.amount_entry.focus_set()

    def _refresh_hint(self, *_args: object) -> None:
        item = self._by_label.get(self.item_var.get())
        if item is None:
            self.balance_hint_var.set("Выберите товар из списка")
            return
        self.balance_hint_var.set(
            f"Остаток: {fmt_qty(item.stock_qty)} {item.unit}  ·  "
            f"Минимум: {fmt_qty(item.min_level)} {item.unit}  ·  "
            f"Цена: {fmt_currency(item.unit_price)}"
        )

    def _submit(self) -> None:
        item = self._by_label.get(self.item_var.get())
        if item is None:
            messagebox.showerror("Ошибка", "Выберите товар из списка.", parent=self)
            return
        if self._on_commit(item.article, self.amount_var.get(), self.date_var.get()):
            self.destroy()


class ItemDetailsModal(tk.Toplevel):
    """Окно Toplevel с полной карточкой товара и последними операциями."""

    def __init__(
        self,
        parent: tk.Tk,
        item: GoodsItem,
        recent_entries: Sequence[LedgerEntry],
    ) -> None:
        super().__init__(parent)
        self.title(f"Карточка товара — {item.article}")
        self.configure(bg=PALETTE_BG)
        self.transient(parent)

        footer = tk.Frame(self, bg=PALETTE_BG)
        footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))
        tk.Button(
            footer,
            text="Закрыть",
            command=self.destroy,
            font=FONT_BOLD,
            bg=PALETTE_SLATE,
            fg="#FFFFFF",
            activebackground=PALETTE_SLATE_DARK,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=18,
            pady=6,
            cursor="hand2",
        ).pack(side="right")

        header = tk.Frame(self, bg=PALETTE_BG)
        header.pack(fill="x", padx=16, pady=(12, 8))
        tk.Label(
            header,
            text=f"{item.title} [{item.article}]",
            font=FONT_HEADING,
            bg=PALETTE_BG,
            fg=PALETTE_TEXT,
        ).pack(side="left")

        badge_bg = "#FEE2E2" if item.is_below_min else "#DCFCE7"
        badge_fg = "#991B1B" if item.is_below_min else "#166534"
        tk.Label(
            header,
            text=f"  {item.status_caption()}  ",
            font=FONT_BOLD,
            bg=badge_bg,
            fg=badge_fg,
            relief="solid",
            bd=1,
            pady=2,
        ).pack(side="right")

        card = tk.LabelFrame(
            self,
            text=" Подробные сведения ",
            font=FONT_BOLD,
            bg=PALETTE_CARD,
            fg=PALETTE_TEXT,
            padx=12,
            pady=8,
        )
        card.pack(fill="x", padx=16, pady=(0, 10))
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)

        grid_rows = (
            ("Артикул:", item.article, "Категория:", item.category),
            ("Производитель:", item.brand, "Дата поступления:", item.received_on),
            ("Цена за единицу:", fmt_currency(item.unit_price), "Стоимость позиции:", fmt_currency(item.line_total)),
            (
                "Текущий остаток:",
                f"{fmt_qty(item.stock_qty)} {item.unit}",
                "Минимальный запас:",
                f"{fmt_qty(item.min_level)} {item.unit}",
            ),
        )
        for r, (k1, v1, k2, v2) in enumerate(grid_rows):
            tk.Label(card, text=k1, font=FONT_BOLD, bg=PALETTE_CARD, fg=PALETTE_MUTED).grid(
                row=r, column=0, sticky="w", padx=(0, 8), pady=3
            )
            tk.Label(card, text=v1, font=FONT_BODY, bg=PALETTE_CARD, fg=PALETTE_TEXT).grid(
                row=r, column=1, sticky="w", padx=(0, 16), pady=3
            )
            tk.Label(card, text=k2, font=FONT_BOLD, bg=PALETTE_CARD, fg=PALETTE_MUTED).grid(
                row=r, column=2, sticky="w", padx=(0, 8), pady=3
            )
            tk.Label(card, text=v2, font=FONT_BODY, bg=PALETTE_CARD, fg=PALETTE_TEXT).grid(
                row=r, column=3, sticky="w", pady=3
            )

        hist_frame = tk.LabelFrame(
            self,
            text=" Последние операции ",
            font=FONT_BOLD,
            bg=PALETTE_CARD,
            fg=PALETTE_TEXT,
            padx=10,
            pady=8,
        )
        hist_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        hist_frame.rowconfigure(0, weight=1)
        hist_frame.columnconfigure(0, weight=1)

        tree = ttk.Treeview(
            hist_frame,
            columns=("date", "action", "amount", "balance"),
            show="headings",
            height=7,
        )
        for col_id, caption, width, anchor in (
            ("date", "Дата", 105, "center"),
            ("action", "Операция", 140, "center"),
            ("amount", "Количество", 135, "e"),
            ("balance", "Остаток", 135, "e"),
        ):
            tree.heading(col_id, text=caption, anchor=anchor)
            tree.column(col_id, width=width, anchor=anchor)

        for entry in recent_entries:
            row = entry.as_history_row()
            tree.insert("", "end", values=(row[0], row[3], row[4], row[5]))

        sb = ttk.Scrollbar(hist_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

        place_centered(self, parent, 660, 485)
        self.grab_set()


class DocumentModal(tk.Toplevel):
    """Окно Toplevel для отображения и сохранения текстового отчёта или заявки на закупку."""

    def __init__(
        self,
        parent: tk.Tk,
        title: str,
        heading: str,
        body_text: str,
        suggested_file: str,
    ) -> None:
        super().__init__(parent)
        self._body_text = body_text
        self._suggested_file = suggested_file

        self.title(title)
        self.configure(bg=PALETTE_BG)
        self.transient(parent)

        footer = tk.Frame(self, bg=PALETTE_BG)
        footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))

        tk.Button(
            footer,
            text="Закрыть",
            command=self.destroy,
            font=FONT_BOLD,
            bg=PALETTE_NEUTRAL,
            fg=PALETTE_TEXT,
            activebackground=PALETTE_NEUTRAL_DARK,
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            footer,
            text="Сохранить (.txt)",
            command=self._save_file,
            font=FONT_BOLD,
            bg=PALETTE_EMERALD,
            fg="#FFFFFF",
            activebackground=PALETTE_EMERALD_DARK,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        ).pack(side="right")

        tk.Label(
            self,
            text=heading,
            font=FONT_HEADING,
            bg=PALETTE_BG,
            fg=PALETTE_TEXT,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        box_wrap = tk.Frame(self, bg=PALETTE_CARD, relief="groove", bd=1)
        box_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        box_wrap.rowconfigure(0, weight=1)
        box_wrap.columnconfigure(0, weight=1)

        text_widget = tk.Text(
            box_wrap,
            font=FONT_MONO,
            bg="#FFFFFF",
            fg=PALETTE_TEXT,
            wrap="word",
            padx=10,
            pady=8,
            relief="flat",
        )
        text_widget.insert("1.0", body_text)
        text_widget.configure(state="disabled")

        sb = ttk.Scrollbar(box_wrap, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=sb.set)
        text_widget.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

        place_centered(self, parent, 700, 500)
        self.grab_set()

    def _save_file(self) -> None:
        destination = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранить документ",
            defaultextension=".txt",
            initialfile=self._suggested_file,
            filetypes=[("Текстовый файл (*.txt)", "*.txt"), ("Все файлы (*.*)", "*.*")],
        )
        if not destination:
            return
        try:
            Path(destination).write_text(self._body_text, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Ошибка записи", f"Не удалось сохранить файл:\n{exc}", parent=self)
            return
        messagebox.showinfo("Сохранено", f"Документ записан в файл:\n{destination}", parent=self)
