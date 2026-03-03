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
