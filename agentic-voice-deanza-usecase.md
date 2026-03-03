# Agentic Voice AI — De Anza College (Education) Use Case Analysis

> **Date:** 2026-03-02
> **Reference:** `agentic-voice-spec.md`

---

## How the Agentic Voice System Applies to De Anza College

De Anza College is a **public community college** in Cupertino, CA — top in Silicon Valley for transfers to UC/CSU. They serve ~20,000 students across 65+ degree fields with extensive support services (financial aid, counseling, EOPS, veterans, international students). Community colleges are operationally complex: they're simultaneously an admissions office, registrar, financial aid office, counseling center, career center, and transfer advising hub — all chronically understaffed.

---

### UC1: Multi-Step Voice Query Resolution → "How Do I..." Student Support

Community college students — especially first-generation — don't know what they don't know. Their questions are multi-layered:

Caller: *"I want to transfer to UC Berkeley for computer science. What classes do I need, am I on track, and can I still get financial aid if I go part-time next quarter?"*

That spans three domains (transfer requirements, academic progress, financial aid policy). The agentic loop:
1. **Step 1** — Retrieves UC Berkeley CS transfer requirements from ASSIST.org articulation data in the knowledge base
2. **Step 2** — Cross-references against the student's completed coursework (or general De Anza CS pathway if unauthenticated)
3. **Step 3** — Pulls financial aid enrollment requirements — minimum unit thresholds for Pell Grant, Cal Grant, BOG fee waiver
4. **Step 4** — Checks if part-time status triggers Satisfactory Academic Progress (SAP) implications
5. **Synthesizes**: *"For UC Berkeley CS, you need MATH 1A-1C, CIS 22A-22C, and PHYS 4A-4C plus your GEs. Based on the standard pathway, you'd have 3 more quarters. Going part-time extends that but you'd keep your Pell Grant as long as you're enrolled in at least 6 units. However, your Cal Grant requires at least half-time enrollment — that's 6 units at De Anza. Want me to walk through which specific classes to take next quarter?"*

Today this answer requires a student to visit a counselor (2-3 week wait for appointments), the financial aid office (45-minute wait), and the transfer center separately.

---

### UC2: Transfer Chain Orchestration → The End of the Campus Runaround

The #1 community college student complaint: **being sent from office to office.** A student's question touches admissions, financial aid, counseling, and department-specific advising — four different offices, four different lines.

Student calls: *"I'm a veteran, I need to enroll for spring, I want to use my GI Bill, and I need a class that satisfies both my GE requirement and my nursing prerequisite."*

Today that's **four stops**: Veterans Resource Center → Admissions & Records → Financial Aid (GI Bill certification) → Nursing department advising. The **Router Agent** fans out:

- **Veterans collection** — GI Bill eligibility, certification process, VA enrollment requirements, VRC services
- **Enrollment collection** — Spring registration dates, enrollment steps, residency requirements, prerequisite clearances
- **Financial aid collection** — GI Bill payment timelines, Chapter 33 vs. 30 vs. 31 benefits, concurrent financial aid eligibility
- **Academic collection** — Course catalog, GE requirements, nursing prerequisite matrix, section availability

**Merger**: *"You'll need to submit your Certificate of Eligibility to the Veterans Resource Center in the Admin building — they can certify your enrollment for Chapter 33 benefits. Spring registration opens November 15 for continuing students. For a class that covers both a GE and nursing prereq, BIOL 6A (Cell & Molecular Biology) satisfies Area B2 Natural Science and is a required nursing prerequisite. There are 3 sections with open seats. Would you like me to help you plan your full spring schedule?"*

De Anza has all this information — it's just scattered across different offices, different websites, and different PDFs.

---

### UC3: Outbound Campaign Agent → Enrollment Recovery & Student Success

Community colleges lose **30-40% of students between terms** — they simply don't re-enroll. Most colleges have no systematic way to reach out. This is where UC3 transforms retention.

**Scenario A — Enrollment Recovery (Stop-Outs):**

- Student enrolled fall quarter but didn't register for winter
- **Research Agent** pulls: last courses taken, GPA, declared major/pathway, financial aid status, any holds on account
- **Script Planner**: *"Hi Marcus, this is De Anza College. I noticed you completed your fall classes with a 3.2 GPA — great job in MATH 1A. I wanted to check in because you haven't registered for winter yet and registration closes Friday. You're on track for the CS transfer pathway and the next course in your sequence, MATH 1B, has seats available on Tuesdays and Thursdays. Is there anything preventing you from enrolling?"*
- **Phone Agent** handles the conversation — if the barrier is financial, it can explain aid options from RAG context. If it's scheduling, it can suggest alternative sections
- **Post-Call Agent** logs the outcome, flags students who need counselor follow-up

**Scenario B — Financial Aid Completion Campaigns:**

- Student started a FAFSA but didn't complete it, or was selected for verification and hasn't submitted documents
- Research Agent pulls: FAFSA status, missing documents, estimated aid package
- *"Hi Ana, I'm calling from De Anza Financial Aid. You started your FAFSA and you're eligible for up to $7,395 in Pell Grant funding, but we need your tax transcript to complete the verification. I can walk you through how to request it from the IRS right now — it takes about 5 minutes."*

**Scenario C — Degree Completion Nudges:**

- Student has completed 80%+ of requirements for a degree/certificate but hasn't petitioned
- *"Hi Kevin, I'm calling because our records show you've completed 52 of the 60 units needed for your AA in Business Administration. You're just 2 classes away. Would you like to meet with a counselor to plan your final quarter?"*

These campaigns directly address the **completion agenda** — the primary metric by which community colleges are funded in California's Student Centered Funding Formula (SCFF). Every additional completion = additional state funding.

---

### UC4: Document Intake & Qualification → Admissions Onboarding & Program Eligibility

Community college onboarding is notoriously confusing — new students must complete 5-7 steps before they can register, and many drop out of the process before ever taking a class.

**New Student Onboarding via Voice:**

1. **Classifier** — *"I want to enroll at De Anza."* Agent identifies: new student, needs full matriculation walkthrough
2. **Interviewer** — Guided Q&A replacing the confusing web checklist:
   - *"Have you applied through CCCApply yet?"*
   - *"Are you a California resident?"*
   - *"Have you completed high school or have a GED?"*
   - *"What program or major are you interested in?"*
   - *"Do you plan to transfer to a four-year university?"*
   - *"Have you completed the FAFSA or California Dream Act application?"*
   - *"Do you have transcripts from other colleges?"*
3. **Eligibility Agent** — Based on responses:
   - Determines residency status and tuition implications
   - Identifies which orientation track (first-time student, transfer, international, returning)
   - Checks if the student qualifies for special programs (EOPS, Puente, Umoja, STEM pathways, Men of Color Community)
   - Flags if they need assessment/placement for math and English
4. **Scheduler** — Books orientation session, counseling appointment for ed plan, and assessment if needed

**Nursing/Selective Program Qualification:**

Same pattern for competitive programs:
- Collects prerequisite completion, GPA, TEAS score, certifications
- Evaluates against program admission criteria
- Tells the student where they stand and what's missing before they invest time in a formal application

---

### UC5: After-Hours Autonomous Agent → 24/7 Student Services

Students work jobs. Many De Anza students are working adults, parents, or evening students who can't call during business hours (8-5 M-F). The offices are closed when students need them most.

- *"When is the deadline to drop a class without a W?"* → **Resolution Agent** retrieves academic calendar → *"The last day to drop without a W on your record is October 11. After that, drops will show as a W through November 15. Would you like help deciding whether to drop?"*
- *"How do I request my transcripts?"* → Step-by-step instructions from RAG knowledge base, with links to the request portal
- *"I'm homeless and don't know where to get help"* → **Triage** routes to basic needs resources: *"De Anza has a Resource Hub in the Hinson Campus Center with food, hygiene items, and housing referrals. They're open Monday-Thursday 8-5. If you need immediate help tonight, I can connect you to 211 Santa Clara County."* Flags as urgent for follow-up
- *"I need to appeal my financial aid suspension"* → **Capture Agent** explains the SAP appeal process from RAG docs, collects student info, creates a case for the financial aid office
- *"I think I'm having a mental health crisis"* → **Escalation** immediately: *"I want to make sure you're safe. If you're in immediate danger, please call 988 (Suicide & Crisis Lifeline). De Anza's Mental Health & Wellness Center also offers same-day crisis appointments at 408-864-8868."*

**Morning Report** to Student Services: *"67 after-hours calls. 38 resolved (registration deadlines, transcript requests, class schedules, parking info). 14 captured (financial aid appeals, counseling appointment requests, petition questions). 12 routed to specific departments for follow-up. 3 escalated (1 basic needs crisis, 1 mental health concern, 1 Title IX report)."*

---

## Education-Specific Considerations

### Equity and Access

Community colleges serve the most diverse student populations in higher education. The voice AI system must account for:

| Consideration | Implementation |
|---|---|
| **Multilingual support** | De Anza serves significant Mandarin, Spanish, Vietnamese, and Korean-speaking populations. Voice STT/TTS must support multiple languages. RAG knowledge base should include translated materials |
| **First-generation students** | System should detect when a student doesn't know the right question to ask and proactively offer context ("You mentioned transferring — have you heard of the TAG guarantee program?") |
| **Digital divide** | Phone-based voice access reaches students who can't navigate complex web portals or don't have reliable internet |
| **ADA compliance** | Voice interface is inherently accessible for visually impaired students. Must also support TTY/TDD for deaf/hard of hearing |
| **FERPA** | Student educational records are protected. Authentication required before disclosing grades, enrollment status, or financial aid details. General policy questions don't require auth |

### Safety Guardrails (Education-Specific)

- **Mental health crisis detection** — Keywords like "suicide", "self-harm", "hopeless", "can't go on" trigger immediate escalation to crisis resources (988, campus wellness center)
- **Basic needs crisis** — "homeless", "hungry", "can't afford food" trigger warm referral to Resource Hub and 211 Santa Clara County
- **Title IX** — Reports of sexual harassment, assault, or discrimination escalate immediately to Title IX coordinator
- **No academic advice beyond policy** — System provides information (requirements, deadlines, policies) but explicitly defers academic advising decisions to counselors ("I can show you the requirements, but I'd recommend meeting with a counselor to build your specific ed plan")

---

## De Anza-Specific Strategic Value

| Factor | Impact |
|---|---|
| **Counselor shortage** | CA community colleges average 900:1 student-to-counselor ratio. UC1/UC2 handle routine information queries, freeing counselors for complex advising |
| **SCFF funding model** | California's Student Centered Funding Formula rewards completions, transfers, and equity outcomes. UC3 campaigns directly drive these funded metrics |
| **Enrollment cliff** | Community colleges face declining enrollment post-pandemic. UC3 stop-out recovery and UC4 frictionless onboarding directly address enrollment numbers |
| **Equity gaps** | First-gen and underrepresented students disproportionately experience the "campus runaround." UC2 elimination of transfer chains is an equity intervention |
| **Financial aid completion** | ~40% of eligible students don't complete FAFSA. UC3 verification completion campaigns recover millions in unclaimed aid |
| **After-hours access** | Working adult students (a large percentage of CC enrollment) can only call evenings/weekends. UC5 serves this population for the first time |
| **Onboarding attrition** | Many applicants never complete matriculation steps. UC4 guided onboarding reduces this dropout-before-enrollment problem |

---

## The Strategic Pitch

Community colleges are the **highest-impact, most underserved** vertical for this system:

1. **Highest information asymmetry** — Students (especially first-gen) don't know what they don't know. The multi-step agentic approach proactively surfaces information they wouldn't think to ask for. A student asking about "transferring" might not know about TAG, IGETC, or that their financial aid transfers too.

2. **Most severe staffing constraints** — 900:1 counselor ratios mean students wait weeks for appointments. The voice AI handles 80% of information queries (deadlines, requirements, policies) instantly, reserving counselor time for actual advising.

3. **Directly funded outcomes** — California's SCFF literally pays community colleges per completion, per transfer, and per equity milestone. Every UC3 campaign that re-enrolls a stop-out, completes a FAFSA, or nudges a near-completer to petition is *directly measurable funding recovery*.

4. **Equity as a feature** — Multilingual voice access, phone-first design (no app or portal required), and proactive outreach to at-risk students makes the AI system an equity intervention, not just an efficiency tool.

---

## RAG Knowledge Base Contents

The RAG corpus would be loaded with:
- Course catalog and class schedules (updated quarterly)
- Transfer articulation data (ASSIST.org for UC/CSU)
- Degree and certificate requirements (all 65+ programs)
- Financial aid policies (federal, state, institutional)
- FAFSA and California Dream Act procedures
- Academic calendar and deadlines
- GE patterns (CSU GE, IGETC, De Anza local GE)
- Selective program admission criteria (Nursing, Automotive, etc.)
- Student services directory (EOPS, DSPS, Veterans, International)
- Basic needs resources (food, housing, transportation, mental health)
- Campus policies (academic integrity, conduct, Title IX)
- Frequently asked questions from each department
- Prerequisite and corequisite matrices
- Transfer admission guarantee (TAG) requirements by UC campus

---

## Comparison Across All Verticals

| Dimension | Auto | Real Estate | Healthcare | Education |
|---|---|---|---|---|
| Query complexity | Medium | High | Very high | High (multi-domain, policy-heavy) |
| Regulatory burden | Low | Medium | Very high | Medium (FERPA, Title IX, ADA) |
| Transfer chain depth | 2-3 | 3-4 | 4-6 | 4-5 (admissions, financial aid, counseling, department, special programs) |
| Outbound campaign ROI | Lead conversion | Lead + mortgage | Quality scores + readmission avoidance | Enrollment recovery + SCFF funding + FAFSA completion |
| After-hours demand | Moderate | High | Very high | High (working adult students) |
| Equity implications | Low | Low-medium | Medium | Very high (first-gen, multilingual, basic needs) |
| Staffing constraint | Moderate | Moderate | High | Severe (900:1 counselor ratio) |
| Safety criticality | Low | Low | High (clinical) | Medium (mental health crisis, basic needs, Title IX) |
| Revenue per interaction | $50-500 (lead) | $500-5,000 | $20-50 (cost avoidance) | $50-200 (SCFF funding per completion/transfer) |

---

## Addendum: MyPortal + Canvas — Transforming the Student/Faculty Interface

### The MyPortal + Canvas Pain Point

The student experience is fragmented across two systems that don't talk to each other well:

- **MyPortal (Ellucian/Banner)** — Registration, financial aid, account holds, payment, enrollment verification, unofficial transcripts, degree audit
- **Canvas (Instructure LMS)** — Course content, assignments, grades, discussions, messaging with faculty, announcements, SpeedGrader feedback

A student checking "am I on track?" has to log into MyPortal for their degree audit, then Canvas for current grades in each class, then back to MyPortal for financial aid status. Faculty see their students in Canvas but have no visibility into the student's institutional context (holds, financial aid problems, support program eligibility).

The agentic voice system sits **on top of both**, querying across them as RAG collections.

---

### How Each UC Transforms the Student-Faculty Relationship Through MyPortal + Canvas

#### UC1 — Questions That Span Both Systems

*"I got a C- in MATH 1A — can I still move to MATH 1B, and did this affect my financial aid?"*

- **Step 1** — Retrieves MATH 1B prerequisite requirements (Canvas/catalog data): minimum C required
- **Step 2** — Checks the student's MATH 1A grade (Canvas gradebook)
- **Step 3** — Pulls SAP (Satisfactory Academic Progress) policy from financial aid docs — did their GPA drop below 2.0? Are they below the 67% completion rate?
- **Synthesizes**: *"A C- does not satisfy the C minimum prerequisite for MATH 1B. You'd need to retake MATH 1A. Regarding financial aid — your cumulative GPA is still 2.3, so you're above the 2.0 SAP threshold. Your aid is not affected. Would you like me to find open MATH 1A sections for next quarter?"*

Today a student would email their instructor, wait 2-3 days, then visit financial aid, wait 45 minutes — all while panicking.

#### UC2 — Faculty Questions Spanning Canvas + Institutional Data

*"Three of my students stopped attending last week. Are they still enrolled? Should I drop them?"*

Router fans out:
- **Enrollment collection** (MyPortal) — Current enrollment status for each student
- **Canvas activity collection** — Last login date, assignment submission history, discussion participation
- **Policy collection** — Faculty drop policy, census date rules, financial aid implications of instructor-initiated drops

**Merger**: *"Student A last logged into Canvas 12 days ago and is still enrolled — census date has passed, so an instructor drop would result in a W. Student B withdrew from MyPortal yesterday. Student C is still enrolled and submitted an assignment 2 days ago via the mobile app but hasn't attended in person — they may be participating asynchronously."*

#### UC3 — Proactive Outreach Triggered by Canvas + MyPortal Data Together

This is the game-changer. Neither system alone has the full picture, but combined:

**Early Alert Campaigns:**
- Canvas data shows: Student hasn't submitted last 2 assignments, grade dropped from B to D
- MyPortal data shows: Student is on financial aid, a failing grade would put them below SAP
- **Research Agent** combines both: this student is about to lose their financial aid and may not know it
- **Script Planner**: *"Hi Priya, this is De Anza's student success team. I noticed you have two assignments outstanding in CIS 22A, and I wanted to check in. Your current grade puts your financial aid at risk if it stays below a C. Your instructor, Professor Chen, has office hours Thursday 2-3 PM, and the STEM tutoring center has drop-in tutoring for CIS 22A Monday through Wednesday. Can I help you connect with either of those?"*

**Faculty-Initiated Outreach:**
- Faculty flags a student in Canvas as "at risk"
- System automatically enriches with MyPortal context (financial aid status, other course performance, support program enrollment)
- Generates a recommended outreach script for the faculty or makes the call on their behalf

#### UC4 — Canvas-Integrated Intake for Academic Support

Student clicks a "Get Help" button in Canvas (or calls a number from the course page):

1. **Classifier** — Identifies: the student is calling from CIS 22A context, has a D grade, hasn't visited tutoring
2. **Interviewer** — *"Are you struggling with the material, or is something outside of class affecting your work?"* → branches accordingly:
   - Academic: routes to tutoring, study groups, instructor office hours
   - Personal: routes to counseling, basic needs, DSPS if disability-related
   - Financial: routes to financial aid, emergency grants, work-study
3. **Eligibility Agent** — Checks if student qualifies for EOPS, DSPS, or other support programs they're not currently enrolled in
4. **Scheduler** — Books tutoring session, counseling appointment, or connects to the relevant program

#### UC5 — After-Hours Canvas Questions

Students do homework at 11 PM. Canvas questions peak late at night:

- *"I submitted my assignment but it says 'late' — can my professor still accept it?"* → **Resolution Agent** pulls the course late policy from the syllabus (stored in RAG as a Canvas-sourced document) → *"Professor Chen's syllabus allows late submissions up to 48 hours with a 10% penalty. Your submission was 3 hours past the deadline, so it should be accepted with the penalty applied. If you believe there were extenuating circumstances, you can message your professor through Canvas."*
- *"I can't access the exam — it says locked"* → Retrieves exam availability window → *"The exam opens tomorrow at 8 AM and closes Friday at 11:59 PM. It's not available yet."*
- *"My grade is wrong"* → **Capture Agent** logs the grade dispute, notifies faculty in the morning

---

### MyPortal + Canvas RAG Collections

The agentic system treats these as parallel retrieval collections:

| Collection | Source System | Data Types |
|---|---|---|
| **Enrollment** | MyPortal (Banner) | Registration status, holds, residency, enrollment history |
| **Financial Aid** | MyPortal (Banner) | FAFSA status, aid package, SAP standing, disbursement dates |
| **Degree Audit** | MyPortal (DegreeWorks) | Completed requirements, remaining courses, GPA by category |
| **Grades & Activity** | Canvas | Current grades, assignment submissions, last login, discussion participation |
| **Course Content** | Canvas | Syllabi, late policies, exam schedules, instructor office hours |
| **Faculty Roster** | Canvas + MyPortal | Student lists enriched with institutional context |
| **Catalog & Policy** | Institutional docs | Prerequisites, GE patterns, academic policies, program requirements |
| **Support Services** | Institutional docs | Tutoring schedules, EOPS/DSPS eligibility, counseling availability |

The key insight: **Canvas knows what's happening in the classroom. MyPortal knows what's happening institutionally. The agentic layer is the first system that queries both simultaneously** — enabling interventions that neither system can trigger alone (e.g., "failing grade + financial aid at risk" requires data from both).

---

### Impact on Student-Faculty Relationship

| Today (Fragmented) | With Agentic Voice Layer |
|---|---|
| Faculty sees grades in Canvas but doesn't know a student is about to lose financial aid | System combines both signals and triggers proactive outreach |
| Student emails professor about prerequisites, waits 2-3 days | Instant voice answer pulling from catalog + Canvas + MyPortal |
| Faculty manually checks enrollment status in MyPortal for each absent student | Single voice query returns enrollment + Canvas activity for all flagged students |
| Student visits 3 offices to understand why they have a hold | UC2 parallel retrieval across enrollment, financial aid, and student accounts in one call |
| At-risk students fall through the cracks between Canvas early alerts and counselor caseloads | UC3 campaigns automatically act on early alert flags with enriched context |
| Student can't get help with Canvas at 11 PM | UC5 resolves syllabus/deadline/submission questions instantly after hours |
