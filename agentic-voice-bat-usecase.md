# Agentic Voice AI — Bring a Trailer (BaT) Use Case Analysis

> **Date:** 2026-03-02
> **Reference:** `agentic-voice-spec.md`

---

## How Each Use Case Applies to BaT

### UC1: Multi-Step Voice Query Resolution → Buyer/Seller Support Line

A caller asks: *"I'm looking at that 1973 Porsche 911 — can you tell me about the service history, any accident reports, and what similar cars have sold for?"*

Instead of a single-shot search, the agentic loop:
1. **Step 1** — Retrieves the specific listing's details (VIN, photos, seller disclosures)
2. **Step 2** — Queries the RAG knowledge base for comparable auction results (sold prices for similar year/make/model)
3. **Step 3** — Pulls any inspection report or service history PDFs that were uploaded as sources
4. **Synthesizes** a single coherent answer with citations

For BaT specifically, their comment sections often have 300+ questions. An agentic voice bot could answer most of them instantly by pulling from the listing data, seller disclosures, and historical auction results — reducing the load on sellers and moderators.

---

### UC2: Transfer Chain Orchestration → Cross-Department Query Routing

A buyer calls and asks: *"I won the auction but I have questions about shipping, title transfer, AND financing."*

Today that's 3 separate phone calls or emails. The **Router Agent** classifies the query and fans out parallel retrieval across:
- **Shipping collection** — carrier options, timelines, insurance
- **Title/Registration collection** — state-specific transfer docs, lien releases
- **Financing collection** — partner lender terms, escrow procedures

The **Merger** produces one unified answer. For a marketplace like BaT that handles post-sale logistics across multiple domains, this eliminates the "transfer chain" problem entirely.

---

### UC3: Outbound Campaign Agent → Seller Outreach & Auction Follow-Up

This is the highest-value use case for auto sellers. Two scenarios:

**Scenario A — Auction Follow-Up Campaigns:**
- After an auction closes, the **Research Agent** pulls the buyer's profile, bid history, and the specific listing details
- The **Script Planner** personalizes: *"Hi John, congratulations on winning the 1988 M3. I'm calling to walk you through next steps for payment and shipping..."*
- The **Phone Agent** handles the call with RAG context about their specific transaction
- The **Post-Call Agent** logs the outcome to CRM and flags if payment hasn't been arranged

**Scenario B — Consignment Outreach:**
- Target owners of desirable vehicles (from CRM or lead lists)
- Research Agent pulls recent auction results for their car type: *"Cars like yours have been selling for $85-95K on our platform"*
- Personalized outreach with real market data, not cold scripts

For BaT, where post-auction coordination (payment, shipping, title) is a major operational cost, automating that outbound follow-up with full context is a direct labor savings.

---

### UC4: Document Intake & Qualification → Listing Submission & Vetting

BaT famously rejects ~70% of listing submissions. Today that's manual review. With the Intake agent:

1. **Classifier** — Seller calls or starts a voice chat: *"I want to list my 1967 Mustang."* Agent classifies: muscle car, pre-1970, likely high interest
2. **Interviewer** — Multi-turn voice Q&A collecting: title status (clean/salvage/rebuilt), mileage, modifications, service records, known issues, reserve price expectations
3. **Eligibility Agent** — Checks against BaT's qualification rules: Does it meet condition standards? Is the title clean? Is the reserve realistic based on comps?
4. **Scheduler** — If qualified, books a photography/inspection slot. If not, explains why and suggests alternatives

This turns a multi-day email back-and-forth into a 5-minute phone call that either qualifies or disqualifies the listing with clear reasoning.

---

### UC5: After-Hours Autonomous Agent → 24/7 Auction Support

BaT auctions run on timers. Bidders are in every timezone. Questions come in at 2 AM:

- *"Is the reserve met?"* → **Resolution Agent** pulls real-time auction data
- *"I need to increase my bid limit"* → **Capture Agent** logs the request, creates callback task for morning
- *"There's fraud on this listing"* → **Triage** flags urgent, **escalates** to on-call trust & safety

The **Morning Report** gives staff a summary: *"14 calls overnight. 9 resolved (auction questions). 3 captured (callback requests). 2 escalated (1 potential fraud report, 1 payment dispute)."*

---

## Why This Is Particularly Valuable for BaT

| Pain Point | System's Answer |
|---|---|
| High-touch post-sale coordination (shipping, title, payment) | UC3 outbound campaigns with full transaction context |
| Listing vetting bottleneck (70% rejection) | UC4 voice intake that pre-qualifies in minutes |
| Buyers asking the same questions across 300+ comments | UC1 multi-step retrieval from listing data, comps, inspection reports |
| Cross-department runaround (shipping vs. title vs. finance) | UC2 parallel retrieval, one answer |
| Missing after-hours inquiries from bidders in other timezones | UC5 autonomous agent with morning report |
| Seller outreach with generic cold scripts | UC3 research agent pulling real auction comps for personalized pitches |

## RAG Knowledge Base Contents

The RAG corpus would be loaded with:
- Auction results history
- Vehicle specs databases
- State-by-state title/registration rules
- Shipping carrier info
- Inspection report templates
- Platform policies

Every agent query draws from that corpus with full citations — so the voice AI isn't hallucinating prices or regulations, it's citing actual data.
