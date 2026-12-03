"""Репозиторий чтения и записи товаров и журнала в отдельных CSV-файлах."""

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Sequence

from .entities import GoodsItem, LedgerEntry, to_decimal


DEFAULT_STORAGE_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_GOODS_CSV = DEFAULT_STORAGE_DIR / "goods.csv"
DEFAULT_HISTORY_CSV = DEFAULT_STORAGE_DIR / "history.csv"

GOODS_COLUMNS: tuple[str, ...] = (
    "article",
    "title",
    "category",
    "brand",
    "unit_price",
    "stock_qty",
    "unit",
    "received_on",
    "min_level",
    "line_total",
)

HISTORY_COLUMNS: tuple[str, ...] = (
    "entry_id",
    "event_date",
    "article",
    "title",
    "action",
    "amount",
    "unit",
    "balance_after",
)


class CsvStorageError(RuntimeError):
    """Ошибка чтения или записи CSV-хранилища."""


class CsvRepository:
    """Управляет сохранением и восстановлением товаров и истории в двух CSV-файлах."""

    def __init__(
        self,
        goods_path: str | Path = DEFAULT_GOODS_CSV,
        history_path: str | Path = DEFAULT_HISTORY_CSV,
    ) -> None:
        self.goods_path = Path(goods_path)
        self.history_path = Path(history_path)

    def save_goods(self, items: Sequence[GoodsItem]) -> None:
        """Сохраняет список товаров в goods.csv (UTF-8 с BOM)."""
        try:
            self.goods_path.parent.mkdir(parents=True, exist_ok=True)
            with self.goods_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=GOODS_COLUMNS, delimiter=",")
                writer.writeheader()
                for item in items:
                    writer.writerow(
                        {
                            "article": item.article,
                            "title": item.title,
                            "category": item.category,
                            "brand": item.brand,
                            "unit_price": str(item.unit_price),
                            "stock_qty": str(item.stock_qty),
                            "unit": item.unit,
                            "received_on": item.received_on,
                            "min_level": str(item.min_level),
                            "line_total": str(item.line_total),
                        }
                    )
        except (OSError, csv.Error, ValueError) as exc:
            raise CsvStorageError(
                f"Не удалось записать файл товаров «{self.goods_path}»: {exc}"
            ) from exc

    def load_goods(self) -> list[GoodsItem]:
        """Загружает товары из goods.csv с восстановлением остатков и пересчётом стоимости."""
        if not self.goods_path.exists():
            return []

        loaded: list[GoodsItem] = []
        try:
            with self.goods_path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, delimiter=",")
                if reader.fieldnames is None:
                    return []

                for row_idx, row in enumerate(reader, start=2):
                    if not row or not any((v or "").strip() for v in row.values()):
                        continue
                    try:
                        price = to_decimal((row.get("unit_price") or "0").strip(), 2)
                        qty = to_decimal((row.get("stock_qty") or "0").strip(), 3)
                        min_lvl = to_decimal((row.get("min_level") or "0").strip(), 3)
                    except (InvalidOperation, ValueError) as exc:
                        raise CsvStorageError(
                            f"Некорректные числовые данные в строке {row_idx} файла «{self.goods_path}»."
                        ) from exc

                    loaded.append(
                        GoodsItem(
                            article=(row.get("article") or "").strip(),
                            title=(row.get("title") or "").strip(),
                            category=(row.get("category") or "").strip(),
                            brand=(row.get("brand") or "").strip(),
                            unit_price=price,
                            stock_qty=qty,
                            unit=(row.get("unit") or "шт.").strip(),
                            received_on=(row.get("received_on") or "").strip(),
                            min_level=min_lvl,
                        )
                    )
        except CsvStorageError:
            raise
        except (OSError, csv.Error, UnicodeError) as exc:
            raise CsvStorageError(
                f"Не удалось прочитать файл товаров «{self.goods_path}»: {exc}"
            ) from exc

        return loaded

    def save_history(self, entries: Sequence[LedgerEntry]) -> None:
        """Сохраняет журнал операций в history.csv (UTF-8 с BOM)."""
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            with self.history_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=HISTORY_COLUMNS, delimiter=",")
                writer.writeheader()
                for entry in entries:
                    writer.writerow(
                        {
                            "entry_id": entry.entry_id,
                            "event_date": entry.event_date,
                            "article": entry.article,
                            "title": entry.title,
                            "action": entry.action,
                            "amount": str(entry.amount),
                            "unit": entry.unit,
                            "balance_after": str(entry.balance_after),
                        }
                    )
        except (OSError, csv.Error, ValueError) as exc:
            raise CsvStorageError(
                f"Не удалось записать файл журнала «{self.history_path}»: {exc}"
            ) from exc

    def load_history(self) -> list[LedgerEntry]:
        """Загружает журнал операций из history.csv."""
        if not self.history_path.exists():
            return []

        entries: list[LedgerEntry] = []
        try:
            with self.history_path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, delimiter=",")
                if reader.fieldnames is None:
                    return []

                for row_idx, row in enumerate(reader, start=2):
                    if not row or not any((v or "").strip() for v in row.values()):
                        continue
                    try:
                        entry_id = int((row.get("entry_id") or str(row_idx - 1)).strip())
                        amount = to_decimal((row.get("amount") or "0").strip(), 3)
                        balance = to_decimal((row.get("balance_after") or "0").strip(), 3)
                    except (InvalidOperation, ValueError) as exc:
                        raise CsvStorageError(
                            f"Некорректные числовые данные в строке {row_idx} файла «{self.history_path}»."
                        ) from exc

                    entries.append(
                        LedgerEntry(
                            entry_id=entry_id,
                            event_date=(row.get("event_date") or "").strip(),
                            article=(row.get("article") or "").strip(),
                            title=(row.get("title") or "").strip(),
                            action=(row.get("action") or "").strip(),
                            amount=amount,
                            unit=(row.get("unit") or "шт.").strip(),
                            balance_after=balance,
                        )
                    )
        except CsvStorageError:
            raise
        except (OSError, csv.Error, UnicodeError) as exc:
            raise CsvStorageError(
                f"Не удалось прочитать файл журнала «{self.history_path}»: {exc}"
            ) from exc

        return entries
