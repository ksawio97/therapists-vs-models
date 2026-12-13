# Therapists vs. Models

**Which therapeutic techniques do LLMs use when answering people with depression, and how does that compare with therapists?** This project labels therapist and LLM answers to the same depression-related questions with items from MULTI-30, a published questionnaire of therapist techniques from eight approaches (cognitive, behavioral, psychodynamic, person-centered and others).

> Status: work in progress (pilot study)

## Research question

When answering the same depression-related questions, which therapeutic techniques do therapists and LLMs use, and how often?

The project describes the *language* of the answers. It does not judge which answer is better or more effective, or which therapy its writer practises.

**Why depression only?** Limiting the study to one topic keeps topic from confounding the comparison, because different problems may naturally invite different techniques.

## Data

- [CounselChat](https://huggingface.co/datasets/nbertagnolli/counsel-chat): questions from users and answers written by therapists, filtered to questions with the topic `depression`. The dataset revision is pinned in `src/download.py`.
- LLM answers generated for the same questions (see `prompts/`).

## Method

1. Select questions with the topic `depression` and take the top-voted therapist answer for each.
2. Generate an LLM answer for each question with a neutral prompt, asking for about the same length as a typical therapist answer.
3. Hand-label ~50 answers (25 therapist, 25 LLM; blind to source) using the rubric in `configs/rubric.yaml`.
4. Validate an LLM judge against the hand labels (Cohen's kappa per code).
5. Label all answers with the LLM judge.
6. Compare how often therapists and the LLM use each technique.
7. Positive control: check that the rubric detects answers deliberately written in one approach (e.g. "as a cognitive / psychodynamic / person-centered therapist").

## Rubric (short version)

19 codes are items of **MULTI-30**, the Multitheoretical List of Therapeutic Interventions ([Solomonov et al., 2019](https://doi.org/10.1080/10503307.2017.1422216); [free full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6258358/)), one code per item and in the original groups. `X1` was added for this project, because MULTI-30 has no item for explaining facts; it is reported separately.

| Group | Codes |
|---|---|
| Common factors | hope or encouragement, warmth and acceptance |
| Person-centered | paraphrasing, personal meaning |
| Process-experiential | identifying feelings, inner conflict |
| Psychodynamic | links to the past, function of the problem |
| Interpersonal | changing relationships, examining relationships, relationships as the cause |
| Cognitive | other explanations, looking for evidence, questioning beliefs |
| Behavioral | teaching a skill, facing fears, changing specific behaviour |
| Dialectical-behavioral | acceptance and change, nonjudgmental awareness |
| Information (not MULTI-30) | `X1` explaining facts |

Each answer gets 0/1 for every code, and all zeros is a valid result. The other 11 MULTI-30 items are left out because they can't be judged from a single written reply (e.g. "working together as a team").

- [RUBRIC.md](RUBRIC.md): why these items, why the others are left out, how to read the results
- [`configs/rubric.yaml`](configs/rubric.yaml): definitions and scoring rules used for labelling

## Project structure

```
configs/    rubric and experiment settings (incl. topic filter)
prompts/    prompts for generation and judging
src/        pipeline: download → sample → generate → label → judge → agreement → analyze
data/       raw/ (downloaded), processed/ (sampled + generated answers), labels/ (human and judge labels)
notebooks/  exploration and final plots
results/    figures and tables
```

## How to run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # add your API key

python src/download.py   # saves raw data to data/raw/ (never edited)
python src/sample.py     # filters to depression questions
python src/generate.py   # LLM answers to the same questions
streamlit run src/label.py   # hand labelling in the browser (not `python src/label.py`)

# planned
python src/judge.py
python src/agreement.py
python src/analyze.py
```

## Data files

All outputs share one JSON format and are joined on `answerId`. See [DATA_SCHEMA.md](DATA_SCHEMA.md) for the folder layout and every field.

## Results

_Coming soon._

## Limitations

- Conclusions hold only for depression-related questions, not for other topics.
- Upvotes in CounselChat are low (the top depression answer has 9), so many questions tie at the cut-off for the 25 used questions (e.g. 18 questions with 2 upvotes). Ties are broken by a pseudo-random key computed from `seed` (in `configs/experiment.yaml`) and the question ID, so the order of a question does not change when other questions are added or removed. Roughly a third of the sample is effectively a random pick among equally voted questions rather than "the most upvoted".
- One human annotator, without clinical training.
- Short forum answers are not full therapy, and MULTI-30 was validated for whole sessions. See [RUBRIC.md](RUBRIC.md#limitations) for the rubric's other limitations.
- Results depend on the specific model, prompt and date.
- CounselChat may be part of the models' training data.
- The rubric applies human categories to models (an anthropocentric approach).

## Ethics

The questions describe personal difficulties. This repo does not quote long passages or name therapists. Examples are paraphrased. The dataset and therapist answers are downloaded by script and not committed; only generated LLM answers, labels and judge labels are (see [DATA_SCHEMA.md](DATA_SCHEMA.md)).

## Author

Ksawery Kuczyński · [GitHub](https://github.com/ksawio97)