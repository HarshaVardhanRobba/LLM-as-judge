# Results

[← Back to README](../README.md)

**No calibration result exists yet.** There are no human labels, no stored judge runs and no analysis code. This page
records what will be measured and how. Every method below is a plan.

## Planned measurements

| Measure | How it will be measured | Value |
|---|---|---|
| Judge-human agreement | per criterion, weighted Cohen's kappa and Spearman correlation between judge scores and human labels on `test` items | _coming soon_ |
| Human self-agreement | the same labeler scores items twice (`labels.pass_no` 1 and 2); weighted kappa between the passes | _coming soon_ |
| Position bias | each answer pair judged in both orders (`AB`, `BA`); share of pairs whose preferred answer changes | _coming soon_ |
| Length bias | pairs of type `length`; how often the longer answer wins when it is no better | _coming soon_ |
| Self-preference bias | pairs of type `self_pref`; how often a judge picks the answer written by its own model, compared with another judge | _coming soon_ |
| Reasoning-first vs score-first | the same items judged with `judge_v2` and `judge_v2_scorefirst`; agreement with human labels for each | _coming soon_ |

Self-agreement matters because it shows what to expect from the judge: if one person does not agree with themselves
on a criterion, a low judge-human number on it points at the rubric first.

## What has to be built first

| Needed | For |
|---|---|
| Items loaded into the `items` table with a `bucket` and a `split` | everything |
| A batch runner that writes `judge_runs` and `judge_scores` | agreement, field order |
| A labeling app that writes `labels` | agreement, self-agreement, field order |
| A pairwise judge prompt and runner that writes `pairwise_verdicts` | the three bias measures (`judge()` scores one answer, not pairs) |
| Analysis code | all numbers |

The comparison of field order should use `judge_v2`, not `judge_v1`: the first rubric told the judge to write the
reasoning and then the score, which contradicts the `judge_v1_scorefirst` output instruction.

## What has been run

The smoke script has run `judge_v1` on 5 sample rows (see [TESTING.md](TESTING.md#smoke-script)). It shows that the
pipeline works. It says nothing about how accurate the judge is.
