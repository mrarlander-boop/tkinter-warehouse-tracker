"""Модульные тесты ядра WarehouseLedger: валидация, операции, поиск, сортировка и отчёты."""

from datetime import datetime
from decimal import Decimal
import unittest

from warehouse_app.entities import (
    ACTION_ADDED,
    ACTION_DISPATCHED,
    ACTION_EDITED,
    ACTION_RECEIVED,
    ACTION_REMOVED,
    GOODS_CATEGORIES,
)
from warehouse_app.ledger import (
    DuplicateArticleError,
    LedgerInputError,
    WarehouseLedger,
)


class TestWarehouseLedger(unittest.TestCase):
    """Тесты бизнес-логики учёта товаров."""

    def setUp(self) -> None:
        self.ledger = WarehouseLedger()

    def _add(
        self,
        article: str = "W-101",
        title: str = "Кофе в зёрнах",
        category: str = "Продукты",
        brand: str = "Lavazza",
        price: str = "4800",
        qty: str = "12",
        unit: str = "уп.",
        received: str = "03.12.2026",
        min_lvl: str = "5",
    ):
        return self.ledger.create_item(
            article, title, category, brand, price, qty, unit, received, min_lvl
        )

    def test_validation_and_unique_article(self) -> None:
        self.assertEqual(len(GOODS_CATEGORIES), 6)
        item = self._add()
        self.assertEqual(item.line_total, Decimal("57600.00"))

        with self.assertRaises(DuplicateArticleError):
            self._add(article="w-101")

        for bad_price in ("0", "-10", "нет"):
            with self.assertRaises(LedgerInputError):
                self._add(article="W-102", price=bad_price)

        for bad_qty in ("0", "-3", "abc"):
            with self.assertRaises(LedgerInputError):
                self._add(article="W-103", qty=bad_qty)

        with self.assertRaises(LedgerInputError):
            self._add(article="W-104", unit="")
        with self.assertRaises(LedgerInputError):
            self._add(article="W-105", received="2026-12-03")

    def test_receive_dispatch_modify_remove_and_history(self) -> None:
        self._add(price="1000", qty="10", min_lvl="4")
        self.assertEqual(self.ledger.history[-1].action, ACTION_ADDED)

        self.ledger.receive_stock("W-101", "5", "03.12.2026")
        self.assertEqual(self.ledger.find("W-101").stock_qty, Decimal("15.000"))
        self.assertEqual(self.ledger.history[-1].action, ACTION_RECEIVED)

        # Отрицательный остаток запрещён
        with self.assertRaises(LedgerInputError):
            self.ledger.dispatch_stock("W-101", "16", "03.12.2026")

        # Расход до уровня ниже минимального (15 - 12 = 3 < 4)
        updated = self.ledger.dispatch_stock("W-101", "12", "03.12.2026")
        self.assertEqual(updated.stock_qty, Decimal("3.000"))
        self.assertTrue(updated.is_below_min)
        self.assertEqual(updated.shortage, Decimal("1.000"))
        self.assertEqual(self.ledger.history[-1].action, ACTION_DISPATCHED)

        # Редактирование пересчитывает стоимость
        edited = self.ledger.modify_item(
            "W-101", "Кофе Арабика", "Продукты", "Lavazza", "1200", "3", "уп.", "03.12.2026", "4"
        )
        self.assertEqual(edited.line_total, Decimal("3600.00"))
        self.assertEqual(self.ledger.history[-1].action, ACTION_EDITED)
        self.assertEqual(len(self.ledger.recent_history_for("W-101")), 4)

        self.ledger.remove_item("W-101")
        self.assertEqual(len(self.ledger.items), 0)
        self.assertEqual(self.ledger.history[-1].action, ACTION_REMOVED)

    def test_query_sort_totals_restock_and_report(self) -> None:
        self._add(article="K-01", title="Тетрадь", category="Канцелярские товары", brand="ErichKrause", price="300", qty="40", unit="шт.", min_lvl="10")
        self._add(article="E-02", title="Пылесос", category="Бытовая техника", brand="LG", price="65000", qty="2", unit="шт.", min_lvl="5")
        self._add(article="C-03", title="Куртка", category="Одежда", brand="Zara", price="28000", qty="5", unit="шт.", min_lvl="3")
        self.ledger.dispatch_stock("C-03", "5", "03.12.2026")

        totals = self.ledger.compute_totals()
        self.assertEqual(totals.positions_count, 3)
        self.assertEqual(totals.units_total, Decimal("42.000"))
        self.assertEqual(totals.inventory_value, Decimal("142000.00"))
        self.assertEqual(totals.below_min_count, 2)
        self.assertEqual(totals.zero_stock_count, 1)

        # Поиск по артикулу, названию и производителю
        self.assertEqual(len(self.ledger.query_items(search_text="E-02")), 1)
        self.assertEqual(len(self.ledger.query_items(search_text="тетрадь")), 1)
        self.assertEqual(len(self.ledger.query_items(search_text="zara")), 1)

        # Фильтры и сортировка
        self.assertEqual(len(self.ledger.query_items(category_filter="Одежда")), 1)
        self.assertEqual(len(self.ledger.query_items(stock_filter="Ниже минимума")), 2)
        self.assertEqual(len(self.ledger.query_items(stock_filter="Нет в наличии (0)")), 1)
        by_price = self.ledger.query_items(sort_mode="По цене (сначала дороже)")
        self.assertEqual(by_price[0].article, "E-02")

        restock = self.ledger.build_restock_list(datetime(2026, 12, 3, 17, 50))
        self.assertIn("E-02", restock)
        self.assertIn("C-03", restock)
        self.assertNotIn("K-01", restock)

        report = self.ledger.build_summary_report(datetime(2026, 12, 3, 17, 50))
        self.assertIn("03.12.2026 17:50", report)
        self.assertIn("Количество наименований : 3", report)
        self.assertIn("142 000 ₸", report)


if __name__ == "__main__":
    unittest.main()
