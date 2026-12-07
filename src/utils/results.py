"""Load pipeline outputs as tidy DataFrames, joined on answerId.

    answers = load_answers(THERAPIST_ANSWERS_FILE, LLM_ANSWERS_FILE)
    df = answers.merge(load_labels(HUMAN_LABELS_FILE), on="answerId")
"""
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from utils.data import load_rubric
from utils.storage import read_answers, read_labels


def load_answers(*files: Path) -> pd.DataFrame:
    """Answers from several files in one frame; each file's metadata (source, model, ...) becomes columns."""
    frames = []
    # load from different files
    for path in files:
        meta, answers = read_answers(path)
        df = pd.DataFrame([asdict(a) for a in answers])
        for col, value in meta.settings().items():  # source, topic, model, ...
            df[col] = value
        df["file"] = Path(path).name
        frames.append(df)

    # combine into one frame 
    df = pd.concat(frames, ignore_index=True)
    if df["answerId"].duplicated().any():
        raise ValueError(f"Duplicate answerIds: {df.loc[df['answerId'].duplicated(), 'answerId'].tolist()}")
    
    # no need to store questionTitle and questionText 
    if "questionTitle" in df:  # LLM files hold no question text: take it from the therapist rows
        q = df.dropna(subset=["questionTitle"]).drop_duplicates("questionID").set_index("questionID")
        for col in ("questionTitle", "questionText"):
            df[col] = df["questionID"].map(q[col])
    df["words"] = df["answerText"].fillna("").str.split().str.len()
    return df


def paired(df: pd.DataFrame) -> pd.DataFrame:
    """Only questions with both a therapist answer and a non-refused LLM answer (refusals dropped)."""
    df = df[~df["refused"].eq(True)]
    both = df.groupby("questionID")["source"].nunique().eq(2)
    return df[df["questionID"].isin(both[both].index)]


def rubric_codes() -> dict[str, str]:
    """code -> school key, in rubric order."""
    rubric = load_rubric()
    return {code: school for school, s in rubric["schools"].items() for code in s["codes"]}


def load_labels(path: Path, long: bool = False) -> pd.DataFrame:
    """Labels of one annotator/judge file. Wide: one row per answerId, one column per code.
    Long: one row per (answerId, code) with the code's school."""
    file = read_labels(path)
    codes = rubric_codes()
    rows = [{"answerId": aid, **{c: lab.codes.get(c) for c in codes}, "notes": lab.notes, "labeledAt": lab.labeledAt}
            for aid, lab in file.labels.items()]
    df = pd.DataFrame(rows, columns=["answerId", *codes, "notes", "labeledAt"])
    df["annotator"] = file.metadata.annotator
    if not long:
        return df
    df = df.melt(id_vars=["answerId", "annotator"], value_vars=list(codes), var_name="code", value_name="value")
    df["school"] = df["code"].map(codes)
    return df[["answerId", "annotator", "school", "code", "value"]]
