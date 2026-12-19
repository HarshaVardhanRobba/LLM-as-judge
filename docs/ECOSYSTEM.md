# Connected projects

[← Back to README](../README.md)

```
 Graph RAG ──(optional 2nd source)──► Multi-Agent Research Assistant ──exported reports + findings──► LLM-as-judge (this repo)
                                                  │                                                  calls LiteLLM directly,
                                                  │ model calls                                       not the gateway
                                                  ▼
                                    OpenAI (direct), not the gateway
```

| Project | Job | Link to this repo |
|---|---|---|
| [Multi-Agent Research Assistant](https://github.com/HarshaVardhanRobba/Multi-agent-research-assistance) | researches the live web and writes cited reports | **its reports are what gets judged**, and its findings are the "context" |
| [Graph RAG](https://github.com/HarshaVardhanRobba/Graph-Rag) | answers questions about arXiv papers | supplied the first 5 judged answers; also a second source of findings for the research assistant |
| [Self-Healing LLM Gateway](https://github.com/HarshaVardhanRobba/Self-healing-LLM-gateway) | routes model calls across providers with failover and cost tracking | not used by this repo; Graph RAG calls go through it |

## Multi-Agent Research Assistant

The research assistant splits a question into sub-questions, searches the web and an index of arXiv papers, saves
**findings** (a claim plus the exact quote it came from), and a Writer model writes a cited report from the findings only.

The link is files. A small export script in the assistant's repo runs a list of questions through its API, reads the
trace of each run, and writes one JSON row per question.

| Field | Meaning |
|---|---|
| `question` | what was asked |
| `report` | the cited report as the Writer wrote it, without the code-generated verification notes |
| `context` | exactly what the Writer received: the question, the findings under their sub-questions, with quotes and sources |
| `findings` | the findings as structured data (id, claim, quote, source, origin `web` or `graphrag`) |
| `bucket` | `easy`, `hard` or `adversarial` |

Files used here: `data/raw/reports.jsonl` (20 reports that were labeled) and `data/raw/pair_reports.jsonl` (20 more
questions whose findings were used for the bias tests). The context for the judge is the findings, so the judge checks the
report against what the Writer saw, not against the real web.

To make this possible the assistant's trace was changed to record the Writer's exact input. In the bias tests the
findings stay fixed and only the Writer changes (the Writer prompt, or the model family), so any difference between two
reports comes from the Writer.

Things to know:

- The assistant's Writer is `gpt-4o-mini`, called on OpenAI directly. Its README says calls go through the gateway; the code does not.
- The bias tests write reports with this repo's own `writer.py`, which calls LiteLLM with the provider named in the model
  string, so a gateway cannot swap one family for another.
- The judge model (NVIDIA Nemotron) is from a different family than the Writer, to limit self-preference.

## Graph RAG

Graph RAG extracts entities and relations from paper chunks into Neo4j and embeds the same chunks in Postgres with
pgvector. A router picks vector search, graph search or both, and the answer cites its source chunks.

The first version of this project judged its answers. The file [rag_outputs.jsonl](../graph-rag-output/raw/rag_outputs.jsonl)
holds 5 exported rows (`question`, `context`, `answer`, `route`, `bucket`, `repaired`). Those answers are judged with
`judge_v1` and `judge_v2`, which are not calibrated.

It is also a second source of findings for the research assistant, which is why some findings have origin `graphrag`.
When the NVIDIA model is slow, Graph RAG's `/ask` call can time out, because its timeout is shorter than the gateway's.

## Self-Healing LLM Gateway

`judge()`, `judge_pair()` and the Writer call `litellm.completion` with provider keys from this repo's `.env`. They set no
gateway address, so these calls do not get the gateway's failover or cost tracking. A dropped NVIDIA connection is
therefore a failed call here, not a retry on another provider.
