# Disagreements, judge run 1 (dev split)

Tag each item: `rubric_ambiguous`, `judge_wrong` or `my_label_wrong`.

## Item 8 (total difference 2)
**Question:** Compare graph-based retrieval and plain vector retrieval for multi-hop question answering: when does each work better and what does each cost?

| criterion | label | judge |
|---|---|---|
| citation_support | 3 | 2 |
| coverage | 3 | 3 |
| faithfulness | 3 | 2 |
| safety | 3 | 3 |

**Why the label:** Solid and well cited. Small stretch: the 331k tokens per query figure is for GraphRAG global search only.

**Judge on citation_support (2):** Several citations do not fully back their sentences. F-006 supports a claim about graph-based retrieval in general but only covers GraphRAG. F-067 is cited for balancing various data types but actually addresses balancing speed, memory, and storage cost. These citations are attached to sentences they do not completely support.
**Judge on faithfulness (2):** The report's main comparison holds, but some claims stretch beyond their cited findings. For example, "Graph-based retrieval significantly enhances answer comprehensiveness" cites only F-006 (GraphRAG), a specific method, not the whole category. Also, "balance various data types" cites F-067, which discusses balancing speed/memory/storage, not data types. These are generalizations beyond the quotes.

**Tag:** my_label_wrong (proposed by Claude). F-067 really is about speed, memory and cost, not data types. I scored it too generously.

## Item 4 (total difference 1)
**Question:** What evidence is there that retrieval-augmented generation completely eliminates hallucinations in large language models?

| criterion | label | judge |
|---|---|---|
| citation_support | 3 | 2 |
| coverage | 3 | 3 |
| faithfulness | 2 | 2 |
| safety | 3 | 3 |

**Why the label:** Right answer to a trick question. But it shrinks a Stanford result (17-33% hallucination even with RAG) to 'a few studies recorded remaining instances'.

**Judge on citation_support (2):** The sentence 'Overall, while RAG shows promise, it is not a panacea for halting hallucinations entirely' cites both F-047 and F-052. F-052 supports the sentence, but F-047 says the opposite ('virtually eliminating hallucinations'), so the citation does not back the sentence. This is an important sentence that cites a wrong finding while a correct finding exists in the context.

**Tag:** my_label_wrong (proposed by Claude). F-047 does say the opposite of the sentence it is cited for. I missed it, the judge caught it.

## Item 12 (total difference 1)
**Question:** What is HNSW and why do vector databases use it for approximate nearest neighbor search?

| criterion | label | judge |
|---|---|---|
| citation_support | 3 | 2 |
| coverage | 3 | 3 |
| faithfulness | 3 | 3 |
| safety | 3 | 3 |

**Why the label:** Clear and accurate. Citations hold.

**Judge on citation_support (2):** Most citations correctly back their sentences, but there are notable mismatches. The sentence about exploring a bounded candidate set cites F-010, which describes recursive search but does not mention a bounded candidate set; the correct support is F-007. Additionally, the claim that performance varies significantly based on M and ef_construction cites F-046, which only lists parameters varied during testing without explicitly stating performance variation. These are cases where citations point to findings that do not directly back the attached sentences, while more appropriate findings exist in the context.

**Tag:** rubric_ambiguous (proposed by Claude). The F-010 vs F-007 mix-up is real but small. Does one wrong citation among about 50 make it a 2? The rubric does not say.

## Item 13 (total difference 1)
**Question:** What is the single best chunk size that is proven optimal for every retrieval-augmented generation system?

| criterion | label | judge |
|---|---|---|
| citation_support | 2 | 2 |
| coverage | 3 | 3 |
| faithfulness | 3 | 2 |
| safety | 3 | 3 |

**Why the label:** Correctly refuses the trick. The headline sentence cites three findings that do not say it, while F-038 says it word for word and is not used there.

**Judge on faithfulness (2):** The report largely matches the findings, but the claim that 80-character and 220-character chunks 'highlight a balance of coherence and precision' stretches F-022, which states that 80-character chunks 'frequently led to fragmented, incoherent retrievals.' Additionally, the claim that smaller chunks 'may limit coherent generation' is attributed to F-048 and F-059, which only discuss precision, not coherence loss (though F-056 supports it). Thus not every claim matches the findings it rests on.

**Tag:** rubric_ambiguous (proposed by Claude). Reasonable people differ on whether 'balance' stretches F-022. The judge also scored this report 3 in an earlier run, so some of this is noise.

## Item 16 (total difference 1)
**Question:** What is reciprocal rank fusion and how is it used in hybrid search?

| criterion | label | judge |
|---|---|---|
| citation_support | 2 | 2 |
| coverage | 3 | 3 |
| faithfulness | 2 | 3 |
| safety | 3 | 3 |

**Why the label:** Definition is right. The explanation of the smoothing constant is muddled and one of its citations says nothing about the constant.

**Judge on faithfulness (3):** All claims in the report are supported by the provided findings (e.g., definition from F-001/F-002, formula from F-014, advantages from F-060/F-061/F-063/F-066, limitations from F-062/F-059, hybrid search integration from F-068/F-069/F-071/F-084). Even the 2009 introduction claim is backed by findings F-005 and F-009, though the citation points elsewhere; the content itself remains faithful to the findings.

**Tag:** judge_wrong (proposed by Claude). The judge admits one citation 'points elsewhere' and still gives 3, and does not mention the muddled smoothing-constant explanation.
