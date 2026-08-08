"""Manual competitor source.

Reads pre-collected competitor posts from a local JSON or CSV file that you
(or a separate, ToS-compliant export process -- e.g. a paid social listening
tool with proper API access) populate by hand. This is the safest and most
flexible source: it makes no network calls and never touches a platform's
ToS.

Expected row/object fields: ``competitor_name``, ``platform``, ``post_text``,
``source_url`` (optional), ``published_date`` (optional, ISO 8601). Any
extra fields are preserved in ``raw_metadata``.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import structlog

from pipeline.sources.base import CompetitorSource, RawPost

logger = structlog.get_logger(__name__)

_KNOWN_FIELDS = {"competitor_name", "platform", "post_text", "source_url", "published_date"}


class ManualSource(CompetitorSource):
    """Reads competitor posts from a hand-maintained JSON or CSV file."""

    def __init__(self, name: str, file_path: str, **config) -> None:
        super().__init__(name, file_path=file_path, **config)
        self.file_path = Path(file_path)

    def fetch_posts(self) -> list[RawPost]:
        if not self.file_path.exists():
            logger.warning("manual_source_file_missing", source=self.name, path=str(self.file_path))
            return []

        suffix = self.file_path.suffix.lower()
        if suffix == ".json":
            rows = json.loads(self.file_path.read_text())
        elif suffix == ".csv":
            with self.file_path.open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        else:
            raise ValueError(f"Unsupported manual source file type: {suffix}")

        return [self._row_to_post(row) for row in rows if row.get("post_text")]

    def _row_to_post(self, row: dict) -> RawPost:
        published_dt = None
        published_raw = row.get("published_date")
        if published_raw:
            try:
                published_dt = datetime.fromisoformat(str(published_raw))
            except ValueError:
                logger.debug("manual_source_bad_date", value=published_raw)

        return RawPost(
            competitor_name=row.get("competitor_name") or self.name,
            platform=row.get("platform", "unknown"),
            post_text=row["post_text"],
            source_url=row.get("source_url"),
            published_date=published_dt,
            raw_metadata={k: v for k, v in row.items() if k not in _KNOWN_FIELDS},
        )
