import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml
from datasets import load_dataset

from utils.schema import AnswersMeta, TherapistAnswer, TherapistAnswersMeta
from utils.storage import check_settings, read_answers

DATASET_ID = "nbertagnolli/counsel-chat"
REVISION = "17501f72697cf8018aaf496162e9dc1408a64e67"
EXPECTED_ROWS = 2775

# paths are resolved from the repo root, so scripts work from any working directory
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
DATA_FILE = RAW_DIR / "counsel-chat.parquet"
META_FILE = RAW_DIR / "counsel-chat.metadata.json"
THERAPIST_ANSWERS_FILE = ROOT / "data" / "processed" / "therapist_answers.json"
LLM_ANSWERS_FILE = ROOT / "data" / "processed" / "llm_answers.json"
LLM_ANSWERS_TEST_FILE = ROOT / "data" / "processed" / "llm_answers_test.json"
LABELS_DIR = ROOT / "data" / "labels"
HUMAN_LABELS_FILE = LABELS_DIR / "human.json"
RUBRIC_FILE = ROOT / "configs" / "rubric.yaml"
EXPERIMENT_CONFIG = ROOT / "configs" / "experiment.yaml"


def load_config() -> dict:
    with EXPERIMENT_CONFIG.open() as file:
        return yaml.safe_load(file)


# fingerprint for data, if something changes in the dataset, this will change too
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def get_dataset():
    ds = load_dataset(DATASET_ID, revision=REVISION)["train"]
    if ds.num_rows != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS} rows, got {ds.num_rows}")
    return ds


def download_dataset():
    """Download the pinned revision to DATA_FILE and write its metadata (incl. sha256) to META_FILE."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ds = get_dataset()
    ds.to_parquet(DATA_FILE)

    metadata = {
        "dataset_id": DATASET_ID,
        "revision": REVISION,
        "split": "train",
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "num_rows": ds.num_rows,
        "columns": ds.column_names,
        "file": str(DATA_FILE.relative_to(ROOT)),
        "file_sha256": sha256(DATA_FILE),
        "license": ds.info.license,
        "citation": ds.info.citation,
    }
    META_FILE.write_text(json.dumps(metadata, indent=2, ensure_ascii=False))
    return ds


def verify_dataset_file():
    """Raise if DATA_FILE does not match the sha256 recorded in META_FILE."""
    expected = dataset_sha256()
    actual = sha256(DATA_FILE)
    if actual != expected:
        raise ValueError(
            f"{DATA_FILE} sha256 {actual} does not match {META_FILE} ({expected}). "
            "Delete the parquet file and re-run download.py."
        )


def get_dataset_df() -> pd.DataFrame:
    if not DATA_FILE.exists() or not META_FILE.exists():
        download_dataset()
    verify_dataset_file()
    df = pd.read_parquet(DATA_FILE)
    # some questions have only a title: missing or blank questionText becomes None (object column keeps None)
    text = df["questionText"]
    df["questionText"] = text.astype(object).where(text.fillna("").str.strip() != "", None)
    return df


def clean_answers(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows with an empty answer and exact duplicate answers to the same question."""
    has_answer = df["answerText"].fillna("").str.strip() != ""
    return df[has_answer].drop_duplicates(["questionID", "answerText"]).reset_index(drop=True)


def get_questions_df(df: pd.DataFrame, topic: str) -> pd.DataFrame:
    cols = ["questionID", "questionTitle", "questionText", "questionLink"]
    return df.loc[df["topic"] == topic, cols].drop_duplicates("questionID").reset_index(drop=True)


def dataset_sha256() -> str:
    return json.loads(META_FILE.read_text())["file_sha256"]


def load_rubric() -> dict:
    return yaml.safe_load(RUBRIC_FILE.read_text())


def therapist_answers_metadata(cfg: dict) -> TherapistAnswersMeta:
    """Settings the therapist answers file is made with; a file with other settings is stale."""
    return TherapistAnswersMeta(topic=cfg["data"]["topic"], seed=cfg["seed"], datasetSha256=dataset_sha256())


def load_therapist_answers() -> list[TherapistAnswer]:
    """Therapist answers; raises if they were sampled with other settings than the current config and dataset."""
    cfg = load_config()
    meta, answers = read_answers(THERAPIST_ANSWERS_FILE)
    check_settings(THERAPIST_ANSWERS_FILE, meta, therapist_answers_metadata(cfg), "Re-run sample.py.")
    if len(answers) != cfg["data"]["worked_on_questions"]:
        raise ValueError(f"{THERAPIST_ANSWERS_FILE} has {len(answers)} answers, config worked_on_questions is "
                         f"{cfg['data']['worked_on_questions']}. Re-run sample.py.")
    return answers


def check_paired(path: Path, meta: AnswersMeta):
    """Raise if an answers file belongs to another therapist sample (topic, seed or dataset) than the current one."""
    expected = therapist_answers_metadata(load_config())
    if changed := [k for k in ("topic", "seed", "datasetSha256") if getattr(meta, k) != getattr(expected, k)]:
        raise ValueError(f"{path} is paired with another therapist sample (differs in: {', '.join(changed)}). "
                         "Re-run generate.py for the current sample.")


def get_worked_on_question_ids() -> list[int]:
    """Questions that have a therapist answer selected; LLM answers are generated for these (paired design)."""
    return [a.questionID for a in load_therapist_answers()]


def choose_questions(df: pd.DataFrame, topic: str) -> pd.DataFrame:
    """Questions to generate LLM answers for: the same ones that have a therapist answer (paired design)."""
    ids = get_worked_on_question_ids()
    questions_df = get_questions_df(df, topic).set_index("questionID")
    # same order as the therapist answers file
    return questions_df.loc[ids].reset_index()


def therapist_word_counts() -> dict[int, int]:
    return {a.questionID: len(a.answerText.split()) for a in load_therapist_answers()}
