from __future__ import annotations

import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

from eastfin.adapters import (
    ApiSourceAdapter,
    CsvSourceAdapter,
    ExcelSourceAdapter,
    JsonSourceAdapter,
)
from eastfin.model.canonical import SourceKind


def _mapping() -> dict[str, str]:
    return {
        "record_id": "record_id",
        "entity": "entity",
        "period": "period",
        "segment": "segment",
        "document_id": "document_id",
        "counterparty": "counterparty",
        "amount": "amount",
        "currency": "currency",
        "posting_date": "posting_date",
        "status": "status",
        "evidence_signal": "evidence_signal",
    }


def _row() -> dict[str, str]:
    return {
        "record_id": "R1",
        "entity": "POWERCO_NORTH",
        "period": "2026-12-01",
        "segment": "power",
        "document_id": "DOC1",
        "counterparty": "CLIENT1",
        "amount": "1000",
        "currency": "CNY",
        "posting_date": "2026-12-01",
        "status": "posted",
        "evidence_signal": "",
    }


def _write_xlsx(path: Path) -> None:
    header = list(_mapping().values())
    values = [header, list(_row().values())]
    shared_values = list(dict.fromkeys(value for row in values for value in row))
    shared_index = {value: index for index, value in enumerate(shared_values)}

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Revenue" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
        "</Relationships>"
    )
    rows_xml = "".join(_xml_row(row, shared_index) for row in values)
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{rows_xml}</sheetData></worksheet>"
    )
    shared_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'count="{len(shared_values)}" uniqueCount="{len(shared_values)}">'
        + "".join(f"<si><t>{value}</t></si>" for value in shared_values)
        + "</sst>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet)
        zf.writestr("xl/sharedStrings.xml", shared_xml)


def _xml_row(row: list[str], shared_index: dict[str, int]) -> str:
    cells = "".join(
        f'<c t="s"><v>{shared_index[value]}</v></c>' for value in row
    )
    return f"<row>{cells}</row>"


class AdapterTests(unittest.TestCase):
    def test_csv_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gl.csv"
            row = _row()
            path.write_text(
                ",".join(_mapping().values()) + "\n" + ",".join(row.values()) + "\n",
                encoding="utf-8",
            )
            records = CsvSourceAdapter(
                "erp_general_ledger",
                SourceKind.ERP_GL,
                path,
                _mapping(),
            ).load()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].entity, "POWERCO_NORTH")
            self.assertEqual(records[0].amount, Decimal("1000"))

    def test_excel_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manual.xlsx"
            _write_xlsx(path)
            records = ExcelSourceAdapter(
                "erp_general_ledger",
                SourceKind.ERP_GL,
                path,
                _mapping(),
            ).load()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].entity, "POWERCO_NORTH")
            self.assertEqual(records[0].period.isoformat(), "2026-12-01")
            self.assertEqual(records[0].amount, Decimal("1000"))
            self.assertEqual(records[0].source_file, "manual.xlsx")
            self.assertTrue(records[0].raw_hash)

    def test_json_adapter(self):
        payload = [_row()]
        records = JsonSourceAdapter(
            "invoicing",
            SourceKind.INVOICING,
            payload=payload,
            mapping=_mapping(),
        ).load()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].source_name, "invoicing")
        self.assertEqual(records[0].amount, Decimal("1000"))

    def test_api_adapter_uses_read_only_get(self):
        import eastfin.adapters.api_adapter as api_module

        original = api_module._http_get_json
        api_module._http_get_json = lambda url, headers=None, timeout_seconds=30: [_row()]
        try:
            records = ApiSourceAdapter(
                "contracts",
                SourceKind.CONTRACTS,
                url="https://example.invalid/contracts",
                mapping=_mapping(),
            ).load()
        finally:
            api_module._http_get_json = original
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].source_name, "contracts")
        self.assertEqual(records[0].amount, Decimal("1000"))


if __name__ == "__main__":
    unittest.main()
