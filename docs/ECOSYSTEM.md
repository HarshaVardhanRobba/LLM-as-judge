# Connected projects

[← Back to README](../README.md)

```
 Multi-Agent Research Assistant ──(optional 2nd source)──► Graph RAG
            │                                                  │
            │ every LLM call                                   │ exported answers (JSONL file)
            ▼                                                  ▼
 Self-Healing LLM Gateway                          LLM-as-judge (this repo, in progress)
                                                   calls LiteLLM directly, not the gateway
```

| Project | Job | Link to this repo |
|---|---|---|
| [Graph RAG](https://github.com/HarshaVardhanRobba/Graph-Rag) | answers questions about arXiv papers | its answers are what gets judged |
| [Self-Healing LLM Gateway](https://github.com/HarshaVardhanRobba/Self-healing-LLM-gateway) | routes model calls across providers with failover and cost tracking | none |
| [Multi-Agent Research Assistant](https://github.com/HarshaVardhanRobba/Multi-agent-research-assistance) | researches the live web and writes cited reports | none yet |

## Graph RAG

Graph RAG extracts entities and relations from paper chunks into Neo4j and embeds the same chunks in Postgres with
pgvector. A router picks vector search, graph search or both, and the answer cites its source chunks.

The link is a file: [rag_outputs.jsonl](../graph-rag-output/raw/rag_outputs.jsonl) holds 5 exported rows.

| Field | Meaning |
|---|---|
| `question`, `context`, `answer` | what the judge reads |
| `route` | `graph`, `vector` or `both` |
| `bucket` | difficulty; all 5 rows are `easy` |
| `repaired` | flag from the export; not used by this repo |

## Self-Healing LLM Gateway

`judge()` calls `litellm.completion` with provider keys from this repo's `.env`. It sets no gateway address, so the
judge's calls do not get the gateway's failover or cost tracking.

## Multi-Agent Research Assistant

Not connected. Its reports are not judged by this project.
