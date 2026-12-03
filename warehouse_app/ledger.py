"""Ядро бизнес-логики склада: валидация, CRUD, приход/расход, поиск, сортировка и отчёты."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .entities import (
    ACTION_ADDED,
    ACTION_DISPATCHED,
    ACTION_EDITED,
    ACTION_RECEIVED,
    ACTION_REMOVED,
    DATE_FMT,
    GOODS_CATEGORIES,
    MEASUREMENT_UNITS,
    GoodsItem,
    LedgerEntry,
    fmt_currency,
    fmt_qty,
    to_decimal,
)


class LedgerInputError(ValueError):
    """Ошибка некорректных данных формы или складской операции."""


class DuplicateArticleError(LedgerInputError):
    """Ошибка дублирования артикула товара."""


@dataclass(frozen=True)
class WarehouseTotals:
    """Сводные показатели склада."""

    positions_count: int
    units_total: Decimal
    inventory_value: Decimal
    below_min_count: int
    zero_stock_count: int


def parse_decimal_field(
    raw: str,
    label: str,
    *,
    allow_zero: bool = False,
    places: int = 3,
) -> Decimal:
    """Разбирает числовое поле с обработкой исключений try/except."""
    cleaned = raw.strip().replace(" ", "").replace(",", ".")
    if not cleaned:
        raise LedgerInputError(f"Поле «{label}» не заполнено.")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise LedgerInputError(f"Поле «{label}» должно содержать корректное число.") from exc

    if allow_zero:
        if value < Decimal("0"):
            raise LedgerInputError(f"Поле «{label}» не может быть меньше 0.")
    else:
        if value <= Decimal("0"):
            raise LedgerInputError(f"Поле «{label}» должно быть положительным числом.")

    return to_decimal(value, places)


def parse_date_field(raw: str, label: str = "Дата поступления") -> str:
    """Проверяет дату формата ДД.ММ.ГГГГ через try/except."""
    cleaned = raw.strip()
    if not cleaned:
        raise LedgerInputError(f"Поле «{label}» не заполнено.")
    try:
        parsed = datetime.strptime(cleaned, DATE_FMT).date()
    except ValueError as exc:
        raise LedgerInputError(
            f"Поле «{label}» должно соответствовать формату ДД.ММ.ГГГГ."
        ) from exc
    return parsed.strftime(DATE_FMT)


class WarehouseLedger:
    """Инкапсулирует каталог товаров, историю операций и аналитические расчёты."""

    def __init__(
        self,
        items: list[GoodsItem] | None = None,
        history: list[LedgerEntry] | None = None,
    ) -> None:
        self.items: list[GoodsItem] = list(items) if items else []
        self.history: list[LedgerEntry] = list(history) if history else []

    def find(self, article: str) -> GoodsItem | None:
        key = article.strip().casefold()
        for item in self.items:
            if item.article.casefold() == key:
                return item
        return None

    def _validate_item_fields(
        self,
        article: str,
        title: str,
        category: str,
        brand: str,
        price_raw: str,
        qty_raw: str,
        unit: str,
        received_on_raw: str,
        min_level_raw: str,
        *,
        editing_article: str | None = None,
    ) -> GoodsItem:
        art = article.strip()
        ttl = title.strip()
        cat = category.strip()
        brd = brand.strip()
        unt = unit.strip()

        if not art:
            raise LedgerInputError("Укажите артикул товара.")
        if not ttl:
            raise LedgerInputError("Укажите название товара.")
        if cat not in GOODS_CATEGORIES:
            raise LedgerInputError("Выберите категорию из выпадающего списка.")
        if not brd:
            raise LedgerInputError("Укажите производителя товара.")
        if unt not in MEASUREMENT_UNITS:
            raise LedgerInputError("Выберите единицу измерения из списка.")

        existing = self.find(art)
        if existing is not None:
            if editing_article is None or existing.article.casefold() != editing_article.casefold():
                raise DuplicateArticleError(
                    f"Артикул «{art}» уже зарегистрирован в каталоге."
                )

        price = parse_decimal_field(price_raw, "Цена", allow_zero=False, places=2)
        qty = parse_decimal_field(
            qty_raw,
            "Количество",
            allow_zero=editing_article is not None,
            places=3,
        )
        min_level = parse_decimal_field(
            min_level_raw,
            "Минимальный остаток",
            allow_zero=True,
            places=3,
        )
        received_on = parse_date_field(received_on_raw, "Дата поступления")

        return GoodsItem(
            article=art,
            title=ttl,
            category=cat,
            brand=brd,
            unit_price=price,
            stock_qty=qty,
            unit=unt,
            received_on=received_on,
            min_level=min_level,
        )

    def _append_history(
        self,
        article: str,
        title: str,
        action: str,
        amount: Decimal,
        unit: str,
        balance_after: Decimal,
        event_date: str | None = None,
    ) -> LedgerEntry:
        next_id = max((e.entry_id for e in self.history), default=0) + 1
        entry = LedgerEntry(
            entry_id=next_id,
            event_date=event_date or date.today().strftime(DATE_FMT),
            article=article,
            title=title,
            action=action,
            amount=amount,
            unit=unit,
            balance_after=balance_after,
        )
        self.history.append(entry)
        return entry

    def create_item(
        self,
        article: str,
        title: str,
        category: str,
        brand: str,
        price_raw: str,
        qty_raw: str,
        unit: str,
        received_on_raw: str,
        min_level_raw: str,
    ) -> GoodsItem:
        """Проверяет и добавляет новый товар в каталог и журнал операций."""
        item = self._validate_item_fields(
            article, title, category, brand, price_raw, qty_raw, unit, received_on_raw, min_level_raw
        )
        self.items.append(item)
        self._append_history(
            article=item.article,
            title=item.title,
            action=ACTION_ADDED,
            amount=item.stock_qty,
            unit=item.unit,
            balance_after=item.stock_qty,
            event_date=item.received_on,
        )
        return item

    def modify_item(
        self,
        original_article: str,
        title: str,
        category: str,
        brand: str,
        price_raw: str,
        qty_raw: str,
        unit: str,
        received_on_raw: str,
        min_level_raw: str,
    ) -> GoodsItem:
        """Изменяет параметры выбранного товара и пересчитывает стоимость."""
        target_index = None
        key = original_article.strip().casefold()
        for idx, current in enumerate(self.items):
            if current.article.casefold() == key:
                target_index = idx
                break

        if target_index is None:
            raise LedgerInputError("Товар для редактирования не найден.")

        updated = self._validate_item_fields(
            self.items[target_index].article,
            title,
            category,
            brand,
            price_raw,
            qty_raw,
            unit,
            received_on_raw,
            min_level_raw,
            editing_article=self.items[target_index].article,
        )
        self.items[target_index] = updated
        self._append_history(
            article=updated.article,
            title=updated.title,
            action=ACTION_EDITED,
            amount=updated.stock_qty,
            unit=updated.unit,
            balance_after=updated.stock_qty,
        )
        return updated

    def remove_item(self, article: str) -> GoodsItem:
        """Удаляет товар из каталога и фиксирует удаление в журнале."""
        key = article.strip().casefold()
        for idx, item in enumerate(self.items):
            if item.article.casefold() == key:
                removed = self.items.pop(idx)
                self._append_history(
                    article=removed.article,
                    title=removed.title,
                    action=ACTION_REMOVED,
                    amount=removed.stock_qty,
                    unit=removed.unit,
                    balance_after=Decimal("0"),
                )
                return removed
        raise LedgerInputError("Товар для удаления не найден.")

    def receive_stock(
        self,
        article: str,
        amount_raw: str,
        event_date_raw: str,
    ) -> GoodsItem:
        """Оформляет приход (поступление) товара на склад."""
        item = self.find(article)
        if item is None:
            raise LedgerInputError("Выбранный товар не найден на складе.")

        delta = parse_decimal_field(amount_raw, "Количество поступления", allow_zero=False)
        event_date = parse_date_field(event_date_raw, "Дата операции")

        item.stock_qty = to_decimal(item.stock_qty + delta, 3)
        self._append_history(
            article=item.article,
            title=item.title,
            action=ACTION_RECEIVED,
            amount=delta,
            unit=item.unit,
            balance_after=item.stock_qty,
            event_date=event_date,
        )
        return item

    def dispatch_stock(
        self,
        article: str,
        amount_raw: str,
        event_date_raw: str,
    ) -> GoodsItem:
        """Оформляет расход/продажу товара с запретом отрицательного остатка."""
        item = self.find(article)
        if item is None:
            raise LedgerInputError("Выбранный товар не найден на складе.")

        delta = parse_decimal_field(amount_raw, "Количество списания", allow_zero=False)
        event_date = parse_date_field(event_date_raw, "Дата операции")

        if delta > item.stock_qty:
            raise LedgerInputError(
                f"Невозможно списать {fmt_qty(delta)} {item.unit}: "
                f"на складе доступно только {fmt_qty(item.stock_qty)} {item.unit}.\n"
                "Отрицательный остаток запрещён."
            )

        item.stock_qty = to_decimal(item.stock_qty - delta, 3)
        self._append_history(
            article=item.article,
            title=item.title,
            action=ACTION_DISPATCHED,
            amount=delta,
            unit=item.unit,
            balance_after=item.stock_qty,
            event_date=event_date,
        )
        return item

    def compute_totals(self) -> WarehouseTotals:
        """Вычисляет общие показатели каталога."""
        units = sum((i.stock_qty for i in self.items), Decimal("0"))
        value = sum((i.line_total for i in self.items), Decimal("0"))
        below_min = sum(1 for i in self.items if i.is_below_min)
        zero_cnt = sum(1 for i in self.items if i.is_empty)
        return WarehouseTotals(
            positions_count=len(self.items),
            units_total=to_decimal(units, 3),
            inventory_value=to_decimal(value, 2),
            below_min_count=below_min,
            zero_stock_count=zero_cnt,
        )

    def query_items(
        self,
        search_text: str = "",
        category_filter: str = "Все категории",
        stock_filter: str = "Любое наличие",
        sort_mode: str = "По умолчанию",
    ) -> list[GoodsItem]:
        """Ищет по артикулу/названию/производителю, фильтрует и сортирует товары."""
        needle = search_text.strip().casefold()
        matched: list[GoodsItem] = []

        for item in self.items:
            if needle:
                in_art = needle in item.article.casefold()
                in_title = needle in item.title.casefold()
                in_brand = needle in item.brand.casefold()
                if not (in_art or in_title or in_brand):
                    continue

            if category_filter and category_filter != "Все категории":
                if item.category != category_filter:
                    continue

            if stock_filter == "Есть на складе" and item.is_empty:
                continue
            if stock_filter == "Ниже минимума" and not item.is_below_min:
                continue
            if stock_filter == "Нет в наличии (0)" and not item.is_empty:
                continue

            matched.append(item)

        if sort_mode == "По названию (А → Я)":
            matched.sort(key=lambda x: x.title.casefold())
        elif sort_mode == "По названию (Я → А)":
            matched.sort(key=lambda x: x.title.casefold(), reverse=True)
        elif sort_mode == "По цене (сначала дешевле)":
            matched.sort(key=lambda x: x.unit_price)
        elif sort_mode == "По цене (сначала дороже)":
            matched.sort(key=lambda x: x.unit_price, reverse=True)
        elif sort_mode == "По количеству (меньше → больше)":
            matched.sort(key=lambda x: x.stock_qty)
        elif sort_mode == "По количеству (больше → меньше)":
            matched.sort(key=lambda x: x.stock_qty, reverse=True)

        return matched

    def recent_history_for(self, article: str, limit: int = 15) -> list[LedgerEntry]:
        """Возвращает последние складские операции по конкретному артикулу."""
        key = article.strip().casefold()
        filtered = [e for e in self.history if e.article.casefold() == key]
        filtered.reverse()
        return filtered[:limit]

    def build_restock_list(self, generated_at: datetime | None = None) -> str:
        """Формирует список товаров для закупки (остаток ниже минимального)."""
        moment = (generated_at or datetime.now()).strftime("%d.%m.%Y %H:%M")
        deficit_items = [item for item in self.items if item.is_below_min]
        lines = [
            "ЗАЯВКА НА ЗАКУПКУ ТОВАРОВ",
            f"Сформировано: {moment}",
            "-" * 62,
        ]
        if not deficit_items:
            lines.append("Дефицитных позиций нет — все остатки в норме.")
            return "\n".join(lines) + "\n"

        est_sum = Decimal("0")
        for idx, item in enumerate(deficit_items, start=1):
            need = item.shortage
            cost = to_decimal(need * item.unit_price, 2)
            est_sum += cost
            lines.append(
                f"{idx}. {item.article} | {item.title} ({item.brand})\n"
                f"   В наличии: {fmt_qty(item.stock_qty)} {item.unit} · "
                f"Минимум: {fmt_qty(item.min_level)} {item.unit} · "
                f"Докупить: {fmt_qty(need)} {item.unit} (~{fmt_currency(cost)})"
            )
        lines.append("-" * 62)
        lines.append(f"Позиций в закупке: {len(deficit_items)}")
        lines.append(f"Ориентировочный бюджет: {fmt_currency(est_sum)}")
        return "\n".join(lines) + "\n"

    def build_summary_report(self, generated_at: datetime | None = None) -> str:
        """Формирует итоговый текстовый отчёт по складу."""
        moment = (generated_at or datetime.now()).strftime("%d.%m.%Y %H:%M")
        totals = self.compute_totals()
        low_only = [i for i in self.items if i.is_below_min and not i.is_empty]
        absent = [i for i in self.items if i.is_empty]

        lines = [
            "СВОДНЫЙ ОТЧЁТ ПО УЧЁТУ ТОВАРОВ",
            f"Дата формирования: {moment}",
            "=" * 62,
            f"Количество наименований : {totals.positions_count}",
            f"Общее количество единиц : {fmt_qty(totals.units_total)}",
            f"Общая стоимость склада  : {fmt_currency(totals.inventory_value)}",
            "=" * 62,
            "",
            f"[Товары с низким остатком (ниже минимума): {len(low_only)}]",
        ]
        if low_only:
            for idx, item in enumerate(low_only, start=1):
                lines.append(
                    f"  {idx}. [{item.article}] {item.title} — "
                    f"{fmt_qty(item.stock_qty)} / мин. {fmt_qty(item.min_level)} {item.unit}"
                )
        else:
            lines.append("  Отсутствуют.")

        lines.append("")
        lines.append(f"[Отсутствующие товары (остаток 0): {len(absent)}]")
        if absent:
            for idx, item in enumerate(absent, start=1):
                lines.append(
                    f"  {idx}. [{item.article}] {item.title} ({item.category}, {item.brand})"
                )
        else:
            lines.append("  Отсутствуют.")

        return "\n".join(lines) + "\n"
