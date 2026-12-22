from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any, Mapping
from xml.etree import ElementTree


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _shared_strings(zf: zipfile.ZipFile) -> dict[int, str]:
    try:
        root = ElementTree.fromstring(zf.read("xl/sharedStrings.xml"))
    except KeyError:
        return {}
    strings: dict[int, str] = {}
    index = 0
    current: list[str] = []
    for elem in root.iter():
        tag = _local(elem.tag)
        if tag == "si":
            if current:
                strings[index] = "".join(current)
                index += 1
                current = []
        elif tag == "t":
            current.append(elem.text or "")
    if current:
        strings[index] = "".join(current)
    return strings


def _worksheet_path(
    zf: zipfile.ZipFile,
    sheet_name: str | None = None,
) -> str:
    workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
    selected_name: str | None = None
    selected_rid: str | None = None
    for elem in workbook.iter():
        if _local(elem.tag) != "sheet":
            continue
        name = elem.attrib.get("name")
        rid = next(
            (
                value
                for key, value in elem.attrib.items()
                if _local(key) == "id"
            ),
            None,
        )
        if sheet_name is None or name == sheet_name:
            selected_name = name
            selected_rid = rid
            break
    if selected_rid is None:
        return "xl/worksheets/sheet1.xml"
    try:
        rels = ElementTree.fromstring(
            zf.read("xl/_rels/workbook.xml.rels")
        )
    except KeyError:
        return "xl/worksheets/sheet1.xml"
    for rel in rels.iter():
        if _local(rel.tag) != "Relationship":
            continue
        if rel.attrib.get("Id") == selected_rid:
            target = rel.attrib.get("Target", "")
            if target.startswith("/"):
                return target.lstrip("/")
            if target.startswith("xl/"):
                return target
            return (Path("xl") / target).as_posix()
    return f"xl/worksheets/{selected_name or 'sheet1'}.xml"


def _rows_from_worksheet(
    zf: zipfile.ZipFile,
    sheet_path: str,
    shared: Mapping[int, str],
) -> list[list[str]]:
    sheet_path = sheet_path.replace("\\", "/")
    root = ElementTree.fromstring(zf.read(sheet_path))
    rows: list[list[str]] = []
    for row_elem in root.iter():
        if _local(row_elem.tag) != "row":
            continue
        cells = _row_cells(row_elem, shared)
        if not cells:
            continue
        width = max(cells) + 1
        rows.append([cells.get(index, "") for index in range(width)])
    return rows


def _row_cells(
    row_elem: ElementTree.Element,
    shared: Mapping[int, str],
) -> dict[int, str]:
    cells: dict[int, str] = {}
    next_index = 0
    for cell in row_elem:
        if _local(cell.tag) != "c":
            continue
        ref = cell.attrib.get("r")
        if ref:
            index = _col_index(ref)
        else:
            index = next_index
        next_index = max(next_index, index + 1)
        value = _cell_value(cell, shared)
        if value == "" or value is None:
            continue
        cells[index] = value
    return cells


def _cell_value(
    cell: ElementTree.Element,
    shared: Mapping[int, str],
) -> str | None:
    cell_type = cell.attrib.get("t", "n")
    if cell_type in {"inlineStr", "str"}:
        parts = [
            elem.text or ""
            for elem in cell.iter()
            if _local(elem.tag) == "t"
        ]
        return "".join(parts)
    value_node = next(
        (
            elem
            for elem in cell.iter()
            if _local(elem.tag) == "v"
        ),
        None,
    )
    value = value_node.text.strip() if value_node is not None and value_node.text else ""
    if cell_type == "s" and value:
        return shared.get(int(value), "")
    return value


def _col_index(ref: str) -> int:
    match = re.match(r"[A-Za-z]+", ref)
    if not match:
        return 0
    index = 0
    for char in match.group(0):
        index = index * 26 + (ord(char.upper()) - ord("A") + 1)
    return index - 1


def read_worksheet_rows(
    path: str | Path,
    sheet_name: str | None = None,
    header_row: int = 1,
) -> list[list[str]]:
    with zipfile.ZipFile(path) as zf:
        shared = _shared_strings(zf)
        sheet_path = _worksheet_path(zf, sheet_name)
        return _rows_from_worksheet(zf, sheet_path, shared)[header_row - 1 :]
