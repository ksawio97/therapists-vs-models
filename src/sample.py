import hashlib
import json

import pandas as pd

from utils.data import (
    THERAPIST_ANSWERS_FILE,
    clean_answers,
    get_dataset_df,
    load_config,
    therapist_answers_metadata,
)
from utils.schema import TherapistAnswer
from utils.storage import answer_id, write_file


def tiebreak_key(seed: int, question_id: int) -> int:
    """Pseudo-random key that depends only on the seed and the question ID,
    so adding or removing other questions does not change the order of the rest."""
    digest = hashlib.sha256(f"{seed}:{question_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


# most upvoted questions for the topic; ties are broken by a seeded per-question random key
def choose_question_ids(df: pd.DataFrame, n_samples: int, topic: str, seed: int) -> list[int]:
    df = df[df["topic"] == topic]
    print(f"Found {df['questionID'].nunique()} questions for topic '{topic}'")
    best = df.groupby("questionID")["upvotes"].max().reset_index()
    best["tiebreak"] = [tiebreak_key(seed, qid) for qid in best["questionID"]]
    best = best.sort_values(["upvotes", "tiebreak"], ascending=[False, True])
    return best["questionID"].head(n_samples).tolist()


# best therapist answer for each question (question order kept)
def get_best_therapist_answers(df: pd.DataFrame, question_ids: list[int]) -> pd.DataFrame:
    df = df[df["questionID"].isin(question_ids)].drop(columns=["views"])
    df = df.sort_values("upvotes", ascending=False, kind="stable").groupby("questionID").head(1)
    return df.set_index("questionID").loc[question_ids].reset_index()


def main():
    cfg = load_config()
    topic = cfg["data"]["topic"]
    df = clean_answers(get_dataset_df())

    n = cfg["data"]["worked_on_questions"]
    question_ids = choose_question_ids(df, n, topic, cfg["seed"])
    if len(question_ids) < n:
        raise ValueError(f"worked_on_questions is {n}, but topic '{topic}' has only {len(question_ids)} questions")
    best = get_best_therapist_answers(df, question_ids)
    # to_json/loads turns numpy types and NaN into plain JSON values
    records = json.loads(best.drop(columns=["topic"]).to_json(orient="records"))
    # attach answerId to each record and write to file
    answers = [TherapistAnswer(answerId=answer_id("therapist", r["questionID"], r["answerText"]), **r) for r in records]
    write_file(THERAPIST_ANSWERS_FILE, therapist_answers_metadata(cfg), answers=answers)
    print(f"{len(answers)} therapist answers -> {THERAPIST_ANSWERS_FILE}")


if __name__ == "__main__":
    main()
