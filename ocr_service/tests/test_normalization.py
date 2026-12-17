import unittest
from types import SimpleNamespace

from ocr_service.normalization import google_items, normalize_header, paddle_items, parse_date, parse_number


class NormalizationTests(unittest.TestCase):
    def test_normalizes_spanish_headers(self):
        self.assertEqual(normalize_header("Descripción del artículo"), "descripciondelarticulo")

    def test_parses_localized_numbers(self):
        self.assertEqual(parse_number("1.234,50"), 1234.5)
        self.assertEqual(parse_number("1,234.50"), 1234.5)

    def test_parses_spanish_dates_and_rejects_invalid_dates(self):
        self.assertEqual(parse_date("17/12/2026"), "2026-12-17")
        self.assertEqual(parse_date("31/02/2026"), "")

    def test_extracts_items_from_paddle_table_html(self):
        result = [{
            "table_res_list": [{
                "pred_html": (
                    "<table><tr><th>SKU</th><th>Cantidad</th><th>Descripción</th>"
                    "<th>Lote</th><th>Vencimiento</th></tr>"
                    "<tr><td>1234</td><td>2,5</td><td>Queso fresco</td>"
                    "<td>LT-9</td><td>17/12/2026</td></tr></table>"
                )
            }],
            "overall_ocr_res": {"rec_texts": ["Factura", "Queso fresco"]},
        }]
        items, raw_text = paddle_items(result)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["code"], "1234")
        self.assertEqual(items[0]["quantity"], 2.5)
        self.assertEqual(items[0]["expiry_date"], "2026-12-17")
        self.assertIn("Factura", raw_text)

    def test_extracts_google_invoice_line_items(self):
        property_value = lambda type_, mention_text: SimpleNamespace(
            type_=type_, mention_text=mention_text, normalized_value=None
        )
        line = SimpleNamespace(
            type_="line_item",
            properties=[
                property_value("line_item/product_code", "A-10"),
                property_value("line_item/description", "Yogur"),
                property_value("line_item/quantity", "12"),
            ],
        )
        items, raw_text = google_items(SimpleNamespace(entities=[line], text="Factura de prueba"))
        self.assertEqual(items[0]["code"], "A-10")
        self.assertEqual(items[0]["quantity"], 12)
        self.assertEqual(raw_text, "Factura de prueba")


if __name__ == "__main__":
    unittest.main()
