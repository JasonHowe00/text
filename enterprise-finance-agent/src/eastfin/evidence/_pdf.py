from __future__ import annotations

import re
from typing import Iterable


def _esc_pdf_text(value: str) -> str:
    value = value.replace("\\", "\\\\").replace("(", "\\\(").replace(")", "\\\)")
    return "".join(char if ord(char) < 128 else " " for char in value)


def make_simple_pdf(records: Iterable[Iterable[str]]) -> bytes:
    """Build a one-page text PDF where every record is one labelled text line."""
    lines = list(records)
    content = "BT\n/F1 10 Tf\n72 720 Td\n"
    content = "BT\n/F1 10 Tf\n72 720 Td\n"
    for index, line in enumerate(lines):
        if index:
            content += "0 -14 Td\n"
        content += "(" + _esc_pdf_text(str(line)) + ") Tj\n"
    content += "ET\n"
    content_bytes = content.encode("latin-1")
    content_length = len(content_bytes)

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n"
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            b"5 0 obj\n<< /Length "
            + str(content_length).encode("ascii")
            + b" >>\nstream\n"
            + content_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)

    xref_offset = len(output)
    xref = bytearray(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        xref.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(xref)
    output.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n")
    output.extend(str(xref_offset).encode("ascii"))
    output.extend(b"\n%%EOF\n")
    return bytes(output)


def extract_text_from_simple_pdf(data: bytes) -> list[str]:
    text = data.decode("latin-1")
    streams = re.findall(r"stream\r?\n(.*?)endstream", text, flags=re.DOTALL)
    lines: list[str] = []
    for stream in streams:
        for match in re.finditer(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", stream):
            lines.append(_unescape_pdf_string(match.group(1)))
    return lines


def _unescape_pdf_string(value: str) -> str:
    value = value.replace("\r", "\r").replace("\n", "\n").replace("\t", "\t")
    value = value.replace("\\(", "(").replace("\\)", ")")
    return value.replace("\\\\", "\\")
