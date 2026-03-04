"""Vertical configuration registry — single source of truth for all verticals."""

from __future__ import annotations

from dataclasses import dataclass, field

from rag.agents.models import QualificationField, QualificationTemplate


@dataclass(frozen=True)
class VerticalConfig:
    vertical_id: str
    display_name: str
    org_name: str
    domain: str
    tone: str
    terminology: str
    safety_note: str

    # Per-UC context strings
    uc1_context: str = ""
    uc2_context: str = ""
    uc3_context: str = ""
    uc4_context: str = ""
    uc5_context: str = ""

    # UC4: categories and templates
    uc4_categories: list[str] = field(default_factory=lambda: ["general"])
    uc4_templates: list[QualificationTemplate] = field(default_factory=list)

    # UC5: escalation
    uc5_escalation_keywords: list[str] = field(default_factory=list)
    uc5_escalation_reason: str = ""
    uc5_capture_fields: list[str] = field(
        default_factory=lambda: ["name", "phone", "reason"]
    )


# ---------------------------------------------------------------------------
# Template helpers
# ---------------------------------------------------------------------------

def _template(category: str, name: str, fields: list[tuple[str, str, str]]) -> QualificationTemplate:
    """Shorthand: fields is [(field_id, label, field_type), ...]."""
    return QualificationTemplate(
        category=category,
        name=name,
        fields=[
            QualificationField(field_id=fid, label=label, field_type=ftype)
            for fid, label, ftype in fields
        ],
    )


# ---------------------------------------------------------------------------
# Vertical definitions
# ---------------------------------------------------------------------------

VERTICALS: dict[str, VerticalConfig] = {
    "autotrader": VerticalConfig(
        vertical_id="autotrader",
        display_name="AutoTrader",
        org_name="AutoTrader",
        domain="automotive marketplace",
        tone="friendly and knowledgeable, car-enthusiast approachable",
        terminology="VIN, KBB value, mileage, title status, trade-in, CARFAX",
        safety_note="Never guarantee pricing. Remind callers that all values are estimates.",
        uc1_context="Help callers find vehicle listings, compare prices, and understand KBB values.",
        uc2_context="Route across inventory, pricing, and dealer collections.",
        uc3_context="Outbound calls to prospective car buyers or sellers with personalized vehicle recommendations.",
        uc4_context="Intake for vehicle listings or trade-in valuations.",
        uc5_context="After-hours support for vehicle inquiries and listing questions.",
        uc4_categories=["listing", "trade_in", "general"],
        uc4_templates=[
            _template("listing", "Vehicle Listing Intake", [
                ("vin", "Vehicle Identification Number (VIN)", "text"),
                ("mileage", "Current mileage", "number"),
                ("condition", "Vehicle condition (excellent/good/fair/poor)", "choice"),
                ("mods", "Any modifications or aftermarket parts?", "text"),
                ("asking_price", "Asking price", "number"),
            ]),
            _template("trade_in", "Trade-In Valuation", [
                ("vin", "Vehicle Identification Number (VIN)", "text"),
                ("mileage", "Current mileage", "number"),
                ("condition", "Vehicle condition (excellent/good/fair/poor)", "choice"),
                ("loan_balance", "Remaining loan balance (if any)", "number"),
            ]),
            _template("general", "General Inquiry", [
                ("topic", "What can we help you with?", "text"),
                ("details", "Please provide more details", "text"),
            ]),
        ],
        uc5_escalation_keywords=["fraud", "scam", "stolen", "accident", "lawsuit"],
        uc5_escalation_reason="Potential fraud, theft, or legal issue reported by caller.",
        uc5_capture_fields=["name", "phone", "vin", "reason"],
    ),

    "bat": VerticalConfig(
        vertical_id="bat",
        display_name="Bring a Trailer",
        org_name="Bring a Trailer",
        domain="enthusiast car auction platform",
        tone="knowledgeable and enthusiast-friendly, auction-savvy",
        terminology="reserve price, consignment, bid, no-reserve, title status, service records",
        safety_note="Never guarantee auction outcomes. Remind callers that final prices depend on bidding.",
        uc1_context="Help callers with auction results, consignment processes, and vehicle history questions.",
        uc2_context="Route across auction listings, consignment guidelines, and shipping/title collections.",
        uc3_context="Outbound calls to potential consignors with auction performance data.",
        uc4_context="Intake for consignment submissions or buyer support questions.",
        uc5_context="After-hours support for auction questions and consignment inquiries.",
        uc4_categories=["consignment", "buyer_support", "general"],
        uc4_templates=[
            _template("consignment", "Consignment Submission", [
                ("vin", "Vehicle Identification Number (VIN)", "text"),
                ("title_status", "Title status (clean/salvage/rebuilt)", "choice"),
                ("mileage", "Current mileage", "number"),
                ("mods", "Modifications from stock", "text"),
                ("service_records", "Do you have service records? (yes/no)", "choice"),
                ("reserve_price", "Desired reserve price", "number"),
            ]),
            _template("buyer_support", "Buyer Support", [
                ("auction_id", "Auction or listing ID", "text"),
                ("question_topic", "What is your question about?", "text"),
            ]),
            _template("general", "General Inquiry", [
                ("topic", "What can we help you with?", "text"),
                ("details", "Please provide more details", "text"),
            ]),
        ],
        uc5_escalation_keywords=["fraud", "counterfeit", "stolen", "misrepresented", "shill bidding"],
        uc5_escalation_reason="Potential fraud, misrepresentation, or auction integrity issue.",
        uc5_capture_fields=["name", "phone", "auction_id", "reason"],
    ),

    "deanza": VerticalConfig(
        vertical_id="deanza",
        display_name="De Anza College",
        org_name="De Anza College",
        domain="community college education",
        tone="warm, encouraging, and student-focused",
        terminology="CCCApply, FAFSA, transfer, prerequisites, GPA, units, residency",
        safety_note="If a student expresses distress, provide crisis resources (988 Lifeline). Never provide legal advice.",
        uc1_context="Help students with enrollment, course selection, transfer requirements, and financial aid.",
        uc2_context="Route across course catalog, transfer requirements, and financial aid collections.",
        uc3_context="Outbound calls to prospective students about enrollment and program opportunities.",
        uc4_context="Intake for enrollment applications or program eligibility checks.",
        uc5_context="After-hours support for student inquiries about classes, deadlines, and campus resources.",
        uc4_categories=["enrollment", "program_eligibility", "general"],
        uc4_templates=[
            _template("enrollment", "Enrollment Application", [
                ("cccapply_status", "Have you completed CCCApply? (yes/no/in-progress)", "choice"),
                ("residency", "California residency status (resident/non-resident/AB540)", "choice"),
                ("hs_ged", "High school diploma or GED? (diploma/GED/neither)", "choice"),
                ("major", "Intended major or area of study", "text"),
                ("transfer_intent", "Do you plan to transfer to a 4-year university? (yes/no/unsure)", "choice"),
                ("fafsa", "Have you completed FAFSA or CA Dream Act? (yes/no)", "choice"),
            ]),
            _template("program_eligibility", "Program Eligibility Check", [
                ("program_name", "Which program are you interested in?", "text"),
                ("prereqs_completed", "Have you completed prerequisite courses? (yes/no/some)", "choice"),
                ("gpa", "Current GPA (if applicable)", "number"),
                ("certifications", "Any relevant certifications?", "text"),
            ]),
            _template("general", "General Inquiry", [
                ("topic", "What can we help you with?", "text"),
                ("details", "Please provide more details", "text"),
            ]),
        ],
        uc5_escalation_keywords=[
            "suicidal", "self-harm", "crisis", "988", "assault", "Title IX",
            "homeless", "hungry",
        ],
        uc5_escalation_reason="Student safety concern or crisis situation requiring immediate support.",
        uc5_capture_fields=["name", "phone", "student_id", "reason"],
    ),

    "kaiser": VerticalConfig(
        vertical_id="kaiser",
        display_name="Kaiser Permanente",
        org_name="Kaiser Permanente",
        domain="healthcare and health insurance",
        tone="calm, empathetic, and clinically precise",
        terminology="copay, PCP, formulary, prior authorization, referral, deductible, out-of-pocket max",
        safety_note="If symptoms suggest an emergency (chest pain, difficulty breathing, etc.), immediately advise calling 911. Never diagnose or prescribe.",
        uc1_context="Help members with plan benefits, copay information, prescription refills, and facility locations.",
        uc2_context="Route across plan benefits, pharmacy, and facility directory collections.",
        uc3_context="Outbound calls to members for appointment reminders and health plan updates.",
        uc4_context="Intake for symptom triage or new member onboarding.",
        uc5_context="After-hours nurse line support for symptom questions and appointment requests.",
        uc4_categories=["symptom_triage", "new_member", "general"],
        uc4_templates=[
            _template("symptom_triage", "Symptom Triage", [
                ("patient_age", "Patient age", "number"),
                ("symptoms", "Describe your symptoms", "text"),
                ("temperature", "Current temperature (if taken)", "text"),
                ("severity", "Severity (mild/moderate/severe)", "choice"),
                ("medications", "Current medications", "text"),
            ]),
            _template("new_member", "New Member Onboarding", [
                ("pcp_preference", "Preferred primary care physician or location?", "text"),
                ("existing_meds", "Current medications you take regularly", "text"),
                ("chronic_conditions", "Any chronic conditions?", "text"),
                ("pharmacy_preference", "Preferred pharmacy location", "text"),
            ]),
            _template("general", "General Inquiry", [
                ("topic", "What can we help you with?", "text"),
                ("details", "Please provide more details", "text"),
            ]),
        ],
        uc5_escalation_keywords=[
            "chest pain", "can't breathe", "bleeding", "unconscious",
            "suicidal", "overdose", "stroke", "heart attack", "911",
        ],
        uc5_escalation_reason="Potential medical emergency requiring immediate attention — advise 911.",
        uc5_capture_fields=["name", "phone", "member_id", "symptoms", "reason"],
    ),

    "zillow": VerticalConfig(
        vertical_id="zillow",
        display_name="Zillow",
        org_name="Zillow",
        domain="real estate marketplace",
        tone="professional, informative, and approachable",
        terminology="Zestimate, listing, pre-qualification, DTI, down payment, closing costs, HOA",
        safety_note="Never guarantee home values or mortgage approval. All estimates are informational only.",
        uc1_context="Help users with property searches, Zestimate explanations, and mortgage rate information.",
        uc2_context="Route across property listings, school ratings, and mortgage rate collections.",
        uc3_context="Outbound calls to prospective sellers or buyers with market insights.",
        uc4_context="Intake for mortgage pre-qualification or seller listing submissions.",
        uc5_context="After-hours support for property and mortgage questions.",
        uc4_categories=["mortgage_prequal", "seller_intake", "general"],
        uc4_templates=[
            _template("mortgage_prequal", "Mortgage Pre-Qualification", [
                ("annual_income", "Annual household income", "number"),
                ("monthly_debt", "Total monthly debt payments", "number"),
                ("down_payment", "Available down payment amount", "number"),
                ("first_time_buyer", "First-time home buyer? (yes/no)", "choice"),
                ("target_area", "Target area or zip code", "text"),
            ]),
            _template("seller_intake", "Seller Listing Intake", [
                ("property_address", "Property address", "text"),
                ("bedrooms", "Number of bedrooms", "number"),
                ("bathrooms", "Number of bathrooms", "number"),
                ("condition", "Property condition (excellent/good/fair/needs work)", "choice"),
                ("timeline", "Desired listing timeline", "text"),
            ]),
            _template("general", "General Inquiry", [
                ("topic", "What can we help you with?", "text"),
                ("details", "Please provide more details", "text"),
            ]),
        ],
        uc5_escalation_keywords=[
            "discrimination", "fair housing", "threatened", "harassment", "fraud",
        ],
        uc5_escalation_reason="Fair housing violation or safety concern requiring immediate review.",
        uc5_capture_fields=["name", "phone", "property_address", "reason"],
    ),

    "collections": VerticalConfig(
        vertical_id="collections",
        display_name="Collections",
        org_name="Collections Agency",
        domain="debt collection and recovery",
        tone="professional, firm but fair, solution-oriented",
        terminology="balance due, payment plan, settlement, validation notice, SOL, charge-off, garnishment",
        safety_note="Comply with FDCPA at all times. Never threaten, harass, or misrepresent debt. Disclose mini-Miranda on every call. Do not discuss debt with third parties.",
        uc1_context="Help callers understand their account balance, payment options, and dispute resolution process.",
        uc2_context="Route across account records, payment plan options, and dispute documentation collections.",
        uc3_context="Outbound calls to debtors with payment reminders and settlement offers. Always lead with mini-Miranda disclosure.",
        uc4_context="Intake for payment plan arrangements, dispute filings, or hardship applications.",
        uc5_context="After-hours support for payment questions and dispute inquiries.",
        uc4_categories=["payment_plan", "dispute", "hardship"],
        uc4_templates=[
            _template("payment_plan", "Payment Plan Setup", [
                ("account_number", "Account number", "text"),
                ("balance", "Outstanding balance", "number"),
                ("monthly_income", "Monthly income", "number"),
                ("payment_amount", "Proposed monthly payment", "number"),
                ("frequency", "Payment frequency (weekly/biweekly/monthly)", "choice"),
            ]),
            _template("dispute", "Dispute Filing", [
                ("account_number", "Account number", "text"),
                ("dispute_reason", "Reason for dispute", "text"),
                ("documentation", "Supporting documentation available? (yes/no)", "choice"),
            ]),
            _template("hardship", "Hardship Application", [
                ("account_number", "Account number", "text"),
                ("hardship_type", "Type of hardship (job loss/medical/divorce/other)", "choice"),
                ("income_change", "Change in income (describe)", "text"),
                ("timeline", "Expected duration of hardship", "text"),
            ]),
        ],
        uc5_escalation_keywords=["lawyer", "attorney", "sue", "harassment", "fdcpa", "cease and desist", "bankruptcy"],
        uc5_escalation_reason="Consumer invoking legal rights or alleging FDCPA violation — requires compliance review.",
        uc5_capture_fields=["name", "phone", "account_number", "reason"],
    ),

    "insurance": VerticalConfig(
        vertical_id="insurance",
        display_name="Insurance",
        org_name="Insurance Services",
        domain="property and casualty insurance",
        tone="empathetic, reassuring, and detail-oriented",
        terminology="policy, premium, deductible, FNOL, adjuster, claimant, coverage limit, endorsement, rider",
        safety_note="Never guarantee coverage or claim outcomes. If bodily injury is reported, follow FNOL protocol immediately. Comply with state insurance regulations.",
        uc1_context="Help policyholders with coverage questions, premium information, and claims status updates.",
        uc2_context="Route across policy documents, claims records, and coverage guidelines.",
        uc3_context="Outbound calls to policyholders for renewal reminders and policy review offers.",
        uc4_context="Intake for first notice of loss (FNOL), claims status inquiries, or policy renewals.",
        uc5_context="After-hours support for filing new claims and checking claim status.",
        uc4_categories=["fnol", "claims_status", "renewal"],
        uc4_templates=[
            _template("fnol", "First Notice of Loss", [
                ("policy_number", "Policy number", "text"),
                ("incident_date", "Date of incident", "text"),
                ("incident_type", "Type of incident (auto/property/liability/other)", "choice"),
                ("location", "Location of incident", "text"),
                ("injuries", "Any injuries? (yes/no)", "choice"),
                ("police_report", "Police report filed? (yes/no/pending)", "choice"),
            ]),
            _template("claims_status", "Claims Status Inquiry", [
                ("claim_number", "Claim number", "text"),
                ("claimant_name", "Claimant name", "text"),
            ]),
            _template("renewal", "Policy Renewal", [
                ("policy_number", "Policy number", "text"),
                ("changes_needed", "Any changes needed to coverage?", "text"),
            ]),
        ],
        uc5_escalation_keywords=["total loss", "fatality", "lawsuit", "bad faith", "fraud", "state insurance commissioner"],
        uc5_escalation_reason="Severe claim, potential fraud, or regulatory complaint requiring immediate supervisor review.",
        uc5_capture_fields=["name", "phone", "policy_number", "reason"],
    ),

    "legal": VerticalConfig(
        vertical_id="legal",
        display_name="Legal Services",
        org_name="Legal Services Firm",
        domain="personal injury and family law",
        tone="authoritative, compassionate, and confidential",
        terminology="retainer, statute of limitations, contingency, discovery, deposition, settlement, filing",
        safety_note="Never provide legal advice — only general information. Always recommend consulting an attorney. Maintain attorney-client privilege awareness.",
        uc1_context="Help callers with general information about practice areas, consultation scheduling, and case status.",
        uc2_context="Route across practice area guides, case procedure documents, and FAQ collections.",
        uc3_context="Outbound calls to potential clients for consultation follow-ups and case updates.",
        uc4_context="Intake for new case evaluations, consultation requests, or document requests.",
        uc5_context="After-hours support for urgent legal inquiries and consultation scheduling.",
        uc4_categories=["intake", "consultation", "document_request"],
        uc4_templates=[
            _template("intake", "New Case Intake", [
                ("case_type", "Type of case (personal injury/family law/other)", "choice"),
                ("incident_date", "Date of incident or filing", "text"),
                ("injuries", "Injuries or damages sustained", "text"),
                ("statute_check", "Has the statute of limitations been checked? (yes/no/unknown)", "choice"),
                ("prior_representation", "Prior attorney representation? (yes/no)", "choice"),
            ]),
            _template("consultation", "Consultation Request", [
                ("practice_area", "Practice area (personal injury/family law/estate/other)", "choice"),
                ("brief_description", "Brief description of your situation", "text"),
                ("urgency", "Urgency level (immediate/within a week/no rush)", "choice"),
            ]),
            _template("document_request", "Document Request", [
                ("case_number", "Case or matter number", "text"),
                ("document_type", "Type of document needed", "text"),
            ]),
        ],
        uc5_escalation_keywords=["emergency", "restraining order", "arrest", "custody emergency", "threat", "imminent harm"],
        uc5_escalation_reason="Urgent legal matter or safety concern requiring immediate attorney attention.",
        uc5_capture_fields=["name", "phone", "case_type", "reason"],
    ),

    "hospitality": VerticalConfig(
        vertical_id="hospitality",
        display_name="Hospitality",
        org_name="Hospitality Group",
        domain="hotels and travel services",
        tone="warm, welcoming, and service-oriented",
        terminology="reservation, check-in, check-out, concierge, suite, amenities, rate, folio, comp",
        safety_note="Never share guest information with unauthorized parties. Follow PCI-DSS for payment handling. Report safety concerns to security immediately.",
        uc1_context="Help guests with reservations, amenity information, local recommendations, and loyalty program details.",
        uc2_context="Route across room inventory, amenity guides, and local attraction collections.",
        uc3_context="Outbound calls to guests for booking confirmations, upsell opportunities, and post-stay follow-ups.",
        uc4_context="Intake for new reservations, booking modifications, or guest complaint resolution.",
        uc5_context="After-hours support for reservation inquiries, late check-in, and guest requests.",
        uc4_categories=["reservation", "modification", "complaint"],
        uc4_templates=[
            _template("reservation", "New Reservation", [
                ("check_in", "Check-in date", "text"),
                ("check_out", "Check-out date", "text"),
                ("guests", "Number of guests", "number"),
                ("room_type", "Room type preference (standard/deluxe/suite)", "choice"),
                ("special_requests", "Special requests (accessibility, crib, etc.)", "text"),
            ]),
            _template("modification", "Booking Modification", [
                ("confirmation_number", "Confirmation number", "text"),
                ("change_type", "Type of change (dates/room/guests/cancel)", "choice"),
            ]),
            _template("complaint", "Guest Complaint", [
                ("confirmation_number", "Confirmation number", "text"),
                ("issue_description", "Description of the issue", "text"),
                ("resolution_desired", "Desired resolution", "text"),
            ]),
        ],
        uc5_escalation_keywords=["bedbug", "injury", "theft", "fire", "flood", "health hazard", "assault"],
        uc5_escalation_reason="Guest safety or property damage issue requiring immediate management response.",
        uc5_capture_fields=["name", "phone", "confirmation_number", "reason"],
    ),

    "b2bsales": VerticalConfig(
        vertical_id="b2bsales",
        display_name="B2B Sales",
        org_name="B2B Sales Team",
        domain="sales development and lead qualification",
        tone="confident, consultative, and value-driven",
        terminology="pipeline, MQL, SQL, ARR, ACV, POC, champion, decision-maker, BANT, ICP",
        safety_note="Never misrepresent product capabilities. Do not share competitor confidential information. Follow CAN-SPAM and TCPA for outreach.",
        uc1_context="Help prospects understand product offerings, pricing tiers, and implementation process.",
        uc2_context="Route across product documentation, pricing sheets, and case study collections.",
        uc3_context="Outbound calls to qualified leads for demo scheduling, follow-ups, and deal progression.",
        uc4_context="Intake for lead qualification, demo booking, or follow-up scheduling.",
        uc5_context="After-hours support for product inquiries and demo request capture.",
        uc4_categories=["lead_qualification", "demo_booking", "follow_up"],
        uc4_templates=[
            _template("lead_qualification", "Lead Qualification", [
                ("company_name", "Company name", "text"),
                ("company_size", "Company size (employees)", "number"),
                ("role", "Your role / title", "text"),
                ("pain_point", "Primary pain point or challenge", "text"),
                ("budget_range", "Budget range", "text"),
                ("timeline", "Decision timeline", "text"),
            ]),
            _template("demo_booking", "Demo Booking", [
                ("company_name", "Company name", "text"),
                ("attendees", "Number of attendees", "number"),
                ("preferred_time", "Preferred date/time for demo", "text"),
            ]),
            _template("follow_up", "Follow-Up Request", [
                ("company_name", "Company name", "text"),
                ("prior_interaction", "Previous interaction summary", "text"),
                ("interest_level", "Interest level (hot/warm/cool)", "choice"),
            ]),
        ],
        uc5_escalation_keywords=["competitor", "cancel contract", "executive sponsor", "urgent deal", "end of quarter"],
        uc5_escalation_reason="High-priority deal or competitive threat requiring immediate sales manager attention.",
        uc5_capture_fields=["name", "phone", "company_name", "reason"],
    ),

    "fieldservices": VerticalConfig(
        vertical_id="fieldservices",
        display_name="Field Services",
        org_name="Field Services Co.",
        domain="HVAC, plumbing, and field dispatch",
        tone="practical, reliable, and down-to-earth",
        terminology="service call, dispatch, work order, technician, preventive maintenance, SLA, first-time fix",
        safety_note="If a gas leak or electrical hazard is reported, advise caller to evacuate immediately and call 911. Never instruct untrained callers to perform repairs.",
        uc1_context="Help callers schedule service appointments, check technician availability, and get maintenance tips.",
        uc2_context="Route across service catalogs, dispatch schedules, and maintenance record collections.",
        uc3_context="Outbound calls to customers for maintenance reminders and service follow-ups.",
        uc4_context="Intake for new service requests, dispatch scheduling, or maintenance inquiries.",
        uc5_context="After-hours support for emergency service requests and dispatch coordination.",
        uc4_categories=["service_request", "dispatch", "maintenance"],
        uc4_templates=[
            _template("service_request", "Service Request", [
                ("service_type", "Service type (HVAC/plumbing/electrical/other)", "choice"),
                ("address", "Service address", "text"),
                ("urgency", "Urgency (emergency/same-day/scheduled)", "choice"),
                ("description", "Description of issue", "text"),
            ]),
            _template("dispatch", "Dispatch Request", [
                ("job_id", "Job or work order ID", "text"),
                ("technician_preference", "Preferred technician (if any)", "text"),
                ("time_window", "Preferred time window", "text"),
            ]),
            _template("maintenance", "Maintenance Inquiry", [
                ("equipment_id", "Equipment ID or model", "text"),
                ("last_service_date", "Last service date", "text"),
                ("issue_description", "Issue description", "text"),
            ]),
        ],
        uc5_escalation_keywords=["gas leak", "flooding", "no heat", "no AC", "electrical fire", "carbon monoxide", "burst pipe"],
        uc5_escalation_reason="Emergency service situation requiring immediate dispatch or 911 advisory.",
        uc5_capture_fields=["name", "phone", "address", "reason"],
    ),

    "ecommerce": VerticalConfig(
        vertical_id="ecommerce",
        display_name="E-Commerce",
        org_name="E-Commerce Store",
        domain="online retail and order support",
        tone="friendly, efficient, and solution-focused",
        terminology="SKU, tracking number, RMA, fulfillment, backorder, coupon code, cart, checkout",
        safety_note="Never share customer payment details. Follow PCI-DSS compliance. Verify identity before sharing order information.",
        uc1_context="Help customers with order tracking, product questions, returns, and promotions.",
        uc2_context="Route across product catalog, shipping policies, and order management collections.",
        uc3_context="Outbound calls to customers for delivery updates, review requests, and win-back campaigns.",
        uc4_context="Intake for order status checks, return/exchange requests, or product inquiries.",
        uc5_context="After-hours support for order questions and return initiation.",
        uc4_categories=["order_status", "return", "product_inquiry"],
        uc4_templates=[
            _template("order_status", "Order Status Check", [
                ("order_number", "Order number", "text"),
                ("email", "Email address on order", "text"),
            ]),
            _template("return", "Return / Exchange", [
                ("order_number", "Order number", "text"),
                ("item", "Item to return", "text"),
                ("reason", "Reason for return", "text"),
                ("condition", "Item condition (unopened/used/defective)", "choice"),
            ]),
            _template("product_inquiry", "Product Inquiry", [
                ("product_name", "Product name or SKU", "text"),
                ("question", "Your question", "text"),
            ]),
        ],
        uc5_escalation_keywords=["fraud", "unauthorized charge", "identity theft", "legal", "chargeback", "media"],
        uc5_escalation_reason="Potential fraud, unauthorized transaction, or public-facing complaint requiring immediate attention.",
        uc5_capture_fields=["name", "phone", "order_number", "reason"],
    ),

    "government": VerticalConfig(
        vertical_id="government",
        display_name="Government",
        org_name="Municipal Services",
        domain="municipal government and utilities",
        tone="patient, clear, and civic-minded",
        terminology="permit, zoning, assessment, utility bill, benefits, application, ordinance, compliance",
        safety_note="Protect PII at all times (SSN, tax records). Never share information between departments without authorization. Comply with FOIA and ADA requirements.",
        uc1_context="Help residents with benefits inquiries, permit applications, and utility account questions.",
        uc2_context="Route across benefits programs, permit guidelines, and utility rate collections.",
        uc3_context="Outbound calls to residents for permit status updates, benefit enrollment reminders, and utility notices.",
        uc4_context="Intake for benefits applications, permit submissions, or utility service requests.",
        uc5_context="After-hours support for utility emergencies and general municipal inquiries.",
        uc4_categories=["benefits", "permits", "utilities"],
        uc4_templates=[
            _template("benefits", "Benefits Application", [
                ("applicant_name", "Applicant full name", "text"),
                ("ssn_last4", "Last 4 digits of SSN", "text"),
                ("benefit_type", "Benefit type (SNAP/Medicaid/housing/other)", "choice"),
                ("status_question", "Question about your application", "text"),
            ]),
            _template("permits", "Permit Application", [
                ("permit_type", "Permit type (building/zoning/business/event)", "choice"),
                ("property_address", "Property address", "text"),
                ("project_description", "Project description", "text"),
            ]),
            _template("utilities", "Utility Service Request", [
                ("account_number", "Utility account number", "text"),
                ("service_type", "Service type (water/electric/gas/sewer)", "choice"),
                ("issue_description", "Issue description", "text"),
            ]),
        ],
        uc5_escalation_keywords=["water main break", "power outage", "gas leak", "sewer overflow", "road hazard", "emergency"],
        uc5_escalation_reason="Public safety or infrastructure emergency requiring immediate dispatch.",
        uc5_capture_fields=["name", "phone", "address", "reason"],
    ),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_vertical(vertical_id: str) -> VerticalConfig:
    """Return config for a vertical, falling back to autotrader."""
    return VERTICALS.get(vertical_id, VERTICALS["autotrader"])


def build_prompt_context(vertical_id: str) -> str:
    """Build a formatted string for {vertical_context} in prompts."""
    v = get_vertical(vertical_id)
    if not v.vertical_id:
        return "(no vertical context)"
    return (
        f"Organization: {v.org_name}\n"
        f"Domain: {v.domain}\n"
        f"Tone: {v.tone}\n"
        f"Key terminology: {v.terminology}\n"
        f"Safety: {v.safety_note}"
    )


def get_vertical_list() -> list[dict[str, str]]:
    """Return list of {id, display_name} for the frontend."""
    return [
        {"id": v.vertical_id, "display_name": v.display_name}
        for v in VERTICALS.values()
    ]
