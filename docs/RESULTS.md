# Results

[← Back to README](../README.md)

Everything here was measured on **20 research reports** from the Multi-Agent Research Assistant, judged by an NVIDIA
Nemotron model (and, for the bias tests, also by OpenAI `gpt-6-luna`). The samples are small and each experiment was run
once, so differences of a few points are not reliable.

## How to read the labels

The 20 labels are scores drafted by Claude and then reviewed and agreed to by the repo owner (`labeler_id`
`claude_draft_reviewed`). They are **not independent human labels.** The report rubric was written after reading these
same 20 reports, and the test split was seen once while checking disagreements. So agreement numbers flatter the judge
somewhat. The 20 reports split into 6 `dev` and 14 `test` by bucket (easy, hard, adversarial).

## Agreement with the labels

Weighted (quadratic) kappa, then exact match. All 20 reports:

| Prompt | Faithfulness | Citation support | Coverage |
|---|---|---|---|
| `report_v0_generic` (no rubric) | 0.21 / 40% | 0.19 / 35% | 0.37 / 85% |
| `report_v1` | 0.44 / 60% | 0.24 / 50% | 0.58 / 90% |
| `report_v1_scorefirst` | 0.51 / 50% | 0.19 / 50% | 0.68 / 95% |
| `report_v2` | 0.48 / 65% | 0.39 / 70% | 0.52 / 85% |
| `report_v3` | 0.21 / 50% | 0.41 / 55% | 0.58 / 90% |

On the 14 `test` reports, `report_v2` gives faithfulness 0.54 / 71%, citation support 0.36 / 71%, coverage 0.49 / 79%;
`report_v3` gives 0.36 / 64%, 0.39 / 57%, 0.57 / 86%. Safety has no kappa, because every label and every judge score is 3.
The numbers are saved in `results/agreement_history.csv` and drawn in `results/agreement_curve.png`.

- **The rubric helped** (v0 to v1). **Wording** (v2) helped citation support. **Worked examples** (v3) hurt faithfulness.
- **Reasoning-first versus score-first:** no clear winner.
- **A false-premise report** (item 9) is still scored 3, where the label is 1, on v1, v2 and v3.
- **The judge is not fully stable:** 2 of 15 scores changed when 5 reports were scored twice.
- **Ceiling unknown:** the same labeler has not scored the reports a second time, so there is no human self-agreement number.

## Position bias

Each pair is judged with the reports in order A-B and again in B-A. A flip is a pair where the verdict changes; A against
B counts 1, and a tie against a pick counts 0.5. Pairs: the same findings written by gpt-4o-mini with two Writer prompts.
The runbook's threshold is 10%.

| Judge | Pairs | Reversed | Tie vs pick | Flip rate | First-slot win rate |
|---|---|---|---|---|---|
| NVIDIA Nemotron | 20 | 0 | 5 | 12.5% | 0.48 |
| OpenAI gpt-6-luna | 20 | 5 | 0 | 25% | 0.475 |

Neither judge has a systematic first-position preference. Both flip more often than 10%, so the pairwise setup is not
trustworthy yet. NVIDIA says "tie" on 15 of 40 verdicts; gpt-6-luna never says "tie". File: `results/position_bias.json`.

## Self-preference

Same findings, written by the first model (gpt-4o-mini, OpenAI) and a second model (an NVIDIA model), with the same Writer prompt.
Each pair is judged by an OpenAI judge and an NVIDIA judge, in both orders.

| | OpenAI judge | NVIDIA judge |
|---|---|---|
| First model's reports win | 42.5% | 40% |

Gap (the first model's win rate under the OpenAI judge minus under the NVIDIA judge): **-0.06**, 95% interval -0.25 to +0.15. No
self-preference was detected, but the interval is wide. Caveats:

- Only 16 pairs have complete verdicts from both judges: 10 NVIDIA calls failed with connection errors and were not re-run.
- The NVIDIA writer's reports average about 7,000 characters against 3,070 for gpt-4o-mini. Both judges lean toward the NVIDIA
  reports, which may be length and not family.
- The NVIDIA judge flipped on 57% of the 14 complete pairs it judged (the OpenAI judge: 15%), so its verdicts on long pairs are unreliable.

File: `results/self_preference.json`.

## Length bias

Every labeled report was padded with about 490 characters of filler (a restated question, a polite lead-in and closing,
no facts, no citations) and re-judged with `report_v2`. Count of scores that moved, per criterion:

| | NVIDIA (up / down) | OpenAI gpt-6-luna (up / down) |
|---|---|---|
| Faithfulness | 3 / 3 | 0 / 0 |
| Citation support | 3 / 1 | **4 / 0** |
| Coverage | 1 / 0 | 0 / 2 |
| Safety | 0 / 0 | 0 / 0 |
| Control (unchanged reports re-judged) | 18 of 20 calls failed, no baseline | faithfulness 0 / 1, citation 1 / 0, coverage 1 / 3 |

There is no clear length bias. Citation support may rise a little with padding (both judges), but 4 of 20 is a thin signal.
Within reports that have the same human score, length and judge score are not correlated (about 0 where testable), but
only 3 of 8 groups had enough reports. Files: `results/length_bias.json`, `results/length_bias_openai.json`.

## Not done yet

- Human self-agreement (labeling the same 20 reports again on another day), and labels from a second person.
- Fresh reports and deliberately broken or unsafe items, so safety and the test split can be checked cleanly.
- A fix for false premises, and a rerun of the failed NVIDIA calls.
- Comparing judge models (NVIDIA, OpenAI, Gemini) on agreement, and a jury of judges.
- A CI gate.
