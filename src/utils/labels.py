"""Labels files: opening one for labelling and keeping its blind order in step with the answer files."""
import random
import re
from pathlib import Path

from utils.data import ROOT, RUBRIC_FILE, check_paired, load_therapist_answers, sha256
from utils.schema import Answer, LabelsFile, LabelsMeta
from utils.storage import check_settings, read_answers, read_labels, write_labels


def text_to_label(text: str) -> str:
    """Answer text as labellers (human or judge) see it, without spacing that gives away its source:
    scraped therapist answers lost their line breaks ("sad.You"), LLM answers have paragraphs.
    Only for showing: the stored text and answerIds stay as they are."""
    def split_glued(token: str) -> str:
        if re.search(r"www\.|https?:", token):
            return token
        token = re.sub(r"(?<=[a-z0-9)][.?!])(?<!Ph\.)(?=[A-Z“])", " ", token)  # sad.You
        token = re.sub(r"(?<=[.?!][\"”])(?=[A-Z“])", " ", token)                # sad."You
        token = re.sub(r"(?<=[a-z][,:;])(?=[A-Z0-9])|(?<=[a-z]\.)(?=\d)", " ", token)  # Hello,While  steps:1.
        return re.sub(r"(?<=[a-z]{4})(?=[A-Z])", " ", token)                   # activitiesYou
    return " ".join(split_glued(t) for t in text.split())  # split() also drops newlines and non-breaking spaces


def build_order(answers: list[Answer], seed: int, after: int | None = None) -> list[str]:
    """answerIds in a fixed shuffled order where two answers to one question are not adjacent
    (also not to `after`, the questionID just before them). Gives up after many tries if that is impossible."""
    items = sorted((a.answerId, a.questionID) for a in answers)  # independent of file order
    rng = random.Random(seed)
    for _ in range(10_000):
        rng.shuffle(items)
        qids = [after, *(q for _, q in items)]
        if all(a != b for a, b in zip(qids, qids[1:])):
            break
    return [aid for aid, _ in items]


def repo_path(path: Path) -> str:
    """Path relative to the repo root when inside it, else absolute."""
    path = path.resolve()
    return str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


def load_answers_to_label(llm_file: Path) -> dict[str, Answer]:
    """Therapist + LLM answers by answerId, without refusals.
    Raises if the therapist sample is stale or the LLM answers belong to another sample."""
    meta, llm = read_answers(llm_file)
    check_paired(llm_file, meta)
    return {a.answerId: a for a in [*load_therapist_answers(), *llm] if not a.refused}


def open_labels(path: Path, answer_files: list[Path], answers: dict[str, Answer], rubric: dict, seed: int) -> LabelsFile:
    """Existing labels file, or a new one. Raises if it was made with another rubric or answer files,
    or if a labelled answer is gone (its text changed). New answers are shuffled and appended to the order."""
    meta = LabelsMeta(
        annotator="human",
        rubricVersion=rubric["version"],
        rubricSha256=sha256(RUBRIC_FILE),
        answerFiles=[repo_path(f) for f in answer_files],
        orderSeed=seed,
    )
    file = LabelsFile(metadata=meta)
    if path.exists():
        file = read_labels(path)
        check_settings(path, file.metadata, meta, "Move or delete it to start labelling again.")

    old = file.order
    if lost := [aid for aid in old if aid not in answers and aid in file.labels]:
        raise ValueError(f"{path}: labelled answers are no longer in the answer files (text changed?): {lost}")
    order = [aid for aid in old if aid in answers]  # unlabelled answers that are gone are dropped
    kept = set(order)
    new = [a for aid, a in answers.items() if aid not in kept]
    if new:
        order += build_order(new, seed, after=answers[order[-1]].questionID if order else None)
    if order != old or not path.exists():
        file.order = order
        write_labels(path, file)
    return file
