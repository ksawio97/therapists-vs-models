"""Reading and writing the JSON files in data/ (format: DATA_SCHEMA.md, types: utils/schema.py).

Every file is {"metadata": {"schemaVersion", "kind", ...settings, "createdAt"}, "<records key>": ...}.
"""
import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from utils.schema import ANSWER_TYPES, Answer, Label, LabelsFile, LabelsMeta, Meta

# raise on breaking changes to any file format; document every change in DATA_SCHEMA.md
SCHEMA_VERSION = 1


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def answer_id(source: str, question_id: int, text: str, run: str = "") -> str:
    """<source>-<questionID>-<hash>. The hash covers the text, so a label can't outlive its answer, and `run`
    (LLM generation settings, "" for therapists), so two runs with the same text (e.g. an empty refusal) differ."""
    digest = hashlib.sha256(f"{run}\0{text}".encode()).hexdigest()
    return f"{source}-{question_id}-{digest[:8]}"


# ---------- writing ----------

def write_file(path: Path, meta: Meta, **records):
    """Write the envelope atomically (temp file + rename), so a crash mid-write never corrupts the file."""
    meta.createdAt = meta.createdAt or now()
    obj = {"metadata": {"schemaVersion": SCHEMA_VERSION, "kind": meta.KIND, **meta.settings(), "createdAt": meta.createdAt},
           **records}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, default=asdict, indent=2, ensure_ascii=False))  # default: dataclasses -> dicts
    tmp.replace(path)


def write_labels(path: Path, file: LabelsFile):
    write_file(path, file.metadata, labels=file.labels, order=file.order)


# ---------- reading ----------

def _build(path: Path, cls, data: dict):
    """cls(**data), with an error that says which file and how to fix it."""
    try:
        return cls(**data)
    except TypeError as e:
        raise ValueError(f"{path}: does not match {cls.__name__} ({e}). Re-create the file, "
                         "or update utils/schema.py and DATA_SCHEMA.md if the format changed on purpose.") from None


def _read(path: Path, kind: str) -> dict:
    data = json.loads(path.read_text())
    meta = data.get("metadata", {}) if isinstance(data, dict) else {}
    if meta.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError(f"{path} has schemaVersion {meta.get('schemaVersion')}, expected {SCHEMA_VERSION}. Re-create it.")
    if meta.get("kind") != kind:
        raise ValueError(f"{path} is a '{meta.get('kind')}' file, expected '{kind}'.")
    data["metadata"] = {k: v for k, v in meta.items() if k not in ("schemaVersion", "kind")}
    return data


def read_answers(path: Path) -> tuple[Meta, list[Answer]]:
    data = _read(path, "answers")
    source = data["metadata"].get("source")
    if source not in ANSWER_TYPES:
        raise ValueError(f"{path}: unknown answers source '{source}', expected one of {list(ANSWER_TYPES)}")
    meta_cls, record_cls = ANSWER_TYPES[source]
    return _build(path, meta_cls, data["metadata"]), [_build(path, record_cls, r) for r in data["answers"]]


def read_labels(path: Path) -> LabelsFile:
    data = _read(path, "labels")
    return LabelsFile(metadata=_build(path, LabelsMeta, data["metadata"]),
                      labels={aid: _build(path, Label, lab) for aid, lab in data["labels"].items()},
                      order=data["order"])


def check_settings(path: Path, existing: Meta, current: Meta, fix: str):
    """Raise if a file was made with other settings than the current ones; `fix` says what to do."""
    old, new = existing.settings(), current.settings()
    if old != new:
        changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        details = "\n".join(f"  {k}: file={old.get(k)!r}  current={new.get(k)!r}" for k in changed)
        raise ValueError(f"{path} was made with other settings:\n{details}\n{fix}")
