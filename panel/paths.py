"""Where the project's data folders are.

No path here names a particular computer. Each folder comes from an environment variable first, then from
config.json, then from a default inside the repository:

| Folder | Environment variable | config.json key | Default |
|---|---|---|---|
| downloaded source files (Saber microdata, census microdata) | `SOURCE_DATA` | `source_data` | `Data/` |
| raw downloads and typed tables (SECOP, ...) | `DATA_ROOT` | `data_root` | the repository |
| a faster local copy of the same, read first when complete | `LOCAL_DATA_ROOT` | `local_data_root` | `data_root` |
| the evidence archive (contracts, norms) | `EVIDENCE_ROOT` | `evidence_root` | `local_data_root/evidence` |
"""
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _config() -> dict:
    for path in (Path("config.json"), REPO / "config.json"):
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _setting(env: str, key: str, default: Path) -> Path:
    if os.environ.get(env):
        return Path(os.environ[env])
    value = _config().get(key)
    return Path(value) if value else Path(default)


def source_data() -> Path:
    return _setting("SOURCE_DATA", "source_data", REPO / "Data")


def data_root() -> Path:
    return _setting("DATA_ROOT", "data_root", REPO)


def local_root() -> Path:
    return _setting("LOCAL_DATA_ROOT", "local_data_root", data_root())


def evidence_root() -> Path:
    return _setting("EVIDENCE_ROOT", "evidence_root", local_root() / "evidence")
