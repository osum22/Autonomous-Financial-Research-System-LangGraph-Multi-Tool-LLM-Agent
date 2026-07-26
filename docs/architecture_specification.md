# Autonomous Financial Research System — Architecture Specification

The Autonomous Financial Research System is a production-grade, stateful Plan-and-Execute agent designed to automate the research workflow of a junior financial analyst. It is implemented in Python using the LangGraph and LangChain frameworks, backed by Google Cloud Vertex AI models.

## 1. Cognitive Architecture (LangGraph)

The agent's reasoning loop is structured as a stateful directed graph (`StateGraph`), consisting of 8 specialized processing nodes:

```mermaid
graph TD
    Start([User Query]) --> QA[Query Analyzer]
    QA --> MC[Memory Check]
    MC --> PL[Planner]
    PL --> EX[Step Executor]
    EX --> SC{should_continue?}
    SC -- More Steps / Re-Plan --> PL
    SC -- Finished / Max Calls --> SY[Synthesizer]
    SY --> VE[Verifier]
    VE --> RG[Reporter]
    RG --> MS[Memory Store]
    MS --> End([Final Report])
```

### Node Specifications

1. **`query_analyzer`**: Classifies incoming query types (e.g., company profile, earnings, risk analysis), extracts ticker symbols, identifies ambiguities, and generates documented assumptions.
2. **`memory_check`**: Queries the long-term vector store for relevant historical research to skip redundant external API retrievals.
3. **`planner`**: Generates a structured, step-by-step research plan mapping tools to target outputs.
4. **`executor`**: Executes plan steps sequentially by calling registered tools. Handles retries and fallback options.
5. **`synthesizer`**: Fuses gathered data, resolves conflicts according to a reliability hierarchy (SEC > API > Transcript > News > Social), and creates narrative threads.
6. **`verifier`**: Extracts and cross-references all numerical and factual claims against raw sources to check for hallucinations.
7. **`reporter`**: Compiles findings into a structured, professional markdown investment report following template layouts.
8. **`memory_store`**: Embeds report sections and persists them in the long-term vector database, and logs episodic strategy results.

---

## 2. Model & Integration Configuration

* **LLM Engine:** Google Cloud Vertex AI `gemini-2.5-flash` (billed against GCP credits using service account credentials).
* **Embedding Engine:** Google Cloud Vertex AI `gemini-embedding-001` (3072 dimensions) for high-fidelity semantic representation.
* **Vector Store:** Local ChromaDB instance for persistent semantic indexing across research sessions.

---

## 3. Tool Registry

The system orchestrates a registry of 12 distinct tools:
1. `sec_filing_search` (SEC EDGAR filings scraper/searcher)
2. `web_search` (Tavily AI-optimized web search)
3. `financial_data_api` (yfinance / Alpha Vantage fundamentals)
4. `news_sentiment` (NewsAPI + TextBlob sentiment score extractor)
5. `earnings_transcript` (FMP earnings call transcripts downloader)
6. `company_profile` (yfinance basic company details)
7. `peer_comparison` (Relative valuation matrix parser)
8. `calculation_engine` (Local mathematical DCF / Ratio engine)
9. `fact_checker` (Fact-check cross-referencer)
10. `report_generator` (Markdown builder)
11. `vector_db_search` (ChromaDB context retriever)
12. `vector_db_store` (ChromaDB document writer)
