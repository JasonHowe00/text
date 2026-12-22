from __future__ import annotations

from pathlib import Path

from eastfin.adapters._xlsx import read_worksheet_rows
from eastfin.adapters.csv_adapter import CsvSourceAdapter


class ExcelSourceAdapter(CsvSourceAdapter):
    def __init__(
        self,
        source_name: str,
        source_kind,
        path: str | Path,
        mapping: dict[str, str],
        mapping_version: str = "1.0",
        sheet_name: str | None = None,
        header_row: int = 1,
    ) -> None:
        super().__init__(
            source_name=source_name,
            source_kind=source_kind,
            path=path,
            mapping=mapping,
            mapping_version=mapping_version,
        )
        self.sheet_name = sheet_name
        self.header_row = header_row

    def load(self) -> list:
        rows = read_worksheet_rows(
            self.path,
            sheet_name=self.sheet_name,
            header_row=self.header_row,
        )
        if not rows:
            return []
        header = rows[0]
        records = []
        for offset, row in enumerate(rows[1:], start=1):
            if not any(row):
                continue
            row_dict = {
                header[index] if index < len(header) else f"col_{index}": value
                for index, value in enumerate(row)
            }
            records.append(
                self._record(
                    row_dict,
                    self.path.name,
                    self.header_row + offset,
                )
            )
        return records
