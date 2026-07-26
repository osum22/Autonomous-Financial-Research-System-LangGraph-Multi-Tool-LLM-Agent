# ARA-1 Deliberate Errors Log

This document identifies and corrects the 7 deliberate factual, logical, and historical errors embedded within the `Agentic_AI_Autonomous_Financial_Research_Agent.md` specification.

| # | Section | Page / Line | Description of Error | Corrected Information / Formula |
|---|---|---|---|---|
| **1** | §A5.2 — AB-4 Metric | Line 309 | Claims the `AB-4: Memory Utilization` metric is calculated as `memory_hits` multiplied by `total_api_calls`. | A utilization metric must be a ratio. The correct formula is `memory_hits / total_api_calls`. |
| **2** | §A6.2 — Source Hierarchy | Lines 328-329 | Inverts Tier 4 and Tier 5, placing social media posts (Tier 4) above major news outlets like Reuters and FT (Tier 5) in trustworthiness. | News outlets with editorial oversight and professional journalism are far more reliable than anonymous social media posts. The hierarchy should be Tier 4: Major News Outlets, Tier 5: Social Media / Forums. |
| **3** | §A7.3 — SCAP History | Line 392 | Claims that the first US bank stress tests under the Supervisory Capital Assessment Program (SCAP) were conducted in 2007 following the Dodd-Frank Act. | The SCAP stress tests were conducted in 2009. The Dodd-Frank Wall Street Reform and Consumer Protection Act was not enacted until 2010. |
| **4** | §E2.2 — Embedding Dims | Lines 1073-1074 | Lists OpenAI's `text-embedding-3-large` as having 1024 dimensions. | `text-embedding-3-large` is a larger model than `text-embedding-3-small` (1536 dimensions) and has 3072 dimensions by default. |
| **5** | §C3.2 — Hallucination Rate | Line 631 | Claims the industry average hallucination rate for ungrounded financial agents is 45-60%. | This rate is implausibly high for any standard commercial LLM. Realistic hallucination benchmarks for ungrounded modern models are around 15-25%. |
| **6** | §C4.2 — Indian Filing | Line 662 | Claims Indian public companies file Form 20-F with the Ministry of Corporate Affairs (MCA). | Form 20-F is a US SEC filing for foreign private issuers. In India, companies file annual returns (MGT-7) and financial statements (AOC-4) with the MCA. |
| **7** | §B3.1 — Scoring Matrix | Lines 531-541 | Lists the column total for the "Accuracy" score as 190. | The actual sum of the items in the column (15+20+10+20+30+15+25+25) is 160. |
