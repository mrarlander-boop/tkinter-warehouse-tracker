"""Интеграционные тесты графического интерфейса WarehouseWindow."""

from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from warehouse_app.entities import GOODS_CATEGORIES
from warehouse_app.window import APP_TITLE, MIN_HEIGHT, MIN_WIDTH, build_application


class TestWarehouseWindow(unittest.TestCase):
    """Тесты пользовательских сценариев в Tkinter-приложении."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.goods_csv = Path(self.tmp_dir.name) / "goods.csv"
        self.history_csv = Path(self.tmp_dir.name) / "history.csv"
        self.root, self.win = build_application(
            goods_csv=self.goods_csv,
            history_csv=self.history_csv,
        )
        self.root.withdraw()
        self.root.update_idletasks()

    def tearDown(self) -> None:
        if self.root.winfo_exists():
            self.root.destroy()
        self.tmp_dir.cleanup()

    def _fill_form(
        self,
        article: str = "T-500",
        title: str = "Миксер",
        category: str = "Бытовая техника",
        brand: str = "Philips",
        price: str = "15000",
        qty: str = "8",
        unit: str = "шт.",
        received: str = "03.12.2026",
        min_lvl: str = "4",
    ) -> None:
        self.win.article_var.set(article)
        self.win.title_var.set(title)
        self.win.category_var.set(category)
        self.win.brand_var.set(brand)
        self.win.price_var.set(price)
        self.win.qty_var.set(qty)
        self.win.unit_var.set(unit)
        self.win.date_var.set(received)
        self.win.min_level_var.set(min_lvl)

    def test_window_structure_and_columns(self) -> None:
        self.assertEqual(self.root.title(), APP_TITLE)
        self.assertGreaterEqual(MIN_WIDTH, 900)
        self.assertGreaterEqual(MIN_HEIGHT, 650)
        self.assertEqual(tuple(self.win.category_combo["values"]), GOODS_CATEGORIES)

        cat_cols = [
            self.win.catalog_tree.heading(c, "text")
            for c in self.win.catalog_tree["columns"]
        ]
        self.assertEqual(
            cat_cols,
            ["Артикул", "Название", "Категория", "Производитель", "Цена", "Количество", "Стоимость"],
        )

        hist_cols = [
            self.win.history_tree.heading(c, "text")
            for c in self.win.history_tree["columns"]
        ]
        self.assertEqual(
            hist_cols,
            ["Дата", "Артикул", "Название", "Операция", "Количество", "Остаток"],
        )

    @patch("warehouse_app.window.messagebox.showwarning")
    @patch("warehouse_app.window.messagebox.showinfo")
    def test_add_receive_dispatch_modals_edit_and_reload(
        self,
        mock_info,
        mock_warn,
    ) -> None:
        self._fill_form()
        self.assertTrue(self.win.save_item_from_form())
        mock_info.assert_called_once()
        self.assertTrue(self.goods_csv.exists())
        self.assertTrue(self.history_csv.exists())

        # Приход (+2 -> 10)
        self.assertTrue(self.win.commit_receive("T-500", "2", "03.12.2026"))
        self.assertEqual(self.win.ledger.find("T-500").stock_qty, Decimal("10.000"))

        # Расход (-8 -> 2 < 4 -> красное выделение + предупреждение)
        self.assertTrue(self.win.commit_dispatch("T-500", "8", "03.12.2026"))
        self.assertEqual(self.win.catalog_tree.item("T-500", "tags"), ("low_alert",))
        mock_warn.assert_called()

        # Модальные окна Toplevel
        self.win.catalog_tree.selection_set("T-500")
        for opener in (
            self.win.open_details_modal,
            self.win.open_restock_modal,
            self.win.open_report_modal,
            self.win.open_receive_modal,
        ):
            dlg = opener()
            self.assertIsNotNone(dlg)
            dlg.destroy()

        # Редактирование
        self.assertTrue(self.win.load_selected_for_edit())
        self.win.price_var.set("16000")
        self.assertTrue(self.win.save_item_from_form())
        self.assertEqual(self.win.ledger.find("T-500").line_total, Decimal("32000.00"))

        # Повторный запуск приложения восстанавливает остатки и историю
        root2, win2 = build_application(self.goods_csv, self.history_csv)
        root2.withdraw()
        try:
            self.assertEqual(len(win2.ledger.items), 1)
            self.assertEqual(win2.ledger.items[0].line_total, Decimal("32000.00"))
            self.assertEqual(len(win2.ledger.history), 4)
        finally:
            root2.destroy()

    @patch("warehouse_app.window.messagebox.askyesno", return_value=True)
    @patch("warehouse_app.window.messagebox.showinfo")
    def test_search_reset_and_delete(self, _mock_info, mock_confirm) -> None:
        self._fill_form(article="M-1", title="Мука", category="Продукты", brand="Корона", price="600", qty="15", unit="кг")
        self.win.save_item_from_form()
        self._fill_form(article="M-2", title="Шуруповёрт", category="Строительные материалы", brand="Makita", price="42000", qty="7", unit="шт.")
        self.win.save_item_from_form()

        self.win.search_var.set("makita")
        self.assertEqual(len(self.win.catalog_tree.get_children()), 1)

        self.win.reset_filters()
        self.assertEqual(len(self.win.catalog_tree.get_children()), 2)

        self.win.catalog_tree.selection_set("M-1")
        self.assertTrue(self.win.delete_selected_item())
        mock_confirm.assert_called_once()
        self.assertEqual(len(self.win.ledger.items), 1)


if __name__ == "__main__":
    unittest.main()
