"""Сущности предметной области и константы для системы учёта товаров."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


DATE_FMT = "%d.%m.%Y"

GOODS_CATEGORIES: tuple[str, ...] = (
    "Продукты",
    "Бытовая техника",
    "Канцелярские товары",
    "Одежда",
    "Строительные материалы",
    "Другие товары",
)

MEASUREMENT_UNITS: tuple[str, ...] = (
    "шт.",
    "кг",
    "л",
    "уп.",
    "м",
    "компл.",
)

ACTION_ADDED = "Добавление"
ACTION_RECEIVED = "Поступление"
ACTION_DISPATCHED = "Расход"
ACTION_EDITED = "Изменение"
ACTION_REMOVED = "Удаление"

ALL_ACTIONS: tuple[str, ...] = (
    ACTION_ADDED,
    ACTION_RECEIVED,
    ACTION_DISPATCHED,
    ACTION_EDITED,
    ACTION_REMOVED,
)

STOCK_FILTERS: tuple[str, ...] = (
    "Любое наличие",
    "Есть на складе",
    "Ниже минимума",
    "Нет в наличии (0)",
)

SORT_MODES: tuple[str, ...] = (
    "По умолчанию",
    "По названию (А → Я)",
    "По названию (Я → А)",
    "По цене (сначала дешевле)",
    "По цене (сначала дороже)",
    "По количеству (меньше → больше)",
    "По количеству (больше → меньше)",
)


def to_decimal(value: str | int | float | Decimal, places: int = 2) -> Decimal:
    """Преобразует значение в Decimal с округлением HALF_UP."""
    quant = Decimal("1") if places == 0 else Decimal(f"1.{'0' * places}")
    return Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP)


def fmt_qty(value: Decimal) -> str:
    """Форматирует количество без лишних хвостовых нулей."""
    normalized = value.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    integer_part, _, frac_part = text.partition(".")
    grouped = f"{int(integer_part):,}".replace(",", " ")
    return f"{grouped}.{frac_part}" if frac_part else grouped


def fmt_currency(value: Decimal) -> str:
    """Форматирует сумму в тенге."""
    rounded = to_decimal(value, 2)
    if rounded == rounded.to_integral_value():
        return f"{int(rounded):,} ₸".replace(",", " ")
    integer_part = int(rounded)
    frac_part = f"{rounded - integer_part:.2f}"[2:]
    return f"{integer_part:,}.{frac_part} ₸".replace(",", " ")


@dataclass
class GoodsItem:
    """Товарная позиция на складе."""

    article: str
    title: str
    category: str
    brand: str
    unit_price: Decimal
    stock_qty: Decimal
    unit: str
    received_on: str
    min_level: Decimal

    @property
    def line_total(self) -> Decimal:
        """Общая стоимость позиции = цена × количество."""
        return to_decimal(self.unit_price * self.stock_qty, 2)

    @property
    def is_empty(self) -> bool:
        return self.stock_qty <= Decimal("0")

    @property
    def is_below_min(self) -> bool:
        return self.stock_qty < self.min_level

    @property
    def shortage(self) -> Decimal:
        if not self.is_below_min:
            return Decimal("0")
        return to_decimal(self.min_level - self.stock_qty, 3)

    def status_caption(self) -> str:
        if self.is_empty:
            return "Отсутствует"
        if self.is_below_min:
            return "Ниже минимума"
        return "Достаточно"

    def as_catalog_row(self) -> tuple[str, str, str, str, str, str, str]:
        """Возвращает 7 столбцов для таблицы товаров Treeview."""
        return (
            self.article,
            self.title,
            self.category,
            self.brand,
            fmt_currency(self.unit_price),
            f"{fmt_qty(self.stock_qty)} {self.unit}",
            fmt_currency(self.line_total),
        )


@dataclass
class LedgerEntry:
    """Запись в журнале складских операций."""

    entry_id: int
    event_date: str
    article: str
    title: str
    action: str
    amount: Decimal
    unit: str
    balance_after: Decimal

    def as_history_row(self) -> tuple[str, str, str, str, str, str]:
        """Возвращает 6 столбцов для таблицы журнала операций Treeview."""
        amount_text = f"{fmt_qty(self.amount)} {self.unit}"
        if self.action == ACTION_RECEIVED:
            amount_text = f"+{amount_text}"
        elif self.action == ACTION_DISPATCHED:
            amount_text = f"-{amount_text}"

        return (
            self.event_date,
            self.article,
            self.title,
            self.action,
            amount_text,
            f"{fmt_qty(self.balance_after)} {self.unit}",
        )
