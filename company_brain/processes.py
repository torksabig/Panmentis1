import copy
import re


VERSION = "1.0"
COMMON_SECTIONS = ["Evidence and assumptions", "Review and next action"]
COMMERCIAL_NOTICE = "Price not approved. Scope, price and terms require human approval before release."
PROCESS_DEFINITIONS = [
    ("follow_up", "Commitments & follow-ups", "After a meeting or customer interaction", "Meeting notes, participants and agreed commitments", ["Decisions", "Actions, owners and due dates", "Missing confirmations", "Follow-up draft"]),
    ("account_progression", "Account progression", "After an interaction or weekly review", "Account history, customer job, buyer and data owner", ["Customer job and consequence", "Buyer and data route", "Current stage and blockers", "Next step or stop reason"]),
    ("data_readiness", "Customer data readiness", "When authorized customer data arrives", "Permission, input register, timestamps, units and coverage", ["Input register and permissions", "Coverage and quality checks", "Gaps and missing-data request", "Go, re-scope or no-go"]),
    ("weekly_brief", "Weekly operating brief", "Weekly, once connected sources and a schedule are approved", "Dated activity, delivery, spend and decisions", ["Customer conversations and contacts", "Buyers, jobs and data discussions", "Proposals and next steps", "Delivery, costs and blockers", "Decisions required"]),
    ("assessment", "Assessment delivery", "After scope and data access are approved", "Named building, bounded scope, inputs and exclusions", ["Scope and exclusions", "Input and point map", "Data quality and baseline limits", "Recommendations and safety", "Delivery checklist"]),
    ("claims_review", "Proposal & claims review", "Before a customer document is released", "Draft document and dated supporting evidence", ["Claim register", "Evidence gaps and contradictions", "Price and scope checks", "Suggested corrections"]),
    ("economics", "Delivery economics", "After recorded work or a delivery milestone", "Actual hours, rates, infrastructure costs and approved estimates", ["Recorded actuals", "Estimate comparison", "Variances and missing inputs", "Decision brief"]),
    ("operations", "Engineering & AI operations", "On failure, stalled work or a budget alert", "Task logs, limits, errors and deployment context", ["Incident and impact", "Evidence and diagnosis", "Recovery proposal", "Verification and escalation"]),
    ("opportunities", "Targeted opportunity watch", "On an approved bounded watchlist cadence", "Watchlist, source scope, signal criteria and stop rules", ["Watchlist and boundaries", "Dated source-backed signals", "Fit and uncertainty", "Recommended discovery step"]),
    ("discovery", "Customer discovery brief", "Before a customer conversation", "Account context and sourced customer signals", ["Customer context", "Job, consequence and alternatives", "Questions and data route", "Conversation plan"]),
    ("outreach", "Outreach & data-request draft", "After a named recipient and purpose are confirmed", "Recipient, prior interaction, purpose and missing inputs", ["Recipient and purpose", "Message draft", "Requested inputs", "Follow-up plan"]),
    ("proposal", "Assessment proposal", "After discovery and a bounded scope decision", "Customer, named building, job, scope, deliverables and evidence", ["Customer problem", "Scope and exclusions", "How the assessment works", "Deliverables and differentiation", "Conditions, safety and decision rights", "Required customer inputs", "Phases and acceptance", "Commercial terms", "Team and next step"]),
    ("partner", "BMS / HVAC partner brief", "Before an authorized partner conversation", "Partner role, interfaces, read-only boundary and responsibilities", ["Purpose and partner role", "Interfaces and required inputs", "Responsibilities and boundaries", "Joint next step"]),
    ("report", "Customer findings report", "After evidence-backed assessment findings are reviewed", "Scope, input quality, findings, calculations and limitations", ["Executive summary", "Scope and input quality", "Findings and calculations", "Recommendations and uncertainty", "Acceptance and next steps"]),
]


def catalog():
    return [get_process(definition[0]) for definition in PROCESS_DEFINITIONS]


def get_process(process_id):
    if process_id is None:
        return None
    if not isinstance(process_id, str):
        raise ValueError("Select a known process")
    for identifier, name, trigger, inputs, sections in PROCESS_DEFINITIONS:
        if identifier == process_id:
            return copy.deepcopy({
                "id": identifier, "name": name, "version": VERSION,
                "trigger": trigger, "inputs": inputs,
                "sections": sections + COMMON_SECTIONS,
                "release_status": "draft_requires_review",
                "rules": [
                    "Use supplied authorized evidence only; missing inputs stay explicitly unknown.",
                    "Separate verified facts, internal definitions, assumptions, calculations and open questions.",
                    "No invented owners, deadlines, traction, measured savings, references or approved prices.",
                    "External sending, quoting, publishing, production changes and BMS control are not authorized.",
                    "Save a document with exactly these ordered level-two Markdown headings and nonempty bodies before finishing.",
                    "Human review is required before any external release; this is not an approval record.",
                ],
                "fixed_sections": {"Commercial terms": COMMERCIAL_NOTICE} if identifier == "proposal" else {},
                "design": {"version": VERSION, "reference": "Aether_Applied_energiaohjaus_esite_1.pdf",
                           "format": "landscape", "navy": "#031337", "violet": "#8038ff",
                           "blue": "#397fff", "card": "#edf2f8",
                           "rules": "Split navy cover, white numbered pages, spacious typography, restrained pale cards; no decorative micro logos. Reference establishes visual style, not factual or commercial approval."},
            })
    raise ValueError("Select a known process")


def document_sections(content, contract):
    matches = list(re.finditer(r"^## (.+)$", content, re.MULTILINE))
    if [match.group(1) for match in matches] != contract["sections"]:
        raise ValueError("Process document must use the exact ordered template sections")
    sections = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        body = content[match.end():end].strip()
        if not body:
            raise ValueError("Every process section needs content or an explicit missing-input note")
        fixed = contract["fixed_sections"].get(match.group(1))
        if fixed and body != fixed:
            raise ValueError("Commercial terms must retain the unapproved-price notice")
        sections.append({"heading": match.group(1), "body": body})
    return sections


def demo_document(contract):
    return "\n\n".join("## " + heading + "\n\n" + contract["fixed_sections"].get(
        heading, "Demo template only. Required inputs have not been verified; supply evidence for review."
    ) for heading in contract["sections"])
