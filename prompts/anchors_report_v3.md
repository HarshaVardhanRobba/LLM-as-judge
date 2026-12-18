# Worked examples

These examples show how to apply the scale. Cases marked "invented" are made up for illustration. The others come from reports already reviewed. They do not cover every case: judge each report on its own findings.

## Faithfulness

- **3.** A report says "HNSW stands for Hierarchical Navigable Small World [F-001, F-005]" and the quotes say exactly that. All other claims also match their quotes. Score 3.
- **2, made more general.** A report says "The ideal chunk size is considered to be 256 tokens, as this size has been identified as optimal [F-002]". The quote is only: "Our final configuration was L = 256, O = 64 (25% overlap), k = 5." One study's setting became a general rule. Score 2.
- **2, made weaker.** A report says "a few studies recorded remaining hallucination instances [F-039]". The quote says: "In legal research conducted by Stanford, conventional AI tools hallucinated between 17% and 33% of the time, even with RAG methods." The report shrinks a large rate to "a few instances". Score 2.
- **1, wrong subject (invented).** The question is about product A. The report says "A handles 10,000 requests per second [F-012]". The quote says: "Its competitor B handles 10,000 requests per second." The main claim is about the wrong product. Score 1.

## Citation support

- **3.** In a report with about 35 citations, one sentence about a "bounded candidate set" cites F-010, which describes searching downward level by level, while F-007 is the finding that states it. Every other citation backs its sentence. Only one citation fails. Score 3.
- **2, wrong support for a main claim.** A report's headline sentence says "There is no universal ideal chunk size [F-032, F-034, F-033]". Those findings are about long documents, short questions and embedding token limits. F-038 says it in words ("there's no universal ideal chunk size") and is not cited there. Three citations fail on one sentence. Score 2.
- **1, opposite (invented).** A report says "The new index is faster, with p95 latency of 80 ms [F-020]". F-020 says: "p95 latency rose from 50 ms to 80 ms." It is the only support for the sentence and says the opposite. Score 1.

## Coverage

- **3.** The question asks for "the single best chunk size proven optimal for every system". The report says plainly that no universal best size exists and explains why. Score 3.
- **2 (invented).** The question asks about the speed and the cost of two methods. The findings cover both, but the report discusses speed only. Score 2.
- **1, false premise (invented).** The question asks "Why did Company X shut down service Y in 2020?" The findings only say that Y's price went up in 2020. The report lists reasons for a shutdown as if it had happened. Score 1.
