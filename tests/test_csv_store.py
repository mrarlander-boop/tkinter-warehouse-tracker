"""Модульные тесты CsvRepository для раздельного сохранения goods.csv и history.csv."""

from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from warehouse_app.csv_store import CsvRepository, CsvStorageError
from warehouse_app.ledger import WarehouseLedger


class TestCsvRepository(unittest.TestCase):
    """Тесты сохранения, восстановления и обработки ошибок CSV."""

    def test_roundtrip_and_broken_csv_error(self) -> None:
        ledger = WarehouseLedger()
        ledger.create_item("A-01", "Сахар", "Продукты", "Агро", "450", "25", "кг", "03.12.2026", "10")
        ledger.dispatch_stock("A-01", "5", "03.12.2026")

        with tempfile.TemporaryDirectory() as tmp:
            goods_csv = Path(tmp) / "goods.csv"
            history_csv = Path(tmp) / "history.csv"
            repo = CsvRepository(goods_csv, history_csv)

            repo.save_goods(ledger.items)
            repo.save_history(ledger.history)

            loaded_items = repo.load_goods()
            loaded_hist = repo.load_history()

            self.assertEqual(len(loaded_items), 1)
            self.assertEqual(loaded_items[0].stock_qty, Decimal("20.000"))
            self.assertEqual(loaded_items[0].line_total, Decimal("9000.00"))
            self.assertEqual(len(loaded_hist), 2)

            bad_goods = Path(tmp) / "bad_goods.csv"
            bad_goods.write_text("article,title,unit_price,stock_qty\nX1,Тест,bad,5\n", encoding="utf-8")
            bad_repo = CsvRepository(bad_goods, history_csv)
            with self.assertRaises(CsvStorageError):
                bad_repo.load_goods()


if __name__ == "__main__":
    unittest.main()
