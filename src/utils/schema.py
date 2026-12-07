"""Shape of every record and metadata block in data/ (described in DATA_SCHEMA.md; keep both in sync).

Field names are the JSON keys. Building a class from a dict with a missing or unknown key raises,
so a typo or a changed file fails right away instead of passing silently.
Every metadata block also has schemaVersion, kind and createdAt; utils/storage.py adds and checks those.
"""
from dataclasses import asdict, dataclass, field
from typing import ClassVar


# ---------- answers: data/processed/*answers*.json ----------

@dataclass
class TherapistAnswer:
    answerId: str
    questionID: int
    questionTitle: str
    questionText: str | None
    questionLink: str
    therapistInfo: str
    therapistURL: str
    answerText: str
    upvotes: int
    refused: ClassVar[bool] = False  # same attribute as LlmAnswer; not stored


@dataclass
class LlmAnswer:  # no question text: it is in the therapist file, joined by questionID
    answerId: str
    questionID: int
    targetWords: int
    modelVersion: str | None
    answerText: str | None  # None when refused
    refused: bool
    finishReason: str | None
    blockReason: str | None
    generatedAt: str


# ---------- metadata ----------

@dataclass(kw_only=True)
class Meta:
    """Settings a file was made with. A file whose settings differ from the current ones is stale."""
    KIND: ClassVar[str]
    createdAt: str = ""  # set by storage.write_file on first write; not a setting

    def settings(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "createdAt"}


@dataclass(kw_only=True)
class AnswersMeta(Meta):
    """Every answers file: topic, seed and datasetSha256 say which therapist sample it belongs to."""
    KIND: ClassVar[str] = "answers"
    source: str
    topic: str
    seed: int
    datasetSha256: str


@dataclass(kw_only=True)
class TherapistAnswersMeta(AnswersMeta):
    source: str = "therapist"


@dataclass(kw_only=True)
class LlmAnswersMeta(AnswersMeta):
    source: str = "llm"
    model: str
    temperature: float
    promptFile: str
    promptSha256: str


# answers file "source" -> (metadata class, record class)
ANSWER_TYPES = {
    "therapist": (TherapistAnswersMeta, TherapistAnswer),
    "llm": (LlmAnswersMeta, LlmAnswer),
}
Answer = TherapistAnswer | LlmAnswer


# ---------- labels: data/labels/*.json ----------

@dataclass
class Label:
    codes: dict[str, int]  # rubric code -> 0/1
    notes: str
    labeledAt: str


@dataclass(kw_only=True)
class LabelsMeta(Meta):
    KIND: ClassVar[str] = "labels"
    annotator: str
    rubricVersion: int
    rubricSha256: str
    answerFiles: list[str]
    orderSeed: int


@dataclass
class LabelsFile:
    """A whole labels file: settings, labels by answerId, and the blind order (state, not a setting)."""
    metadata: LabelsMeta
    labels: dict[str, Label] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
