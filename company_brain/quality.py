import hashlib
import json
import re
from pathlib import Path

from company_brain.processes import document_sections


STANDARD_PATH = Path(__file__).resolve().parent.parent / "docs/quality-gate/standard.v1.json"
CHECKER_VERSION = "1.0"


def fingerprint(value):
    if not isinstance(value, str):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_standard():
    return json.loads(STANDARD_PATH.read_text(encoding="utf-8"))


def artifact_fingerprint(artifact):
    return fingerprint({key: artifact[key] for key in ("title", "content", "provenance")})


def review_document(artifact, contract, standard, manual=None):
    manual = manual or {}
    content = artifact["content"]
    findings = []

    def finding(rule, severity, location, message, correction):
        findings.append({"rule_id": rule, "severity": severity, "location": location,
                         "message": message, "correction": correction})

    if json.loads(artifact["provenance"]).get("mode") == "demo":
        finding("QG-001", "blocker", "Provenance", "Demonstration output is not a real customer proposal.", "Create an evidence-backed proposal task; demo output cannot be approved.")
    try:
        sections = document_sections(content, contract)
    except ValueError as error:
        sections = []
        finding("QG-002", "blocker", "Document", str(error), "Restore the frozen template's headings and commercial notice.")
    if contract["sections"] != standard["sections"]:
        finding("QG-002", "blocker", "Template", "Template differs from the frozen quality standard.", "Use a compatible versioned standard.")
    for section in sections:
        if re.search(r"\b(unknown|missing|not supplied|not provided|unverified|TBD|TODO|demo(?:nstration)?)\b", section["body"], re.I):
            finding("QG-001", "blocker", section["heading"], "Unresolved information or demonstration content remains.", "Supply authorized facts or explicitly resolve the dependency in a new draft.")
    for field in ("Customer", "Building or bounded question", "Internal reviewer"):
        match = re.search(r"^" + re.escape(field) + r":[ \t]*(\S[^\n]*)$", content, re.M)
        if not match or re.search(r"\b(unknown|TBD|TODO|missing|not supplied)\b", match.group(1), re.I):
            finding("QG-001", "blocker", field, "Required labelled proposal fact is missing.", "Add '" + field + ": <confirmed value>' using authorized input.")
    risk_patterns = [
        ("QG-003", r"\bpilots? (?:are |is )?(?:underway|running|live)\b", "Pilot status requires dated owner confirmation."),
        ("QG-005", r"\b(?:saves?|savings?|reduc\w*|improv\w*|comfort)\b[^\n.]{0,100}\d+(?:[.,]\d+)?\s*%", "Quantified performance claims require primary evidence and full comparison context."),
        ("QG-005", r"\b(?:production.ready|beats MPC|guaranteed savings|guarantees?\b[^\n.]{0,60}(?:savings|comfort))", "Production-readiness or guarantee language is not approved."),
        ("QG-006", r"\b(?:we will|we provide|includes?)\b[^\n.]{0,70}\b(?:setpoint changes|autonomous control|BMS write access|permanent connection)\b", "Possible commitment outside the read-only assessment scope."),
    ]
    for rule, pattern, message in risk_patterns:
        match = re.search(pattern, content, re.I)
        if match:
            finding(rule, "blocker", "Text: " + match.group(0), message, "Remove the claim or use a separately approved evidence/scope standard; manual attestation cannot override this flag.")
    if re.search(r"(?:€|\$|\bEUR\b|\bUSD\b)\s*\d|\d[\d., ]*\s*(?:€|\bEUR\b|\bUSD\b)", content, re.I):
        finding("QG-004", "blocker", "Commercial figures", "No numeric price/rate is approved; arithmetic and tax validation are not implemented.", "Remove numeric commercial figures from this unpriced scope brief. A priced offer needs an approved pricing standard.")
    finding("QG-004", "warning", "Commercial terms", "This is an unpriced, non-binding scope brief, not an approved commercial offer.", "Agree pricing separately before making any priced commitment.")
    for check, rule, label in (("evidence", "QG-003", "Evidence, contradictions and confidentiality"),
                               ("layout", "QG-007", "Rendered layout")):
        if not manual.get(check):
            finding(rule, "incomplete", label, "Human review has not been recorded.", "Inspect the exact draft and record reviewer identity and review notes.")
    if not manual.get("unpriced_scope"):
        finding("QG-004", "incomplete", "Document type", "Unpriced, non-binding scope-brief intent has not been confirmed.", "Confirm this document type; do not use it as a priced offer.")
    severities = {item["severity"] for item in findings}
    status = "blocked" if "blocker" in severities else "incomplete" if "incomplete" in severities else "ready_for_human_review"
    report = {"checker_version": CHECKER_VERSION, "artifact_hash": artifact_fingerprint(artifact),
              "standard_version": standard["version"], "standard_hash": fingerprint(standard),
              "status": status, "findings": findings, "manual_review": manual,
              "limitations": "Conservative text checks, not exhaustive fact verification. Evidence and rendered-layout checks are human attestations. No inference or external action is performed."}
    report["report_hash"] = fingerprint(report)
    return report
