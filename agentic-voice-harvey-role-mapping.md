# Agentic Voice AI — Harvey.ai Role Mapping

> **Date:** 2026-03-02
> **Reference:** `agentic-voice-spec.md`
> **Role:** Senior Product Manager, Data & Retrieval — Harvey.ai (San Francisco)
> **Posting:** harvey.ai/company/careers/5eb4c6d7-e6bf-4219-b09d-68806e4a8669

---

## Role Overview

Harvey is building AI for lawyers. This role owns the **data engine** — the RAG pipeline that ingests millions of legal documents across 50+ jurisdictions and retrieves the right context for legal reasoning. The PM drives roadmap and strategy for Harvey's "Data Factory" to 100x data capabilities.

---

## Direct Skill Mapping

| Harvey Requirement | Project Evidence |
|---|---|
| **5+ years building search, retrieval, or data platforms at scale** | RAG system implements hybrid search (dense + sparse retrieval) with ChromaDB, embedding pipelines, and a full ingestion-to-retrieval architecture |
| **Complex, domain-specific datasets (structured + unstructured)** | The agentic spec shows retrieval across heterogeneous document types — PDFs, web pages, transcripts — with metadata filtering by collection/doc_type. Legal docs are the same problem (case law vs. statutes vs. regulations vs. contracts) |
| **Hybrid search, dense retrieval, embeddings, indexing** | `embedder.py`, `retriever.py`, and `pipeline.py` implement exactly this. The Transfer Chain (UC2) adds collection-aware routing on top |
| **Hands-on RAG framework experience including evaluation and retrieval metrics** | UC1's Reflector Agent explicitly evaluates retrieval quality (confidence scoring, threshold checks at 0.3). The spec defines retrieval confidence metrics and first-call resolution rates |
| **Technical depth to influence engineering architecture decisions** | The spec makes 9 locked design decisions (custom state machine over LangGraph, Redis for persistence, pluggable adapter interfaces). These are architectural calls with documented rationale |
| **Product mindset balancing user needs with system constraints** | The 5-step budget cap, token budgets, cost thresholds ($0.50/query), and confirmation gates show system constraint awareness. The use cases are user-outcome driven, not technology driven |

---

## The Agentic Spec ≈ Harvey's "Data Factory" at Smaller Scale

Harvey's role description talks about scaling their "Data Factory" to **100x data capabilities** across **50+ jurisdictions**. The agentic voice spec is architecturally the same problem at a different scale:

| Harvey's Challenge | Spec's Equivalent |
|---|---|
| Ingest millions of heterogeneous legal documents | `pipeline.py` ingestion pipeline handling PDFs, web pages, text — the parsing/chunking/embedding chain |
| Route queries across case law, statutes, tax code, IP law | UC2 Router Agent classifying queries and routing to the correct document collection (billing, clinical, scheduling → swap for case law, statutes, regulations) |
| Parallel retrieval across multiple legal domains | UC2 parallel executor using `asyncio.gather` across filtered collections — identical pattern to searching case law + statutes + regulations simultaneously |
| Retrieval evaluation and quality metrics | UC1 Reflector Agent scoring retrieval confidence, tracking whether the context actually answers the question, deciding whether to re-query from a different angle |
| Production systems for research workflows | The full agent orchestration layer — Plan→Act→Reflect loops, tool registry, state machine engine — is a production research workflow system |

---

## Vertical Use Cases as Product Thinking Demonstrations

The four vertical use case analyses (BaT, AutoTrader, Zillow, Kaiser) demonstrate exactly what Harvey wants in a PM — the ability to take a **technical platform capability** (RAG + agentic retrieval) and translate it into **domain-specific product strategy**:

- **BaT/AutoTrader** — Understanding marketplace dynamics, lead economics, and how retrieval quality maps to business metrics (conversion rates, response times)
- **Zillow** — Identifying dual-revenue models and showing how a data platform serves multiple business lines simultaneously (agent leads + mortgage origination)
- **Kaiser** — Navigating regulated environments where retrieval accuracy has compliance and safety implications — directly analogous to legal AI where wrong retrieval has malpractice implications

Harvey's legal domain is the same pattern: **high-stakes retrieval where getting the wrong document or missing a relevant precedent has real consequences.** Kaiser's clinical safety guardrails map directly to Harvey's need for retrieval accuracy in legal contexts.

---

## What This Project Brings to Harvey Specifically

### 1. Retrieval Architecture Across Heterogeneous Collections

Harvey ingests case law (unstructured, citation-heavy), statutes (hierarchical, versioned), regulations (structured, cross-referenced), and contracts (semi-structured, entity-rich). UC2 Transfer Chain is the exact pattern — a Router Agent that classifies query intent and dispatches to domain-specific collections with tailored sub-queries. At Harvey, this becomes:

- *"What are the tax implications of this merger structure in Delaware?"* → Route to: tax code collection (Delaware), case law collection (M&A precedents), regulatory collection (SEC filings)
- *"Has this non-compete clause been enforceable in California?"* → Route to: California case law (employment), statutes (Business & Professions Code §16600), recent legislative changes
- *"What are the GDPR implications for this data processing agreement?"* → Route to: EU regulations, relevant ECJ rulings, Article 29 Working Party guidance

### 2. Retrieval Quality as a Product Metric

The Reflector Agent treats retrieval confidence as a first-class metric — checking scores, deciding whether to re-query, tracking working memory across steps. At Harvey, this becomes retrieval evaluation frameworks:

- **Precision** — Are the retrieved cases actually relevant to the legal question?
- **Recall** — Are we missing any relevant precedents? (Critical for legal malpractice risk)
- **Coverage audits** — Do we have comprehensive case law for all 50+ jurisdictions?
- **Freshness checks** — Is the statute current? Has the case been overruled or distinguished?
- **Citation chain completeness** — Did we retrieve the cases *cited by* the initial results?

### 3. Multi-Step Reasoning Over Retrieved Context

Legal research is inherently multi-step. A lawyer doesn't search once — they find a case, follow its citations, check if it's been overruled, find the statute it interprets, and check for recent amendments. The Plan→Act→Reflect loop is this exact workflow automated:

- **Step 1 (Plan)** — Parse the legal question, identify relevant jurisdictions and legal domains
- **Step 2 (Act)** — Retrieve primary authorities (statutes, key cases)
- **Step 3 (Reflect)** — Are the retrieved cases still good law? Are there circuit splits? Is the statute current?
- **Step 4 (Act)** — Follow citation chains, retrieve secondary authorities, check for recent amendments
- **Step 5 (Synthesize)** — Produce a legal research memo with citations, noting any jurisdictional differences or open questions

### 4. Scale-Aware Product Decisions

The spec's design decisions show scale thinking:

- **Redis for cross-turn persistence** (not in-memory) — Harvey needs session state across long legal research sessions
- **Hard step/token budgets** (cost control at scale) — Legal research can be open-ended; budget enforcement prevents runaway costs
- **Pluggable adapter interfaces** (swap implementations without changing orchestration) — Harvey's data sources will evolve (new jurisdictions, new document types, new legal databases)
- **Parallel retrieval with merge** — Harvey needs to search across jurisdictions simultaneously, not sequentially

Harvey's 100x scaling ambition needs this same mindset — architectural decisions that work at 10x and 100x, not just at current load.

---

## The Interview Narrative

> "I built a production RAG system from scratch — ingestion pipeline, hybrid retrieval, embedding models, chunking strategies. Then I designed an agentic layer on top that adds multi-step reasoning, parallel retrieval across document collections, and retrieval quality evaluation with confidence scoring and re-query logic.
>
> I took that platform and mapped it to four different verticals — auto marketplaces, real estate, and healthcare — showing how the same retrieval architecture serves different domains with different data types, compliance requirements, and business models.
>
> Legal is the fifth vertical, and arguably the strongest fit given three things:
>
> 1. **The stakes of retrieval accuracy** — missing a relevant precedent in legal research is like missing a clinical red flag in healthcare triage. I've already designed systems with safety guardrails for high-stakes retrieval.
>
> 2. **The heterogeneity of document types** — case law, statutes, regulations, and contracts are as diverse as the medical/billing/pharmacy collections I've already built routing for. The Router Agent pattern maps directly.
>
> 3. **The multi-step reasoning required** — legal research is inherently iterative (find case → check citations → verify good law → find statute → check amendments). My Plan→Act→Reflect loop is this workflow automated, with quality evaluation at each step."

---

## Key Talking Points by Interview Topic

### If asked about data architecture:

- Ingestion pipeline design: parsing heterogeneous documents (PDF, HTML, text), chunking strategies for different document types, metadata extraction, embedding generation
- ChromaDB as vector store with metadata filtering for collection-aware retrieval
- The design decision to use a custom state machine over LangGraph — and why (control, debuggability, no framework lock-in)

### If asked about retrieval quality:

- Confidence threshold scoring (0.3 threshold in the Reflector Agent)
- Re-query strategies when initial retrieval is insufficient (query rewriting, different angle)
- Working memory accumulation across retrieval steps
- The distinction between "did we find *something*" vs. "did we find *the right thing*"

### If asked about scaling:

- Parallel retrieval across collections (asyncio.gather pattern)
- Redis for state persistence with TTLs (24h for agent state, 7d for campaign state)
- Token and cost budgets as hard constraints
- Pluggable adapter pattern for swapping backends without changing orchestration logic

### If asked about cross-functional collaboration:

- The spec bridges engineering (state machine, Redis, tool registry), product (use cases, success criteria, phased rollout), and domain expertise (healthcare compliance, auto marketplace economics, real estate data)
- Two-release rollout plan showing prioritization: core framework first, then domain-specific use cases layered on top

### If asked about product strategy:

- Four vertical analyses show the ability to take the same technical platform and identify different value propositions per market
- Success criteria defined as measurable outcomes (first-call resolution rate, routing accuracy, campaign execution time) not feature shipping
- Risk mitigation table showing awareness of what can go wrong and how to prevent it

---

## Harvey-Specific RAG Knowledge Base (What Their Data Factory Ingests)

For context on what Harvey's retrieval system handles — the legal equivalent of the document collections in the spec:

- **Case law** — Federal and state court opinions across 50+ jurisdictions (millions of documents, citation-heavy, hierarchical authority)
- **Statutes** — Federal code (USC), state codes, municipal codes (versioned, frequently amended)
- **Regulations** — CFR, state administrative codes (structured, cross-referenced to enabling statutes)
- **Legislative history** — Committee reports, floor debates, conference reports (context for statutory interpretation)
- **Secondary sources** — Law review articles, treatises, practice guides (unstructured, analytical)
- **Contracts and agreements** — Templates, executed agreements, clause libraries (semi-structured, entity-rich)
- **Court filings** — Briefs, motions, pleadings (procedural context, argument patterns)
- **Tax code** — IRC, Treasury regulations, IRS guidance (highly technical, cross-referenced)
- **IP law** — Patents, trademark filings, USPTO guidance (specialized vocabulary, classification systems)

Each of these is a "collection" in the UC2 Transfer Chain sense — with different chunking strategies, different metadata schemas, and different retrieval relevance signals. The Router Agent pattern handles this naturally.
