# Reviewed meeting script

Reviewed 2026-10-06 from saved results only. About two minutes.

Our Causal RAG MVP tests whether an economic graph can organize document searches and produce assessments we can trace back to evidence.

We used the July 2023 retail-sales release, comparing a broad search with searches for five graph links. The model labelled each link supported, contradicted, or insufficient evidence.

The filtered results contained no future chunks; eight would have appeared without the filter. A separate 16-of-16 check was reported, but its execution log is unavailable, so it is unverifiable. Filtering cannot remove the model's training knowledge.

In v1, 59 of 60 quotations passed the checks. All 21 quote entries in real-data v2 matched their cited chunks. Matching words does not prove they support a conclusion.

E1 showed why. Graph-guided v1 treated McDonald's past revenue growth as support for expected earnings. It treated Home Depot's falling sales as contrary evidence, although weak demand with weak sales can fit the relationship.

We revised E1 to require an explicit link from stronger demand to improved future guidance. Both searches returned insufficient evidence in three repeats. No qualifying link was found in the reviewed material; we lack a saved systematic audit of all text. This correction followed v1, so it is exploratory. Repeat agreement is not correctness.

The first synthetic test passed two of three cases, rejecting the supporting case because it was fictional. After seeing that result, we revised the instructions to accept fictional premises. Expected labels were recorded before the revised calls; all three passed. This does not establish real-document performance.

Causal proof, portfolio benefits, graph-guided superiority and generalization remain unproven. Next, select a second event using a fixed rule, freeze criteria and queries, and have a reviewer identify a real pre-cutoff supporting passage. Hide its expected label and test whether both searches retrieve and correctly cite it across three repeats.
