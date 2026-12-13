# Data schema

How the files in `data/` are laid out.

Every record and metadata block below is also a dataclass in `src/utils/schema.py`. A file with a missing or unknown field fails to load.

> **Keep this file up to date.** When a file, field or key changes, update this page and `src/utils/schema.py` in the same commit.
> If the change breaks old files (a key is renamed or removed, or its meaning changes), also raise
> `SCHEMA_VERSION` in `src/utils/storage.py` and add a line to the changelog at the bottom.

## Folders

```
data/
├── raw/                                  downloaded, never edited
│   ├── counsel-chat.parquet              the dataset                      ← src/download.py
│   └── counsel-chat.metadata.json        revision, sha256, license        ← src/download.py   [in git]
│
├── processed/                            answers
│   ├── therapist_answers.json            best therapist answer per question ← src/sample.py
│   ├── llm_answers.json                  LLM answers                      ← src/generate.py   [in git]
│   └── llm_answers_test.json             cheap smoke-test answers         ← src/generate.py --test
│
└── labels/                               labels: one file per labeller, no answer text
    ├── human.json                        hand labels                      ← src/label.py      [in git]
    └── judge_<model>_<prompt>.json       LLM judge labels                 ← src/judge.py (planned) [in git]
```

Everything in `data/` is gitignored except the files marked `[in git]`. None of them hold dataset text: LLM answers cost money and can't be re-made once a model is retired.

## Shared envelope

Every JSON file written by the pipeline has two parts:

```json
{
  "metadata": { "schemaVersion": 1, "kind": "...", "createdAt": "...", "...": "settings it was made with" },
  "<records key>": "..."
}
```

| Field | Meaning |
|---|---|
| `schemaVersion` | Version of this schema. Reading a file with another version fails. |
| `kind` | `answers` or `labels` |
| `createdAt` | UTC ISO time the file was first created |
| everything else | Settings that produced the file. If any of them differs from the current config, the script stops and names the setting that differs. |

Reading and writing is in `src/utils/storage.py`: `write_file` (an atomic write), `read_answers`, `read_labels`, `check_settings` and `answer_id`.

## Answer files: `data/processed/*answers*.json`

The records key is `answers`, a list with one item per answer. Therapist and LLM files share `answerId`, `questionID` and `answerText`, so they can be concatenated. Question text is only in the therapist file; `load_answers` adds it to LLM rows by `questionID`.

**`answerId`** = `<source>-<questionID>-<8 hex characters of a hash>`, e.g. `therapist-26-1a7b9f03`.
The hash is sha256 of `<run>\0<answerText>`:
- therapist: `run` is empty
- llm: `run` is the file's settings (metadata without `schemaVersion`, `kind` and `createdAt`) as sorted JSON, so two runs never share an id, even for identical text such as an empty refusal

It changes when the text changes, so a label can never be attached to different text.

### Metadata

| Field | therapist | llm | Meaning |
|---|:-:|:-:|---|
| `source` | ✓ | ✓ | `therapist` or `llm` |
| `topic` | ✓ | ✓ | dataset topic filter (`configs/experiment.yaml`) |
| `seed` | ✓ | ✓ | seed used for tie-breaking when sampling questions (llm: the therapist sample it is paired with) |
| `datasetSha256` | ✓ | ✓ | sha256 of `counsel-chat.parquet` |
| `model`, `temperature` | | ✓ | generation settings |
| `promptFile`, `promptSha256` | | ✓ | prompt used, and a hash of its text |

`therapist_answers.json` is also checked to have exactly `data.worked_on_questions` answers (`sample.py` fails if the topic has fewer questions).

### Answer records

| Field | therapist | llm | Meaning |
|---|:-:|:-:|---|
| `answerId` | ✓ | ✓ | see above; join key for labels |
| `questionID` | ✓ | ✓ | CounselChat question ID; pairs the therapist and LLM answers |
| `questionTitle`, `questionText` | ✓ | | `questionText` may be `null` (title-only questions) |
| `answerText` | ✓ | ✓ | the answer |
| `questionLink`, `therapistInfo`, `therapistURL`, `upvotes` | ✓ | | from the dataset |
| `targetWords` | | ✓ | word count requested, equal to the paired therapist answer's word count |
| `modelVersion` | | ✓ | exact model version the API served |
| `refused`, `finishReason`, `blockReason` | | ✓ | refusal info; refused answers are kept and not retried |
| `generatedAt` | | ✓ | UTC ISO time |

## Label files: `data/labels/*.json`

The records key is `labels`, an object that maps `answerId` to a label. The files hold no question or answer text.

```json
{
  "metadata": { "...": "..." },
  "labels": {
    "therapist-26-1a7b9f03": { "codes": { "M3": 1, "M11": 0, "...": 0, "X1": 1 }, "notes": "", "labeledAt": "..." }
  },
  "order": ["llm-45-…", "therapist-26-1a7b9f03", "..."]
}
```

`order` is the blind presentation order (`answerId`s); two answers to the same question are never adjacent. It is state, not a setting, so it is kept outside `metadata`:
- new answers (e.g. after generating the missing ones) are shuffled and appended, and existing labels and positions stay
- an unlabelled answer that is no longer in the answer files is dropped
- a **labelled** answer that is no longer there (its text changed) is an error

### Metadata

| Field | Meaning |
|---|---|
| `annotator` | `human`, or the judge's name |
| `rubricVersion`, `rubricSha256` | the rubric (`configs/rubric.yaml`) the labels were made with. After any edit to that file, the app refuses to open older labels |
| `answerFiles` | answer files labelled, relative to the repo root (absolute if outside it) |
| `orderSeed` | seed for shuffling `order` |
| judge only (planned): `model`, `promptFile`, `promptSha256`, `temperature` | judge settings |

### Label records

| Field | Meaning |
|---|---|
| `codes` | one `0`/`1` per rubric code, 20 in total: `M<n>` = MULTI-30 item *n* (M2–M5, M8, M9, M11–M13, M18–M21, M24, M26–M30), `X1` = explaining facts, not from MULTI-30 |
| `notes` | free text, may be empty |
| `labeledAt` | UTC ISO time of the last save |
| `rationale` | judge only (planned) |

An answer that is not labelled yet has no entry.

### Rubric codes

The codes are defined in `configs/rubric.yaml`, under `groups.<group>.codes.<code>`; the reasoning is in [RUBRIC.md](RUBRIC.md). `group` is the therapy approach the item belongs to in MULTI-30, or `information` for `X1`.

A new rubric changes the keys inside `codes` but not the file format, so it raises `version` in `configs/rubric.yaml`, not `schemaVersion`.

## Loading for analysis

`src/utils/results.py`:

```python
answers = load_answers(THERAPIST_ANSWERS_FILE, LLM_ANSWERS_FILE)  # one row per answer, file metadata as columns, + words
human   = load_labels(HUMAN_LABELS_FILE)                          # one row per answerId, one column per code
long    = load_labels(HUMAN_LABELS_FILE, long=True)               # answerId, annotator, group, code, value
df      = answers.merge(human, on="answerId")
pairs   = paired(answers)                                         # questions with a therapist and a non-refused LLM answer
```

## Changelog

| schemaVersion | Date | Change |
|---|---|---|
| 1 | 2026-12-06 | First version: shared envelope, `answerId`, labels split from answers |
