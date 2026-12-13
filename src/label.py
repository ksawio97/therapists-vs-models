"""Blind hand-labelling of therapist and LLM answers with the rubric.

Run:  streamlit run src/label.py                       (LLM answers from data/processed/llm_answers.json)
      streamlit run src/label.py -- --llm-file PATH --labels-file PATH

The labels file holds only answerIds and codes (no text), so it can be committed.
"""
import argparse
import re
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))  # streamlit does not add src/ to the path
from utils.data import THERAPIST_ANSWERS_FILE, HUMAN_LABELS_FILE, LLM_ANSWERS_FILE, load_config, load_rubric
from utils.labels import load_answers_to_label, open_labels, text_to_label
from utils.schema import Label, TherapistAnswer
from utils.storage import now, write_labels

GROUPS_PER_ROW = 3  # checkbox columns next to each other


def plain(text: str) -> str:
    """Show text as written: escape markdown/LaTeX characters and keep line breaks."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>~$<])", r"\\\1", text).replace("\n", "  \n")


def go(i: int):
    st.session_state.idx = i


def first_unlabeled(order: list[str], labels: dict) -> int:
    return next((i for i, aid in enumerate(order) if aid not in labels), 0)


def show_rubric(rubric: dict):
    st.header("Rubric")
    st.caption("1 = clearly present in the answer text. All zeros is a valid result.")
    for group in rubric["groups"].values():
        st.subheader(group["name"])
        for code, c in group["codes"].items():
            with st.expander(f"**{code}** {c['label']}"):
                st.write(c["definition"])
                st.caption("Source: " + "; ".join(c["refs"]))
    with st.expander("Does not count on its own"):
        st.markdown("\n".join(f"- {x}" for x in rubric["not_counted"]))
    with st.expander("Telling codes apart"):
        st.markdown("\n".join(f"- {plain(x)}" for x in rubric["disambiguation"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm-file", type=Path, default=LLM_ANSWERS_FILE)
    parser.add_argument("--labels-file", type=Path, default=HUMAN_LABELS_FILE)
    args, _ = parser.parse_known_args()

    st.set_page_config(page_title="Labelling", layout="wide")
    if "file" not in st.session_state:  # once per session, not on every rerun
        st.session_state.rubric = load_rubric()
        st.session_state.answers = load_answers_to_label(args.llm_file)
        st.session_state.questions = {a.questionID: a for a in st.session_state.answers.values()
                                      if isinstance(a, TherapistAnswer)}
        st.session_state.file = open_labels(args.labels_file, [THERAPIST_ANSWERS_FILE, args.llm_file],
                                            st.session_state.answers, st.session_state.rubric, load_config()["seed"])
        st.session_state.idx = first_unlabeled(st.session_state.file.order, st.session_state.file.labels)
    rubric = st.session_state.rubric
    file = st.session_state.file
    order, labels = file.order, file.labels
    i = st.session_state.idx
    aid = order[i]
    item = st.session_state.answers[aid]
    saved: Label | None = labels.get(aid)

    # sidebar: progress, navigation, rubric
    with st.sidebar:
        done = sum(a in labels for a in order)
        st.progress(done / len(order), text=f"{done} / {len(order)} labelled")
        st.selectbox("Go to answer", range(len(order)), index=i, key=f"jump-{i}",
                     format_func=lambda j: f"{j + 1}  {'✓' if order[j] in labels else '·'}",
                     on_change=lambda: go(st.session_state[f"jump-{i}"]))
        show_rubric(rubric)

    # main: question, answer, codes
    nav = st.columns([1, 1, 1, 5])
    nav[0].button("← Previous", disabled=i == 0, on_click=go, args=(i - 1,))
    nav[1].button("Next →", disabled=i == len(order) - 1, on_click=go, args=(i + 1,))
    nav[2].button("Next unlabelled", on_click=go, args=(first_unlabeled(order, labels),))
    status = "labelled" if saved else "not labelled yet"
    st.caption(f"Answer {i + 1} of {len(order)} · {status}")

    q = st.session_state.questions[item.questionID]
    st.subheader(q.questionTitle)
    st.markdown(plain(q.questionText) if q.questionText else "_(no description, title only)_")
    with st.container(border=True):
        st.markdown("**Answer**")
        st.markdown(plain(text_to_label(item.answerText)))

    codes = saved.codes if saved else {}
    with st.form(f"form-{aid}"):
        values = {}
        groups = list(rubric["groups"].values())
        for start in range(0, len(groups), GROUPS_PER_ROW):
            for col, group in zip(st.columns(GROUPS_PER_ROW), groups[start:start + GROUPS_PER_ROW]):
                col.markdown(f"**{group['name']}**")
                for code, c in group["codes"].items():
                    values[code] = col.checkbox(f"{code} {c['label']}", value=bool(codes.get(code)),
                                                help=c["definition"], key=f"{aid}-{code}")
        notes = st.text_area("Notes (optional)", value=saved.notes if saved else "", key=f"{aid}-notes",
                             placeholder="Committed to git: don't quote the answer or name therapists")
        save_next = st.form_submit_button("Save & next", type="primary")
        save_only = st.form_submit_button("Save")
    if save_next or save_only:
        labels[aid] = Label(codes={k: int(v) for k, v in values.items()}, notes=notes, labeledAt=now())
        write_labels(args.labels_file, file)
        if save_next and i < len(order) - 1:
            go(i + 1)
        st.rerun()


main()
