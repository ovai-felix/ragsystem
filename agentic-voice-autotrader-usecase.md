# Agentic Voice AI — AutoTrader Use Case Analysis

> **Date:** 2026-03-02
> **Reference:** `agentic-voice-spec.md`

---

## How the Agentic Voice System Applies to AutoTrader

AutoTrader is a fundamentally different model than BaT — it's a **high-volume listings marketplace** connecting dealers and private sellers with buyers. That changes which use cases hit hardest.

---

### UC1: Multi-Step Voice Query Resolution → "Find Me a Car" Conversational Search

AutoTrader's core problem: buyers browsing 3+ million listings with basic filters. A voice-powered agentic search changes this entirely.

Caller: *"I need a reliable SUV under $35K, good in snow, fits three car seats, and I don't want a CVT transmission."*

That's a multi-constraint query no single search handles well:
1. **Step 1** — Retrieves SUVs under $35K with AWD/4WD from the listings corpus
2. **Step 2** — Cross-references against reliability ratings and recall data in the knowledge base
3. **Step 3** — Filters by interior dimensions (three car seats = specific cargo/backseat specs) and drivetrain type
4. **Synthesizes**: *"Based on your criteria, the top matches in your area are the 2022 Toyota Highlander, 2023 Hyundai Palisade, and 2021 Chevy Tahoe. The Highlander has the highest reliability score. I found 14 listings within 50 miles. Want me to narrow by color, mileage, or a specific dealer?"*

AutoTrader already has an "expert review" content library and pricing tools (Kelley Blue Book is their parent company). The RAG corpus would be massive and immediately useful — KBB valuations, expert reviews, recall databases, spec sheets, dealer inventory feeds.

---

### UC2: Transfer Chain Orchestration → Cross-Domain Buyer Research

A buyer considering a purchase needs info from multiple domains simultaneously:

*"Tell me about the 2023 BMW X5 — what's the fair price, what are common problems, and what's insurance going to cost me?"*

The **Router Agent** fans out:
- **Pricing collection** — KBB fair market value, local listing comparisons, price trend data
- **Reviews/Reliability collection** — Expert reviews, owner complaints, NHTSA recalls, common failure points
- **Ownership cost collection** — Insurance estimates, maintenance schedules, fuel costs, depreciation curves

**Merger** delivers one unified answer instead of the buyer clicking through 6 different tabs and tools on the site. This is AutoTrader's biggest UX advantage waiting to happen — they *own* all this data (especially via KBB) but it's siloed across different pages and tools.

---

### UC3: Outbound Campaign Agent → Dealer Lead Follow-Up (The Money Maker)

This is where AutoTrader makes its revenue. Dealers pay for leads. The #1 dealer complaint: **lead response time**. Industry data says responding within 5 minutes increases conversion 10x, but average dealer response time is 90+ minutes.

**Scenario A — Instant Lead Follow-Up:**
- Buyer submits a lead on a 2024 Honda CR-V at ABC Motors
- **Research Agent** pulls: the specific listing, buyer's browsing history (what else they looked at), comparable inventory at that dealer, current incentives/rebates
- **Script Planner** generates: *"Hi Sarah, I see you were looking at our 2024 CR-V EX-L. We actually have that exact configuration in the Lunar Silver you were viewing. We're also running a $1,500 manufacturer rebate this month that brings it to $33,400..."*
- **Phone Agent** makes the call within minutes, not hours
- **Post-Call Agent** logs outcome, schedules test drive if interested, flags if buyer is cross-shopping

**Scenario B — Inventory Aging Campaigns:**
- Dealer has 15 vehicles sitting 60+ days
- Campaign targets past leads who viewed similar vehicles
- Research Agent pulls current pricing vs. when the lead first looked: *"The price has dropped $2,200 since you last checked"*
- Personalized outreach with real price-drop data

This directly addresses AutoTrader's value proposition to dealers. If AutoTrader could offer "AI-powered instant lead response" as a premium tier, that's a significant revenue expansion.

---

### UC4: Document Intake & Qualification → Private Seller Listing Creation & Trade-In Valuation

AutoTrader has both dealer and private seller listings. Private sellers are high-friction — they don't know how to write a listing, price their car, or what details matter.

**Private Seller Listing via Voice:**
1. **Classifier** — *"I want to sell my car."* Agent identifies: private sale, needs VIN, condition assessment, pricing guidance
2. **Interviewer** — Structured voice Q&A:
   - *"What's the VIN or year, make, and model?"*
   - *"What's the mileage?"*
   - *"Any accidents or damage?"*
   - *"What modifications have been made?"*
   - *"Describe the condition of the interior and exterior"*
   - *"Are there any mechanical issues?"*
3. **Eligibility Agent** — Cross-references against KBB data: suggests pricing, flags if the seller's expectation is unrealistic, auto-generates the listing description from collected data
4. **Scheduler** — Books a photo session or connects with a listing specialist if needed

**Trade-In Qualification:**
Same flow but for someone who wants to trade in at a dealer. Collects vehicle details, pulls KBB instant cash offer range, qualifies the trade, and routes to participating dealers. This replaces the current web form with a much richer data collection process.

---

### UC5: After-Hours Autonomous Agent → 24/7 Dealer Support Extension

Dealers close at 6-7 PM. Car shoppers browse at 9 PM on the couch. That's the peak browsing window with zero live support.

- *"Is this Tacoma still available?"* → **Resolution Agent** checks real-time dealer inventory feed → *"Yes, it's still available. Would you like to schedule a test drive?"*
- *"What's my monthly payment on this?"* → Pulls listing price, calculates with current rate data from the financing collection → *"At current rates with $3K down, you're looking at roughly $485/month for 60 months"*
- *"I want to come in tomorrow"* → **Capture Agent** collects name, contact, preferred time, specific vehicle of interest → creates appointment in dealer's system
- *"I think this dealer is running a scam"* → **Triage** escalates to trust & safety

**Morning Report** to dealer: *"37 after-hours inquiries. 22 availability checks (18 confirmed available, 4 sold — listings updated). 8 test drive appointments booked for today. 5 payment calculator queries. 2 escalated to your team."*

---

## AutoTrader-Specific Advantages Over BaT

| Factor | BaT (Auction) | AutoTrader (Marketplace) | Impact on System |
|---|---|---|---|
| Volume | ~10K listings | 3M+ listings | UC1/UC2 search becomes critical — voice search over millions of listings is a differentiator |
| Revenue model | Seller fees | Dealer lead subscriptions | UC3 campaigns directly drive revenue — faster lead follow-up = happier paying dealers |
| Data assets | Auction history | KBB + reviews + specs + insurance | UC2 parallel retrieval across these silos is uniquely powerful |
| Seller type | Enthusiasts | Mix of dealers + private | UC4 intake serves both: private seller listing creation AND dealer trade-in qualification |
| Browsing pattern | Event-based (auction timers) | Browse-heavy, evenings/weekends | UC5 after-hours catches the prime shopping window |

---

## The Strategic Pitch

For AutoTrader specifically, the system addresses their core business challenge: **they're a lead generation platform for dealers, and lead quality + response speed determines dealer retention.**

The agentic voice system turns AutoTrader from a "listing board that generates form submissions" into an **active sales concierge** — qualifying buyers, enriching leads with browsing context, and optionally making the first contact call on the dealer's behalf. That's a fundamentally different (and much more valuable) product tier to sell to dealers.

## RAG Knowledge Base Contents

The RAG corpus would be loaded with:
- KBB valuations and pricing data
- Expert reviews and reliability ratings
- NHTSA recall databases
- Vehicle spec sheets and comparison data
- Dealer inventory feeds
- State-by-state registration and title rules
- Insurance cost estimates
- Financing rate data
- Maintenance schedules and ownership cost models
