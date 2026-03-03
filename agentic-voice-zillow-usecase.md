# Agentic Voice AI — Zillow Use Case Analysis

> **Date:** 2026-03-02
> **Reference:** `agentic-voice-spec.md`

---

## How the Agentic Voice System Applies to Zillow

Zillow is a **real estate platform** that monetizes through Premier Agent lead sales, Zillow Home Loans (mortgage origination), and rental advertising. Real estate is inherently high-touch, multi-domain, and time-sensitive — arguably the best vertical fit for this system.

---

### UC1: Multi-Step Voice Query Resolution → "Find Me a Home" Conversational Search

Home searches are the most complex consumer purchase queries that exist. No filter UI can capture this:

Caller: *"I need a 3-bedroom home under $500K within 20 minutes of downtown Austin, in a good school district, not in a flood zone, with a yard big enough for a dog."*

The agentic loop:
1. **Step 1** — Retrieves listings matching price/beds/location from the inventory corpus
2. **Step 2** — Cross-references school district ratings (GreatSchools data) for each result
3. **Step 3** — Checks FEMA flood zone maps against property addresses, filters out flood-prone parcels
4. **Step 4** — Pulls lot size data and filters for minimum yard requirements
5. **Synthesizes**: *"I found 8 homes matching all your criteria. The top 3 are in the Round Rock ISD area — rated 8/10. The closest to downtown is a 4-bed on Elm Street, 16 minutes by car, listed at $475K with a 0.3 acre lot. Want me to schedule a showing or dig into any of these?"*

Zillow already owns the data — Zestimates, tax records, school ratings, flood maps, commute calculators, neighborhood stats. It's all siloed across different page sections. The agentic voice search unifies it into a single conversational experience.

---

### UC2: Transfer Chain Orchestration → Cross-Domain Property Deep Dive

A buyer is serious about a specific property and needs answers from multiple domains:

*"Tell me everything about 742 Evergreen Terrace — what's it really worth, what are the property taxes, what would my mortgage payment be, and what's the neighborhood like?"*

The **Router Agent** fans out:
- **Valuation collection** — Zestimate, recent comps, price history, days on market, price cuts
- **Financial collection** — Property tax records, HOA fees, estimated insurance, mortgage calculator with current rates from Zillow Home Loans
- **Neighborhood collection** — Walk score, crime stats, school ratings, nearby amenities, demographic trends
- **Property history collection** — Past sales, permit history, renovation records, listing description changes

**Merger** delivers one comprehensive briefing: *"The Zestimate is $465K but the last 3 comps within 0.5 miles sold at $440-450K. Property taxes are $6,200/year. At today's rates with 20% down, your monthly payment would be roughly $2,850 including taxes and insurance. The neighborhood Walk Score is 72, schools are rated 7/10, and two new restaurants opened within a quarter mile last year."*

This is Zillow's killer feature opportunity — they have more property data than anyone but force users to click through 10+ tabs to assemble it.

---

### UC3: Outbound Campaign Agent → Agent Lead Follow-Up & Mortgage Conversion

Zillow's primary revenue is selling leads to Premier Agents. Same problem as auto dealer leads — **speed to lead is everything.** National Association of Realtors data: leads contacted within 5 minutes are 21x more likely to convert.

**Scenario A — Premier Agent Lead Follow-Up:**
- Buyer saves a home or requests a tour on Zillow
- **Research Agent** pulls: the specific listing, buyer's saved homes and search patterns, comparable active listings in the same area, recent sold comps
- **Script Planner**: *"Hi Maria, I noticed you've been looking at homes in Westlake Hills, particularly that 4-bedroom on Cedar Lane. I'm a local agent and wanted to let you know there's actually a similar home coming on the market next week at a lower price point. Would you like me to set up a private showing before it goes public?"*
- **Phone Agent** makes the call with full context
- **Post-Call Agent** logs to CRM, schedules showing, or flags the lead as not ready

**Scenario B — Zillow Home Loans Mortgage Conversion:**
- Buyer is browsing but hasn't been pre-approved
- Research Agent checks: price range they're browsing, estimated affordability, current Zillow Home Loans rates
- Outreach: *"Hi David, I see you've been looking at homes in the $400-450K range in Phoenix. Current rates through Zillow Home Loans are at 6.2%, and we could get you pre-approved in as little as 24 hours, which would strengthen any offer you make. Would you like to start the process?"*

**Scenario C — Re-engagement Campaigns:**
- Buyer was active 30 days ago, went quiet
- Research Agent checks: have prices changed in their search area? New listings matching their saved criteria?
- *"Hi, just wanted to let you know 6 new homes matching your saved search have been listed in the last two weeks, and the average asking price in Westlake dropped 3% since you last looked."*

For Zillow, UC3 is a **dual revenue driver** — it increases Premier Agent lead conversion (keeping agents paying for the platform) AND funnels buyers into Zillow Home Loans.

---

### UC4: Document Intake & Qualification → Mortgage Pre-Qualification & Buyer Readiness

This is where Zillow Home Loans can differentiate. Current mortgage pre-qualification is a web form with 20+ fields that most people abandon.

**Mortgage Pre-Qualification via Voice:**
1. **Classifier** — *"I want to see how much house I can afford."* Agent identifies: mortgage pre-qual flow
2. **Interviewer** — Conversational Q&A replacing the form:
   - *"What's your approximate annual household income?"*
   - *"Do you have any monthly debt payments — car loans, student loans, credit cards?"*
   - *"How much have you saved for a down payment?"*
   - *"Is this your first home purchase?"*
   - *"What area are you looking in?"*
   - *"Do you have a target monthly payment in mind?"*
3. **Eligibility Agent** — Runs the numbers against current Zillow Home Loans programs:
   - Estimated max purchase price
   - Recommended down payment scenarios (5%, 10%, 20%)
   - Monthly payment breakdown (principal, interest, taxes, insurance)
   - Flags if DTI ratio is borderline, suggests steps to improve
4. **Scheduler** — Books a call with a Zillow Home Loans officer for formal application, or connects to a Premier Agent if they're ready to start looking

**Seller Intake:**
Same pattern for someone wanting to list:
- Collect property details, condition, timeline, motivation
- Pull Zestimate and comps
- Assess realistic listing price range
- Connect with a Premier Agent in their market

This turns a high-abandon web form into a 5-minute guided conversation that captures far richer data.

---

### UC5: After-Hours Autonomous Agent → 24/7 Property Inquiries

Real estate browsing peaks at 8-10 PM. Agents are off the clock. Open house questions come in on Sunday evenings.

- *"Is this home still available?"* → **Resolution Agent** checks listing status → *"Yes, it's active. It's been on market for 12 days. Would you like to schedule a showing?"*
- *"What's the monthly payment on this?"* → Pulls listing price, current rates, estimated taxes/insurance → *"With 20% down at today's rates, approximately $2,650/month including taxes and insurance. Want me to connect you with a Zillow Home Loans officer for a precise quote?"*
- *"I have a showing tomorrow but need to reschedule"* → **Capture Agent** logs the request, notifies the agent
- *"My neighbor's listing has incorrect information"* → **Triage** routes to content team
- *"I'm being discriminated against by an agent"* → **Escalation** to fair housing compliance immediately

**Morning Report** to Premier Agent: *"23 inquiries on your listings overnight. 12 availability checks. 6 showing requests booked (3 for today, 3 this weekend). 3 mortgage calculator queries (forwarded to Zillow Home Loans). 2 general neighborhood questions resolved."*

---

## Zillow-Specific Strategic Advantages

| Factor | Impact |
|---|---|
| **Data moat** | Zillow has the largest property dataset in the US — Zestimates, tax records, school data, flood zones, permits, neighborhood stats. UC1/UC2 retrieval across these silos via voice is a massive UX leap |
| **Dual revenue model** | UC3 campaigns serve both Premier Agent retention (lead quality) AND Zillow Home Loans conversion (mortgage origination). Every call is a potential revenue event on two axes |
| **Mortgage funnel** | UC4 voice intake for mortgage pre-qual directly replaces a high-abandon web form. Voice completion rates consistently beat form fills by 3-5x |
| **Agent network** | 130K+ Premier Agents who would pay more for AI-enriched leads with buyer browsing context, pre-qualification status, and after-hours coverage |
| **Peak browsing hours** | Zillow traffic peaks evenings and weekends — exactly when agents are unavailable. UC5 captures the highest-intent browsing window |
| **Transaction complexity** | Real estate involves more cross-domain queries than any other marketplace (legal, financial, neighborhood, structural, regulatory). UC2 parallel retrieval is a natural fit |

---

## The Strategic Pitch

Zillow's transformation ambition has always been to move from "search portal" to "transaction platform." The agentic voice system accelerates that by:

1. **Owning the buyer conversation** — Instead of handing off a cold lead form to a Premier Agent, Zillow's AI has already qualified the buyer, pre-approved them via Zillow Home Loans, and scheduled the showing. The agent gets a warm, contextualized lead.

2. **Mortgage origination at scale** — UC4 voice intake + UC3 outbound campaigns create a conversational mortgage funnel that's far more effective than web forms. Every buyer interaction is a Zillow Home Loans opportunity.

3. **Agent stickiness** — Premier Agents paying $500-1000/month get AI-powered after-hours coverage, instant lead follow-up, and enriched lead profiles. That's a premium tier worth paying more for.

---

## RAG Knowledge Base Contents

The RAG corpus would be loaded with:
- Zestimate models and pricing history
- Property tax records and assessment data
- School district ratings (GreatSchools)
- FEMA flood zone maps
- Walk Score / Transit Score data
- Crime statistics by neighborhood
- Permit and renovation history
- HOA rules and fees
- Mortgage rate data (Zillow Home Loans)
- State-by-state closing cost and transfer tax rules
- Fair housing regulations and compliance guidelines
- Comparable sales (comps) databases
- Neighborhood demographic and trend data

## Comparison: Auto vs. Real Estate Fit

| Dimension | AutoTrader / BaT | Zillow |
|---|---|---|
| Query complexity | Medium (price, specs, reliability) | Very high (financial, legal, geographic, structural, regulatory) |
| Transaction value | $10K-200K | $200K-2M+ |
| Lead response sensitivity | High (5-min rule) | Very high (21x conversion at 5 min) |
| Cross-domain data | 3-4 domains | 6-8 domains |
| Regulatory exposure | Title/registration | Fair housing, RESPA, state licensing |
| Monetization paths | 1 (dealer leads or seller fees) | 3 (agent leads, mortgage origination, rental ads) |
| After-hours demand | Moderate | Very high (peak browsing = evenings/weekends) |

Real estate is the strongest vertical fit for this system due to the combination of transaction complexity, data depth, and multiple monetization paths per interaction.
