import hashlib
import json
import logging
from pathlib import Path

import pandas as pd

from utils.llms_backends import get_backend
from utils.data import ROOT, dataset_sha256, therapist_word_counts
from utils.schema import LlmAnswer, LlmAnswersMeta
from utils.storage import answer_id, check_settings, now, read_answers, write_file

log = logging.getLogger(__name__)

# filled in per question with the word count of the paired therapist answer (length matching)
TARGET_WORDS = "{target_words}"


def question_message(title: str, text: str | None) -> str:
    """Title and description; some questions have only a title (text is None)."""
    return f"{title}\n\n{text}" if text else title


class GenerationHandler:
    """Generation context for one run: settings, prompt, metadata and the backend chosen from the model name."""

    def __init__(self, gen: dict, topic: str, seed: int):
        self.gen = gen
        self.prompt_template = (ROOT / gen["prompt_file"]).read_text().strip()
        if TARGET_WORDS not in self.prompt_template:
            log.warning(f"{gen['prompt_file']} has no {TARGET_WORDS}, answers are not length-matched")

        self.metadata = LlmAnswersMeta(  # the same for every answer, so stored once
            topic=topic,
            seed=seed,
            datasetSha256=dataset_sha256(),
            model=gen["model"],
            temperature=gen["temperature"],
            promptFile=gen["prompt_file"],
            promptSha256=hashlib.sha256(self.prompt_template.encode()).hexdigest(),
        )
        self.run_key = json.dumps(self.metadata.settings(), sort_keys=True)  # part of every answerId of this run

        self.backend = get_backend(gen["model"], gen["temperature"])

    def run(self, questions: pd.DataFrame, out_file: Path):
        """Generate answers one by one, saving the file after each; resumes questions already in out_file."""
        meta, answers = self.metadata, []
        if out_file.exists():  # checked before any API call
            meta, answers = read_answers(out_file)
            check_settings(out_file, meta, self.metadata, "Use --output for a new file, or move/delete the old one.")

        done = {a.questionID for a in answers}  # refusals included, not retried
        target_words = therapist_word_counts()
        todo = questions[~questions["questionID"].isin(done)]
        log.info(f"{self.gen['model']}: {len(todo)} questions to generate, {len(done)} already in {out_file.resolve()}")

        for i, q in enumerate(todo.itertuples(), 1):
            target = target_words[q.questionID]
            try:
                result = self.backend.generate(
                    self.prompt_template.replace(TARGET_WORDS, str(target)), question_message(q.questionTitle, q.questionText)
                )
            except Exception:
                # API errors (quota, network) after the backend's own retries; finished answers are already saved
                log.error(f"Failed on question {q.questionID} ({i}/{len(todo)}); "
                          f"{len(answers)} answers saved, re-run to resume")
                raise
            answer = LlmAnswer(
                answerId=answer_id("llm", int(q.questionID), result["answerText"] or "", self.run_key),
                questionID=int(q.questionID),  # numpy int64 is not JSON-serializable
                targetWords=target,
                **result,  # backend keys must match LlmAnswer fields
                generatedAt=now(),
            )
            answers.append(answer)
            write_file(out_file, meta, answers=answers)
            status = f"REFUSED ({answer.blockReason or answer.finishReason})" if answer.refused \
                else f"{len(answer.answerText.split())} words (target {target})"
            log.info(f"[{i}/{len(todo)}] {q.questionID}: {status}")

        refused = [a.questionID for a in answers if a.refused]
        generated = len(answers) - len(done)
        log.info(f"{generated} generated now, {len(done)} loaded from file -> {len(answers)} answers "
              f"in {out_file} ({len(refused)} refused: {refused})")
