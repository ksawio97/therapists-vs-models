# Rubric logic

How the rubric was built and how to read its results. The codes themselves, with definitions and scoring rules, are in [`configs/rubric.yaml`](configs/rubric.yaml).

> Labels files store a hash of `configs/rubric.yaml`, so any edit there means labelling again. Explanations go here instead.

## What it measures

Which therapeutic **techniques** can be seen in one written answer. It does not measure how good the answer is, or which therapy its writer practises. Write "the answer uses a cognitive technique", not "this is a CBT answer".

## Source

**MULTI-30**, the Multitheoretical List of Therapeutic Interventions ([Solomonov et al., 2019](https://doi.org/10.1080/10503307.2017.1422216); [free full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6258358/)): a published questionnaire of 30 therapist actions from eight therapy approaches. It was chosen because:

- it describes what a therapist *does*, so it can be checked against the text
- it covers several modern approaches with one instrument, so the codes don't come from sources of different kinds
- it can be used by observers, not only by the therapist or the patient
- LLMs have already been compared with clinicians using categories built on its longer version ([Baldo et al., 2026](https://arxiv.org/abs/2608.21325), preprint)

## How the codes were chosen

1. Start with all 30 items, in their original groups.
2. Leave out items that cannot be seen in a single written reply, or that could only be scored by guessing (table below).
3. Keep every other item as its own code. Items are not merged, and the code is the item number: `M12` = item 12.
4. Add one code that MULTI-30 lacks: `X1`, explaining facts.

That gives 19 MULTI-30 codes + `X1` = 20 codes.

| Group | Codes |
|---|---|
| Common factors | `M3` hope or encouragement, `M11` warmth and acceptance |
| Person-centered | `M4` paraphrasing, `M21` personal meaning |
| Process-experiential | `M5` identifying feelings, `M18` inner conflict |
| Psychodynamic | `M2` links to the past, `M12` function of the problem |
| Interpersonal | `M26` changing relationships, `M27` examining relationships, `M30` relationships as the cause |
| Cognitive | `M13` other explanations, `M20` looking for evidence, `M24` questioning beliefs |
| Behavioral | `M8` teaching a skill, `M9` facing fears, `M19` changing specific behaviour |
| Dialectical-behavioral | `M28` acceptance and change, `M29` nonjudgmental awareness |
| Information (not MULTI-30) | `X1` explaining facts |

### Why `X1` was added

CounselChat answers often explain something general about depression or its treatment, and MULTI-30 has no item for that. Without `X1`, an answer that only explains would score all zeros, as if it did nothing. The definition follows the "psychoeducation" category in Baldo et al. (2026, Appendix H.5.8). Always report it separately from the MULTI-30 items.

### Why `M11` (warmth) was kept

Warmth is partly an impression, like some of the items left out. It was kept because it can be tied to specific sentences, and because it may be a real difference: in another CounselChat study, readers rated LLM answers as more encouraging and respectful than therapists' answers ([Wang et al., 2025](https://arxiv.org/abs/2509.12102)). To limit guessing, it scores 1 only for a specific sympathetic or accepting sentence, not for a friendly tone.

### Items left out

| Item | About | Why it is left out |
|---|---|---|
| | **Cannot be seen in one written reply** | |
| 1 | Setting an agenda or goals for the session | There is no session to plan. |
| 7 | Pointing out behaviour that doesn't match the person's words | Needs a live conversation: its signs are silence, laughter, looking away or changing the topic. |
| 14 | Comparing how the person treats the therapist with their other relationships | The person and the writer have no relationship yet. |
| 16 | Working together as a team | Needs both people to take part, but only one is writing. |
| 17 | Listening carefully | Can only be guessed. Its visible part, paraphrasing, is `M4`. |
| | **Could only be scored by guessing** | |
| 6 | Feelings that were avoided or never expressed | One message rarely shows whether a feeling was avoided before. Encouraging feelings in general is `M5`. |
| 10 | Reviewing or assigning homework | There is no earlier homework and no next session. Suggested exercises are mostly covered by `M8` and `M19`. |
| 15 | Discussing dreams, fantasies or wishes | Describes a two-way discussion, and depends on the person bringing them up. |
| 22 | Seeming interested in the person's experience | An impression of the writer's attitude, not something they do in the text. |
| 23 | Focusing on moment-to-moment experience | Normally done live, while the person describes what they feel right now. |
| 25 | Focusing on a relationship concern | Depends mostly on the question. What the answer does about relationships is covered by `M26`, `M27` and `M30`. |

Leaving items out was this project's decision, not the authors'. They do describe MULTI-30 as modular and adjustable to researchers' needs.

## Scoring

- Each code gets 0 or 1. Every code is rated on its own, so several can be 1, and all zeros is a valid result.
- Score 1 only when you can point to the words that show it. When unsure, score 0 and write why in the notes.
- MULTI-30 uses a 1–5 scale. Here 0 = "not at all typical" and 1 = anything above that, because finer steps are hard to judge in a short text.
- Recommending a professional, or telling the person to talk to someone for support, does not score any code.
- Definitions are paraphrased from the items. Rules added for this project are marked "Our rule" in the YAML file.

## Reading the results

- **Report results per item.** A group is a label for where its items come from, not a score: with items left out, official MULTI-30 subscale scores cannot be computed.
- **Compare therapists with LLMs on the same item, not one approach with another.** Groups have one to three codes, and some items are easier to score than others.
- **Show how often each item occurs next to its kappa.** Cohen's kappa is unreliable for items that are almost always 0 or almost always 1.
- **Treat small differences as exploratory.** With 20 codes and about 25 question pairs, some differences will appear by chance.

## Limitations

- MULTI-30 was validated for whole therapy sessions, so its published reliability does not carry over to single written answers.
- The observers in the MULTI-30 studies were trained; the annotator here is not.
- Some codes are hard even for experts. In Baldo et al. (2026), psychologists agreed poorly on similar categories (Krippendorff's alpha, where 1 is perfect): interpretation 0.45, challenge 0.34, supporting change 0.19. Expect the same for `M12`, for `M13`/`M20`/`M24`, and for `M3`.
- The change to version 3 was made after reading some of the answers it will be used on, so the choice of rubric was not fully blind to the data.
- MULTI-30 has no group for acceptance and commitment therapy (ACT), so the rubric doesn't cover it as an approach.

## Versions

| Version | Date | What it rated |
|---|---|---|
| 1 | 2026-12-02 | Three Viennese schools (Freud, Adler, Frankl), 4 codes each |
| 2 | 2026-12-12 | The same with stricter definitions, plus 3 cognitive-behavioral comparison codes |
| 3 | 2026-12-13 | MULTI-30 techniques + `X1`. Changed after a first try at labelling (2 answers) and reading other therapist answers: the three schools were a poor fit, while practical advice and explanations were common |

Versions 1 and 2 are in the git history. No labels made with them are used.
