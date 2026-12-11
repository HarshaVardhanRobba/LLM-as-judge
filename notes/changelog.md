# Changelog

## 2026-12-17: first report export

- `data/raw/reports.jsonl`: 20 reports from the Multi-Agent Research Assistant, exported with its `scripts/export_reports.py`.
- 8 easy, 7 hard, 5 adversarial. All `completed`. 15 of 20 have at least one Graph RAG finding.
- `context` is the exact user message the Writer model received. `report` excludes the code-generated verification notes and references.
- Writer model: `gpt-4o-mini`. Graph RAG ran with the gateway's NVIDIA provider switched off, because it was timing out.
- Passed `scripts/validate_reports.py`. Total cost reported by the assistant: $0.23.
