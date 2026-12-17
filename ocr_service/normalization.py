import re
import unicodedata
from datetime import datetime
from html.parser import HTMLParser
from typing import Any


ALIASES = {
    "code": {"codigo", "cod", "code", "art", "plu", "sku", "productcode", "itemcode"},
    "quantity": {"cantidad", "cant", "qty", "quantity", "units"},
    "pieces": {"piezas", "pieza", "pzas", "unidades", "unitsperpack"},
    "description": {"detalle", "descripcion", "producto", "articulo", "description", "itemdescription"},
    "expiry_date": {"vencimiento", "venc", "vto", "caducidad", "exp", "expirationdate"},
    "lot_number": {"lote", "lot", "batch", "lotnumber"},
}


def normalize_header(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", value.lower())


def parse_number(value: Any) -> float | None:
    if value is None:
        return None
    text = re.sub(r"[^\d,.\-]", "", str(value).strip())
    if not text:
        return None
    if "," in text and "." in text:
        decimal = "," if text.rfind(",") > text.rfind(".") else "."
        grouping = "." if decimal == "," else ","
        text = text.replace(grouping, "").replace(decimal, ".")
    elif "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def parse_date(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.strptime(text[:10], pattern).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.rows.append(self._row)
            self._row = None


def _column_map(headers: list[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for index, header in enumerate(headers):
        normalized = normalize_header(header)
        for field, aliases in ALIASES.items():
            if normalized in aliases or any(
                normalized.startswith(alias) for alias in aliases if len(alias) >= 4
            ):
                result.setdefault(field, index)
    return result


def _table_items(html: str) -> list[dict[str, Any]]:
    parser = TableParser()
    parser.feed(html)
    if len(parser.rows) < 2:
        return []
    columns = _column_map(parser.rows[0])
    if not columns:
        return []
    items = []
    for row in parser.rows[1:]:
        def cell(field: str) -> str:
            index = columns.get(field, -1)
            return row[index].strip() if 0 <= index < len(row) else ""

        description = cell("description")
        quantity = parse_number(cell("quantity"))
        if not description and quantity is None:
            continue
        items.append({
            "code": cell("code"),
            "quantity": quantity,
            "pieces": parse_number(cell("pieces")) or 0,
            "description": description,
            "expiry_date": parse_date(cell("expiry_date")),
            "lot_number": cell("lot_number"),
        })
    return items


def paddle_items(result: Any) -> tuple[list[dict[str, Any]], str]:
    tables: list[str] = []
    texts: list[str] = []

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                normalized_key = normalize_header(str(child_key))
                if normalized_key in {"predhtml", "html"} and isinstance(child, str):
                    tables.append(child)
                elif normalized_key in {"rectexts", "text", "blockcontent"} and isinstance(child, str):
                    texts.append(child)
                else:
                    walk(child, str(child_key))
        elif isinstance(value, list):
            if normalize_header(key) == "rectexts":
                texts.extend(str(text) for text in value if isinstance(text, str))
                return
            for child in value:
                walk(child, key)
        elif isinstance(value, str) and key.lower() in {"text", "block_content"}:
            texts.append(value)

    walk(result)
    items: list[dict[str, Any]] = []
    for table in tables:
        items.extend(_table_items(table))
    return items, "\n".join(dict.fromkeys(texts))


def _entity_value(entity: Any) -> str:
    normalized = getattr(entity, "normalized_value", None)
    if normalized:
        for field in ("text", "date_value", "integer_value", "float_value"):
            value = getattr(normalized, field, None)
            if value not in (None, ""):
                return str(value)
    return str(getattr(entity, "mention_text", "") or "")


def google_items(document: Any) -> tuple[list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    text = str(getattr(document, "text", "") or "")
    for entity in getattr(document, "entities", []):
        entity_type = normalize_header(str(getattr(entity, "type_", "") or ""))
        if "lineitem" not in entity_type and entity_type not in {"item", "productline"}:
            continue
        fields: dict[str, str] = {}
        for prop in getattr(entity, "properties", []):
            prop_type = normalize_header(str(getattr(prop, "type_", "") or "").split("/")[-1])
            value = _entity_value(prop)
            for field, aliases in ALIASES.items():
                if prop_type in aliases:
                    fields[field] = value
                    break
        quantity = parse_number(fields.get("quantity"))
        if fields.get("description") or quantity is not None:
            items.append({
                "code": fields.get("code", ""),
                "quantity": quantity,
                "pieces": parse_number(fields.get("pieces")) or 0,
                "description": fields.get("description", ""),
                "expiry_date": parse_date(fields.get("expiry_date")),
                "lot_number": fields.get("lot_number", ""),
            })
    return items, text
