from __future__ import annotations

from pathlib import Path
from typing import Any


class OcrUnavailableError(RuntimeError):
    pass


class OcrEvidenceExtractor:
    name = "ocr-unavailable"

    def extract(
        self,
        path: str | Path,
        source_kind: str = "evidence_image",
    ) -> Any:
        raise OcrUnavailableError(
            "OCR engine unavailable; no engine configuration or authorization was provided."
        )
