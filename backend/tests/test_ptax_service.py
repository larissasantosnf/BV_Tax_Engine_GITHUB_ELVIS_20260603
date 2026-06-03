from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.ptax_service import PtaxService, format_bcb_date, last_business_day_of_month


class PtaxServiceTests(unittest.TestCase):
    def test_last_business_day_of_month(self) -> None:
        self.assertEqual(last_business_day_of_month(2026, 4), date(2026, 4, 30))
        self.assertEqual(last_business_day_of_month(2026, 7), date(2026, 7, 31))
        self.assertEqual(last_business_day_of_month(2026, 5), date(2026, 5, 29))

    def test_format_bcb_date(self) -> None:
        self.assertEqual(format_bcb_date(date(2026, 4, 30)), "04-30-2026")

    def test_get_month_end_quote_uses_latest_quote_in_window(self) -> None:
        def fake_get_json(url: str, timeout: int) -> dict:
            self.assertIn("04-30-2026", url)
            return {
                "value": [
                    {
                        "cotacaoCompra": 5.1,
                        "cotacaoVenda": 5.2,
                        "tipoBoletim": "Fechamento",
                        "dataHoraCotacao": "2026-04-29 13:10:00.000",
                    },
                    {
                        "cotacaoCompra": 5.3,
                        "cotacaoVenda": 5.4,
                        "tipoBoletim": "Fechamento",
                        "dataHoraCotacao": "2026-04-30 13:10:00.000",
                    },
                ]
            }

        quote = PtaxService(http_get_json=fake_get_json).get_month_end_quote(4, 2026, "USD")
        self.assertEqual(quote.status, "PTAX_OK")
        self.assertEqual(quote.quote_date, "2026-04-30")
        self.assertEqual(quote.sell_rate, 5.4)
        self.assertEqual(quote.fallback_days_used, 0)

    def test_get_month_end_quote_falls_back_to_previous_available_quote(self) -> None:
        def fake_get_json(url: str, timeout: int) -> dict:
            return {
                "value": [
                    {
                        "cotacaoCompra": 5.7,
                        "cotacaoVenda": 5.8,
                        "tipoBoletim": "Fechamento",
                        "dataHoraCotacao": "2026-05-28 13:10:00.000",
                    }
                ]
            }

        quote = PtaxService(http_get_json=fake_get_json).get_month_end_quote(5, 2026, "USD")
        self.assertEqual(quote.status, "PTAX_OK")
        self.assertEqual(quote.target_date, "2026-05-29")
        self.assertEqual(quote.quote_date, "2026-05-28")
        self.assertEqual(quote.fallback_days_used, 1)

    def test_get_month_end_quote_unavailable(self) -> None:
        def fake_get_json(url: str, timeout: int) -> dict:
            raise TimeoutError("network blocked")

        quote = PtaxService(http_get_json=fake_get_json).get_month_end_quote(7, 2026, "USD")
        self.assertEqual(quote.status, "PTAX_API_UNAVAILABLE")
        self.assertTrue(quote.fallback_manual_required)

    def test_get_month_end_quote_not_found(self) -> None:
        quote = PtaxService(http_get_json=lambda url, timeout: {"value": []}).get_month_end_quote(7, 2026, "USD")
        self.assertEqual(quote.status, "PTAX_NOT_FOUND")
        self.assertTrue(quote.fallback_manual_required)


if __name__ == "__main__":
    unittest.main()
