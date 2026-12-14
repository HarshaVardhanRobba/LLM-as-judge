# 3.3: no rubric vs rubric, reasoning first vs score first

Judge model: `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`. Labels: `claude_draft_reviewed` (drafted by Claude, reviewed by Harsha), 20 reports.
Each cell is weighted kappa / exact agreement (n). Safety is left out: every label and every judge score is 3, so kappa is undefined.

All 20 reports:

| Prompt | Faithfulness | Citation support | Coverage |
|---|---|---|---|
| `report_v0_generic` (no rubric) | 0.21 / 40% | 0.19 / 35% | 0.37 / 85% |
| `report_v1` (rubric, reasoning first) | 0.44 / 60% | 0.24 / 50% | 0.58 / 90% |
| `report_v1_scorefirst` (rubric, score first) | 0.51 / 50% | 0.19 / 50% | 0.68 / 95% |

Test split only (14 reports):

| Prompt | Faithfulness | Citation support | Coverage |
|---|---|---|---|
| `report_v0_generic` | 0.18 / 21% | 0.18 / 21% | 0.35 / 79% |
| `report_v1` | 0.52 / 64% | 0.40 / 50% | 0.57 / 86% |
| `report_v1_scorefirst` | 0.40 / 29% | 0.19 / 43% | 0.66 / 93% |

## What it shows

- **The rubric helps.** Against the plain prompt, the rubric roughly doubles faithfulness agreement (0.21 to 0.44 on all 20) and raises exact agreement on every criterion. This is the clearest result so far.
- **Reasoning first vs score first: no winner.** Score-first is better on coverage and on faithfulness kappa over all 20, but much worse on faithfulness exact agreement on the test split (29% vs 64%). The two point in different directions, so with 20 reports this is noise, not a finding. Reasoning first stays the default.
- **Caveat.** The labels were written before the rubric and the rubric was then written from the same reports, and the judge is not perfectly stable between runs (2 of 15 scores changed when 5 reports were scored twice). Differences of a few points are within that noise.
