-- LLM-as-judge schema (PostgreSQL 17).
-- Safe to re-run: every table uses IF NOT EXISTS.

-- Evaluation items: question/context/answer triples to be labeled and judged.
CREATE TABLE IF NOT EXISTS items (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question    TEXT        NOT NULL,
    context     TEXT,
    answer      TEXT        NOT NULL,
    bucket      TEXT        NOT NULL CHECK (bucket IN ('easy', 'hard', 'adversarial', 'broken')),
    split       TEXT        NOT NULL CHECK (split IN ('dev', 'test')),
    source      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Human labels. pass_no = 2 marks a re-label of the same item by the same labeler.
CREATE TABLE IF NOT EXISTS labels (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_id     BIGINT      NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    criterion   TEXT        NOT NULL,
    score       INT         NOT NULL,
    note        TEXT,
    labeler_id  TEXT        NOT NULL,
    pass_no     SMALLINT    NOT NULL DEFAULT 1 CHECK (pass_no IN (1, 2)),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (item_id, criterion, labeler_id, pass_no)
);

-- Judge prompt versions (judge_v1, judge_v2, ...).
CREATE TABLE IF NOT EXISTS prompt_versions (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        TEXT        NOT NULL UNIQUE,
    body        TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    change_note TEXT
);

-- One judge run = one prompt version + model + temperature over one split.
CREATE TABLE IF NOT EXISTS judge_runs (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prompt_version_id BIGINT      NOT NULL REFERENCES prompt_versions (id),
    model             TEXT        NOT NULL,
    temperature       REAL        NOT NULL,
    split             TEXT        NOT NULL CHECK (split IN ('dev', 'test')),
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS judge_scores (
    run_id     BIGINT NOT NULL REFERENCES judge_runs (id) ON DELETE CASCADE,
    item_id    BIGINT NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    criterion  TEXT   NOT NULL,
    score      INT,
    reasoning  TEXT,
    raw_json   JSONB,
    PRIMARY KEY (run_id, item_id, criterion)
);

-- Answer pairs for pairwise bias probes.
CREATE TABLE IF NOT EXISTS pairs (
    id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question  TEXT NOT NULL,
    context   TEXT,
    answer_a  TEXT NOT NULL,
    answer_b  TEXT NOT NULL,
    source_a  TEXT,
    source_b  TEXT,
    pair_type TEXT NOT NULL CHECK (pair_type IN ('position', 'length', 'self_pref'))
);

-- "order" is a reserved word in SQL, so it must stay double-quoted in queries.
CREATE TABLE IF NOT EXISTS pairwise_verdicts (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pair_id     BIGINT      NOT NULL REFERENCES pairs (id) ON DELETE CASCADE,
    judge_model TEXT        NOT NULL,
    "order"     TEXT        NOT NULL CHECK ("order" IN ('AB', 'BA')),
    verdict     TEXT        NOT NULL CHECK (verdict IN ('A', 'B', 'tie')),
    reasoning   TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- CI eval runs, one per PR/commit check.
CREATE TABLE IF NOT EXISTS eval_runs (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    git_sha              TEXT        NOT NULL,
    pr_number            INT,
    branch               TEXT,
    judge_prompt_version TEXT        REFERENCES prompt_versions (name),
    rag_prompt_hash      TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    passed               BOOLEAN
);

CREATE TABLE IF NOT EXISTS eval_scores (
    eval_run_id BIGINT NOT NULL REFERENCES eval_runs (id) ON DELETE CASCADE,
    item_id     BIGINT NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    criterion   TEXT   NOT NULL,
    score       INT,
    PRIMARY KEY (eval_run_id, item_id, criterion)
);
