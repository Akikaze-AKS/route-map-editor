"""JSON serialization and deserialization for route map data."""

from __future__ import annotations

import json
from pathlib import Path

from src.models.map_data import MapData


def load_map(path: str | Path) -> MapData:
    """Load a MapData object from a UTF-8 JSON file."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        raise ValueError("Invalid route map JSON: root must be an object.")
    return MapData.from_dict(raw)


def save_map(map_data: MapData, path: str | Path) -> None:
    """Save a MapData object to a UTF-8 JSON file."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    payload = map_data.to_dict()
    with file_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
