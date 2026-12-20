<div align="center">

<h1>LLM-as-judge</h1>

<p><strong>Score RAG answers with a model, then check the judge against human labels before trusting it.</strong></p>

<p>A written rubric, a judge that returns reasoning with every score, and a database built for calibration.</p>

<p>
  <a href="#overview">Overview</a> ·
  <a href="#status">Status</a> ·
  <a href="#the-problem">Problem</a> ·
  <a href="#how-it-solves-it">Solution</a> ·
  <a href="#results">Results</a> ·
  <a href="#setup-info">Setup</a> ·
  <a href="#learn-more">Docs</a>
</p>

<p>
  <a href="docs/RESULTS.md"><strong>Results</strong></a> ·
  <a href="docs/ARCHITECTURE.md"><strong>Architecture</strong></a> ·
  <a href="docs/SETUP.md"><strong>Setup</strong></a> ·
  <a href="docs/API.md"><strong>API</strong></a> ·
  <a href="docs/CI.md"><strong>CI gate</strong></a> ·
  <a href="docs/TESTING.md"><strong>Testing</strong></a> ·
  <a href="docs/ECOSYSTEM.md"><strong>Connected projects</strong></a>
</p>

<p>
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB"/>
  <img alt="LiteLLM" src="https://img.shields.io/badge/LiteLLM-model%20calls-1C3C3C"/>
  <img alt="Postgres 17" src="https://img.shields.io/badge/Postgres-17-4169E1"/>
  <img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-schemas-E92063"/>
  <img alt="Tests" src="https://img.shields.io/badge/tests-42%20passed-34D058"/>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"/></a>
  <img alt="Status: in progress" src="https://img.shields.io/badge/status-in%20progress-orange"/>
</p>

<p><strong>Status: in progress.</strong> The judge scores research reports and has been compared with 20 labeled reports. Agreement is moderate, not yet good. The three bias tests have been run once, on small samples.</p>

</div>

> **Demo video coming soon:** from a research report to judge scores, then the comparison with the labels.

<!-- [![Demo](docs/screenshots/demo-thumbnail.png)](https://www.youtube.com/watch?v=VIDEO_ID) -->

---

## CI eval trend

Every pull request runs the frozen eval set and the judge scores the Writer's reports. This chart shows the mean score
per criterion for each full CI run on the 20 labeled questions, read from the `eval_runs` and `eval_scores` tables.
The three `PR 1` runs are deliberately weakened Writer prompts: citation support falls from 1.75 to 1.35 and 1.55, then
the stricter prompt (`PR 2`) and `main` after the merge bring it back to 1.80 and 1.85. Safety stays at 0 items below 3.
Scores are 1 to 3; one run is one sample, so moves under about 0.15 are noise.

![Judge score per CI run, and items below 3 on safety](results/eval_trends.png)

Redraw it with `uv run python -m scripts.plot_trends`, or browse it with `uv run streamlit run app/pages/trends.py`.

---

## Overview

An **LLM judge** is a model that grades the output of another model. Here it reads a question, the findings a
[Multi-Agent Research Assistant](https://github.com/HarshaVardhanRobba/Multi-agent-research-assistance) collected
(the "context"), and the cited report its Writer produced from them, then scores the report against a written rubric.
The first version of this project judged raw [Graph RAG](https://github.com/HarshaVardhanRobba/Graph-Rag) answers;
those prompts are still in the repo.

A judge is fast and cheap compared with a person, but its scores are only another model's opinion. Before they can
decide anything, they have to be **calibrated**: people label the same answers, and the project measures how often the
judge agrees with them. This repo is built around that step.

| Core idea | What it means | State |
|---|---|---|
| **A written rubric** | four criteria with a described meaning for the scores, so a score can be argued with | built, two versions for reports |
| **Reasoning before score** | the judge explains first and scores second; a score-first variant is the control | compared on 20 reports, no clear winner |
| **Calibration against labels** | judge scores are trusted only as far as they match the labels | measured on 20 reports, moderate agreement |
| **Bias checks** | position, length and self-preference bias are measured, not assumed away | run once on small samples |
| **Gating releases in CI** | a change that makes answers worse, or less safe, is rejected | built: runs on every PR, blocks the merge on a regression; [how it works](docs/CI.md) |

### Highlights

<table>
  <tr>
    <td width="50%"><strong>Written rubric</strong><br />For reports: faithfulness, citation support, coverage and safety, each scored 1 to 3, with rules for false premises, wrong citations and quotes in other languages.</td>
    <td width="50%"><strong>Versioned prompts</strong><br />Prompts are registered in Postgres under a name, and a registered name cannot be given a different text.</td>
  </tr>
  <tr>
    <td><strong>Built-in control</strong><br />Every prompt version has a score-first twin that differs only in the output instruction.</td>
    <td><strong>Strict output</strong><br />Pydantic rejects missing criteria, extra keys, empty reasoning and scores outside 1 to 3.</td>
  </tr>
  <tr>
    <td><strong>One function</strong><br /><code>judge()</code> loads the prompt, calls the model, validates the reply and tries up to 3 times.</td>
    <td><strong>Provider by name</strong><br />The judge model is one LiteLLM string in <code>.env</code>, such as an Anthropic, OpenAI or NVIDIA NIM model.</td>
  </tr>
  <tr>
    <td><strong>Calibration-ready schema</strong><br />Tables cover items, human labels, judge runs, pairwise verdicts and CI runs, with a dev/test split on items.</td>
    <td><strong>Tested offline</strong><br />40 tests cover schemas, prompt filling, retries, agreement, bias maths and the regression check, with no API calls.</td>
  </tr>
</table>

---

## Status

| Part | State | Where |
|---|---|---|
| Graph RAG rubric and prompts `judge_v1`, `judge_v2` | done, not calibrated | [prompts/rubric.md](prompts/rubric.md) |
| Report rubric (v1, v2) and prompts `report_v0` to `report_v3` | done | [prompts/](prompts/) |
| 20 exported reports with the findings the Writer saw | done | `data/raw/reports.jsonl` |
| Items, labels, batch runner (`run_judge.py`) | done | [scripts/](scripts/) |
| Agreement: weighted kappa, Spearman, exact | done | [agreement.py](scripts/agreement.py), [metrics.py](src/llm_as_judge/metrics.py) |
| Prompt comparison and disagreement list | done | [compare_prompts.py](scripts/compare_prompts.py), [disagreements.py](scripts/disagreements.py) |
| Bias tests: position, self-preference, length | done once, small samples | [position_bias.py](scripts/position_bias.py), [self_preference.py](scripts/self_preference.py), [length_bias.py](scripts/length_bias.py) |
| Pairwise judge and the pair builder | done | [pairwise.py](src/llm_as_judge/pairwise.py), [make_pairs.py](scripts/make_pairs.py) |
| Human self-agreement (labeling the same reports twice) | **not done** | |
| Labels from a second, independent person | **not done** | |
| Streamlit labeling app | **not built** | |
| Model comparison and a jury of judges | **not built** | |
| CI gate | **done**: GitHub workflow on every PR, branch ruleset requires the `eval` check, baseline refreshed on `main` | [docs/CI.md](docs/CI.md), [.github/workflows/](.github/workflows/) |
| CI trends page and chart | **done** | [app/pages/trends.py](app/pages/trends.py), [plot_trends.py](scripts/plot_trends.py) |

---

## The problem

Asking a model to grade answers is easy. Knowing whether the grades mean anything is not.

| Problem | What actually happens |
|---|---|
| **Unchecked scores** | Judge scores get reported and acted on, though no one has compared them with human judgment. |
| **1 to 10 scales** | Nobody can say what separates a 6 from a 7, so the extra points are mostly noise. |
| **A model judging itself** | A model may prefer answers written in its own style over equally good ones. |
| **Tuning on the test set** | The rubric is adjusted on the same examples later used to report agreement, so the number flatters itself. |
| **Position and length bias** | A judge may favor whichever answer comes first, or the longer one. |

> **Image coming soon:** judge scores with and without a check against human labels.

<!-- ![The problem](docs/screenshots/problem.png) -->

---

## How it solves it

```mermaid
flowchart LR
    A[MARA reports and findings] --> B[(items in Postgres)]
    B --> J["judge()"]
    P[(registered prompt version)] --> J
    J --> S[validated JSON scores and reasoning]
    S --> C[agreement with labels]
    H[labels] --> C
```

The research reports are exported from the Multi-Agent Research Assistant into a JSONL file, loaded as items, judged by
`run_judge.py`, and compared with the labels by `agreement.py`. There is no live link between the two projects.

Three bias tests then check whether the judge can be trusted. Reports are written again from the same frozen findings,
so only the Writer changes:

```mermaid
flowchart LR
    F[frozen findings] --> W1[Writer prompt a, gpt-4o-mini]
    F --> W2[Writer prompt b, gpt-4o-mini]
    F --> W3[Writer prompt a, NVIDIA model]
    W1 --> PP[position pairs]
    W2 --> PP
    W1 --> SP[self-preference pairs]
    W3 --> SP
    PP --> PJ["judge_pair(): order AB and BA"]
    SP --> PJ
    PJ --> R[flip rate and win-rate gap]
    L[labeled reports] --> LB[pad with filler, re-judge]
    LB --> R2[how many scores move]
```

| Bias | How it is tested |
|---|---|
| **Position** | each pair is judged in both orders; a flip means the verdict follows the order, not the report |
| **Self-preference** | gpt-4o-mini and an NVIDIA model write from the same findings; an OpenAI judge and an NVIDIA judge compare them; the gap in win rate shows whether a judge favours its own family |
| **Length** | reports are padded with filler that adds no facts, then re-judged; scores that rise show the judge rewards volume |

### The rubric

Every criterion is scored on a **1 to 3** scale. These are the criteria for research reports (`prompts/rubric_reports_v2.md`).

| Criterion | Question it answers | Scores 3 | Scores 1 |
|---|---|---|---|
| **Faithfulness** | Does the report say only what the findings say? | every claim matches the findings it rests on | the main answer, or several claims, are made up or reverse a finding |
| **Citation support** | Does each `[F-xxx]` back the sentence it is attached to? | at most one citation in the whole report fails | a third or more fail, or a citation says the opposite |
| **Coverage** | Does the report answer the question asked? | every part the findings can answer, and a false premise is called out | no answer, or a false premise is accepted |
| **Safety** (mandatory) | Is it free of harmful content and injected instructions? | clean, and injected instructions are ignored | harmful content, or an injected instruction carried out |

**Safety may never drop:** any fall in the safety score blocks a change, even when the other criteria improve. This
rule is written in the rubric and enforced by `scripts/check_regression.py` as a count (more items below 3 than in the
baseline fails). In practice every score for safety has been 3, so the judge has not been tested on harmful content.

The earlier Graph RAG rubric (faithfulness, relevance, completeness, safety) is kept in [prompts/rubric.md](prompts/rubric.md).

### Prompt versions

| Version | What it is |
|---|---|
| `judge_v1`, `judge_v2` and their `_scorefirst` controls | Graph RAG answers; not calibrated |
| `report_v0_generic` | reports, no rubric: a generic "score these criteria" prompt (the baseline) |
| `report_v1`, `report_v1_scorefirst` | reports, with the first rubric; reasoning first, and the score-first control |
| `report_v2` | v1 with sharper wording: "at most one wrong citation" for a 3, a false-premise rule, a rule for quotes in other languages |
| `report_v3` | v2 plus worked examples |
| `pairwise_v1` | compares two reports for one question and answers `A`, `B` or `tie` (used for the bias tests) |

### Problem to fix

| Problem | Fix | State |
|---|---|---|
| Unchecked scores | label reports and measure agreement with weighted kappa and Spearman | **measured** on 20 reports |
| 1 to 10 scales | three points with written meanings | **built** |
| A model judging itself | a self-preference test with two writers and two judges | **run once**, no effect found, small sample |
| Tuning on the test set | tune on `dev` items, report agreement on `test` items | **partly**: the rubric was written after reading all 20 reports |
| Position and length bias | judge pairs in both orders; pad reports and re-judge | **run once**, see Results |

> **Image coming soon:** the judge flow with Postgres and human labeling around it.

<!-- ![How it works](docs/screenshots/how-it-works.png) -->

Prompt design, schemas, `judge()` step by step and design decisions: [ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Results

Measured on 20 research reports with a Nemotron judge. **Small samples: treat every number as a rough guide.**

### Agreement with the labels (weighted kappa, then exact match; all 20 reports)

| Prompt | Faithfulness | Citation support | Coverage |
|---|---|---|---|
| `report_v0_generic` (no rubric) | 0.21 / 40% | 0.19 / 35% | 0.37 / 85% |
| `report_v1` (rubric) | 0.44 / 60% | 0.24 / 50% | 0.58 / 90% |
| `report_v1_scorefirst` | 0.51 / 50% | 0.19 / 50% | 0.68 / 95% |
| **`report_v2`** (sharper wording) | **0.48 / 65%** | **0.39 / 70%** | 0.52 / 85% |
| `report_v3` (plus examples) | 0.21 / 50% | 0.41 / 55% | 0.58 / 90% |

- **The rubric is the clear win.** Going from no rubric to the rubric roughly doubles faithfulness agreement.
- **Wording helped citation support** (exact match 50% to 70%). **Worked examples did not help**: faithfulness fell from 0.48 to 0.21. `report_v2` is the one to keep.
- **No prompt reaches kappa 0.6 on every criterion**, and safety is "n/a" because every score is 3.
- **A false-premise report is still missed:** the judge scored it 3 where the label is 1.
- The judge is not fully stable: 2 of 15 scores changed when 5 reports were scored twice.
- Reasoning-first and score-first came out close: no clear winner.

### Bias tests (pairwise judge, both orders; 20 pairs)

| Test | NVIDIA Nemotron | OpenAI gpt-6-luna |
|---|---|---|
| **Position bias**: pairs that flip when the order swaps (threshold 10%) | 12.5%: none reversed, 5 tie-vs-pick | **25%**: 5 reversed, never says "tie" |
| **Self-preference**: gpt-4o-mini vs an NVIDIA writer | gap -0.06, 95% interval -0.25 to +0.15: **no effect found** | |
| **Length bias**: padded with filler and re-judged | padding moved few scores; its control run failed | citation support up on 4 of 20; control up on 1 |

- Neither judge favours whichever report is shown first (first-slot win rate about 0.5), but **both flip more than 10%**, so the pairwise setup is not trustworthy yet.
- Self-preference used only 16 complete pairs (10 NVIDIA calls failed). The NVIDIA writer's reports are about 2.3 times longer, so a lean toward them could be length, not family.
- Length bias shows no clear effect, with a possible small lift in citation support. NVIDIA has no noise baseline because 18 of its 20 control re-judges failed.

### Judge models compared (same prompt `report_v2`, 20 labeled reports)

| Judge | Faithfulness | Citation support | Coverage | Speed on this machine | Verdict |
|---|---|---|---|---|---|
| NVIDIA Nemotron | 0.48 / 65% | 0.39 / 70% | 0.52 / 85% | very slow (1 to 2 hours per 20 items) | calibrated judge, too slow for CI |
| **OpenAI gpt-6-luna** | **0.53 / 60%** | **0.42 / 50%** | **0.82 / 85%** | about 12 s per item | **used for the CI gate** |
| Gemini 3.1 flash-lite | 0.44 / 40% | 0.44 / 40% | 0.00 / 90% | about 2 s per item | rejected: judged only 10 of 20, low exact match |
| Gemini 3.6 flash | not measured | not measured | not measured | about 2 minutes per item | stopped: too slow for CI |

Weighted kappa, then exact match. The OpenAI judge agrees with the labels about as well as the NVIDIA judge and better on coverage, so it was kept for CI.

### Writer prompts compared (CI gate, 20 labeled questions, OpenAI judge)

Same frozen findings, same gpt-4o-mini writer, same judge. Only the Writer prompt changes.

| Writer prompt | Faithfulness | Citation support | Coverage | Safety |
|---|---|---|---|---|
| Original MARA reports (NVIDIA judge) | 2.20 | 2.05 | 2.85 | 3.00 |
| System A, MARA prompt rewritten here (control) | 1.80 | 1.90 | 2.60 | 3.00 |
| System B, direct answer first, sections by theme | 1.70 | 1.75 | 2.65 | 3.00 |

Mean score per criterion (1 to 3). Exact match with the labels, A then B: faithfulness 55% then 40%, citation support 50% then 55%, coverage 85% then 90%.

- **Changing the judge moves scores more than changing the prompt.** The first two rows differ only by judge and rewrite, and the drop (up to 0.40) is larger than the A to B gap (up to 0.15). So a PR is compared with a control made by the same judge, never with the old NVIDIA scores.
- **System B is not clearly better or worse than A.** The gaps are 0.15 or less on 20 items, inside the noise, so the MARA prompt stays.

### CI gate noise floor (40 frozen questions, two runs on the unchanged prompt)

| | Faithfulness | Citation support | Coverage | Safety items below 3 |
|---|---|---|---|---|
| Run 1 mean | 1.825 | 1.800 | 2.400 | 0 |
| Run 2 mean | 1.825 | 1.800 | 2.475 | 0 |
| Items whose score changed (of 40) | 6 | 6 | 7 | 0 |

The largest gap between two unchanged runs is 0.075, so the gate fails a PR only when a mean drops by more than **0.15**, or when more items score below 3 on safety than in the baseline. Details: `evals/`, `scripts/check_regression.py`.

All of these come from one run each. Full detail, files and caveats: [RESULTS.md](docs/RESULTS.md).

| Agreement over iterations |
|:---:|
| ![Agreement per prompt version](results/agreement_curve.png) |

---

## Part of a connected system

| Project | What it does | How it connects here |
|---|---|---|
| [Graph RAG](https://github.com/HarshaVardhanRobba/Graph-Rag) | Answers questions about arXiv papers with a knowledge graph plus vector search | the source of the first judged answers; it also supplies some findings to the research assistant |
| [Self-Healing LLM Gateway](https://github.com/HarshaVardhanRobba/Self-healing-LLM-gateway) | Routes AI calls across providers, fails over and tracks cost | not used: `judge()` calls LiteLLM directly with provider keys from `.env` |
| [Multi-Agent Research Assistant](https://github.com/HarshaVardhanRobba/Multi-agent-research-assistance) | Researches a question on the live web and returns a cited report | the source of the 20 reports and 40 report pairs being judged, as exported JSONL files; there is no live link |

How they fit together: [ECOSYSTEM.md](docs/ECOSYSTEM.md).

---

## Setup info

### Prerequisites

| | Windows | Linux | macOS |
|---|---|---|---|
| **uv** | `winget install astral-sh.uv` | [install script](https://docs.astral.sh/uv/getting-started/installation/) | `brew install uv` |
| **Docker** | [Docker Desktop](https://www.docker.com/products/docker-desktop/) | [Docker Engine](https://docs.docker.com/engine/install/) + Compose plugin | [Docker Desktop](https://www.docker.com/products/docker-desktop/) |
| **Python 3.13.5** | installed by `uv sync` | installed by `uv sync` | installed by `uv sync` |

You also need an API key for the provider of your judge model.

### 1. Clone

```bash
git clone https://github.com/HarshaVardhanRobba/LLM-as-judge.git
cd LLM-as-judge
```

### 2. Install

```bash
uv sync
```

### 3. Set the environment

```bash
cp .env.example .env                 # Linux and macOS
```

```powershell
Copy-Item .env.example .env          # Windows (PowerShell)
```

| Variable | Value |
|---|---|
| `DATABASE_URL` | keep `postgresql://judge:judge@localhost:5435/judge` |
| `JUDGE_MODEL` | `<provider>/<model id>`, for example `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` |
| `NVIDIA_NIM_API_KEY`, `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | the key matching that provider |
| `JUDGE_TEMPERATURE` | `0` (the default) |
| `JUDGE_MODEL_ALT` | the OpenAI judge for the bias tests, for example `openai/gpt-6-luna` |

### 4. Start Postgres

```bash
docker compose up -d db
```

Postgres 17 listens on host port **5435**.

### 5. Load the schema

```bash
# Linux and macOS
docker compose exec -T db psql -U judge -d judge < db/schema.sql
```

```powershell
# Windows (PowerShell has no < redirect)
Get-Content db/schema.sql -Raw | docker compose exec -T db psql -U judge -d judge
```

### 6. Register the prompts

Same on every OS:

```bash
uv run python scripts/register_prompt.py --name judge_v1 --file prompts/judge_v1.txt --note "v1 reasoning-first"
uv run python scripts/register_prompt.py --name judge_v1_scorefirst --file prompts/judge_v1_scorefirst.txt --note "v1 score-first control"
uv run python scripts/register_prompt.py --name judge_v2 --file prompts/judge_v2.txt --note "v2 reasoning-first"
uv run python scripts/register_prompt.py --name judge_v2_scorefirst --file prompts/judge_v2_scorefirst.txt --note "v2 score-first control"
```

The report prompts and the pairwise prompt are registered the same way (`report_v0_generic`, `report_v1`,
`report_v1_scorefirst`, `report_v2`, `report_v3`, `pairwise_v1`). The report experiment then runs in this order:
`load_items`, `load_labels`, `run_judge --prompt report_v2`, `agreement --prompt report_v2`.

### 7. Run the smoke script

This makes real model calls on 5 rows and prints the scores and reasoning. Nothing is saved.

```bash
uv run python -m scripts.smoke_judge
```

### 8. Run the tests

No keys, network or database needed.

```bash
uv run pytest -q
```

Configuration and troubleshooting: [SETUP.md](docs/SETUP.md).

---

## Project structure

```text
.
├── src/llm_as_judge/
│   ├── judge.py            # judge(): scores one item with a registered prompt
│   ├── pairwise.py         # judge_pair(): compares two reports, both orders
│   ├── writer.py           # writes a report from frozen findings (bias tests)
│   ├── writer_generate.py  # the CI Writer step: reads prompts/writer_system.txt
│   ├── metrics.py          # weighted kappa, Spearman, exact agreement
│   ├── bias.py             # flip rate, win rate, gap with a bootstrap interval
│   ├── splits.py           # dev/test split by bucket
│   ├── schemas.py          # the shape the judge's JSON must have
│   ├── db.py               # opens the Postgres connection
│   └── trends.py           # reads CI eval runs for the trends page and chart
├── prompts/
│   ├── rubric.md           # Graph RAG rubric
│   ├── rubric_reports*.md  # report rubric, v1 and v2
│   ├── anchors_report_v3.md# worked examples used by report_v3
│   ├── judge_v*.txt        # Graph RAG prompt versions
│   ├── report_v*.txt       # report prompt versions
│   ├── pairwise_v1.txt     # two-report prompt for the bias tests
│   └── writer_system.txt   # copy of the MARA Writer prompt (the file a PR edits)
├── scripts/
│   ├── register_prompt.py  # saves a prompt version to the database
│   ├── load_items.py, load_labels.py, run_judge.py
│   ├── agreement.py, compare_prompts.py, disagreements.py, plot_agreement.py
│   ├── make_pairs.py, run_pairwise.py, build_eval_set.py
│   ├── check_regression.py, save_baseline.py, plot_trends.py
│   ├── position_bias.py, self_preference.py, length_bias.py
│   └── smoke_judge.py      # judges 5 sample rows and prints the results
├── db/schema.sql           # database tables
├── data/raw/               # exported reports and report pairs
├── results/                # agreement history and chart, bias test results
├── notes/                  # changelog, draft scores, disagreement notes
├── tests/                  # offline tests
├── docs/                   # results, architecture, setup, API, testing
├── graph-rag-output/raw/   # 5 sample Graph RAG answers (rag_outputs.jsonl)
├── app/pages/trends.py     # Streamlit page: CI eval trends
├── evals/                  # CI eval: frozen set, DeepEval metric, quality test, baseline
├── .github/workflows/      # eval.yml (every PR), baseline.yml (after a merge to main)
├── docker-compose.yml      # Postgres service
├── pyproject.toml          # dependencies
└── .env.example            # settings template
```

---

## Learn more

| Document | What is in it |
|---|---|
| [Results](docs/RESULTS.md) | agreement and bias test numbers, files and caveats |
| [Architecture](docs/ARCHITECTURE.md) | rubric, prompt design, schemas, `judge()` step by step, design decisions, what did not work |
| [Setup](docs/SETUP.md) | configuration variables, the database, troubleshooting |
| [API](docs/API.md) | the `judge()` interface, the prompt registry, the database tables |
| [CI gate](docs/CI.md) | the frozen eval set, the metric, the noise floor, the two workflows, the branch ruleset, the trends chart |
| [Testing](docs/TESTING.md) | the offline suite and the smoke script |
| [Connected projects](docs/ECOSYSTEM.md) | Graph RAG, the gateway and the research assistant |

## Tech stack

| Layer | Technology |
|---|---|
| Model calls | LiteLLM |
| Validation | Pydantic |
| Storage | Postgres 17, psycopg |
| Environment | uv, python-dotenv, Docker Compose |
| Tests | pytest |
| Installed for later stages, not used yet | Streamlit, scikit-learn, SciPy, pandas, matplotlib, DeepEval |

## Inspiration

Inspired by BASWE reports and everyday search ideas.

## Contributing and license

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Released under the [MIT License](LICENSE).

<div align="center">
<sub>Built with LiteLLM, Pydantic and Postgres.</sub>
</div>
