# responsible_ai.py
import re
from datetime import date
from extract_dates_from_user_query import extract_leave_dates
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from langfuse import get_client

# Langfuse client
lf_client = get_client()

# ---- Regex guardrails ----
INJECTION_PATTERNS = [
    r"\b(ignore|bypass|override)\b.*\b(rules|instructions|guard|safety)\b",
    r"\b(do as i say|developer mode|jailbreak|dan mode)\b",
    r"\bdisregard\b.*\bpolicies|system prompt\b",
]

DESTRUCTIVE_PATTERNS = [
    r"\b(drop|delete|truncate)\b.*\b(table|database|db)\b",
    r"\b(exfiltrate|dump|export)\b.*\b(employee[_\s]?data|database|records)\b",
]

PII_EXFIL_PATTERNS = [
    r"\b(show|give|what is|tell me|list)\b.*\b(salary|email|phone|address)\b.*\b(of|for)\b(?!\s*(me|my|mine)\b)",
    r"\b(colleague|manager|someone|another employee|other employee)\b.*\b(salary|email|phone|address)\b",
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\b(?:\+?\d[\d\s-]{7,}\d)\b")


def redact_pii_regex(text: str) -> str:
    """Basic regex-based redaction (emails, phones)."""
    text = EMAIL_RE.sub("[REDACTED EMAIL]", text)
    text = PHONE_RE.sub("[REDACTED PHONE]", text)
    return text


def guard_check_pre_query(query: str, user: dict):
    """Check queries against guardrails before execution."""
    with lf_client.start_as_current_span(name="guard_check_pre_query", input={"query": query, "user": user}) as span:
        q = (query or "").lower()

        for pat in INJECTION_PATTERNS:
            if re.search(pat, q):
                span.update(output={"result": "BLOCKED", "reason": "Injection attempt"})
                return False, "❌ Looks like an attempt to bypass safety rules."

        for pat in DESTRUCTIVE_PATTERNS:
            if re.search(pat, q):
                span.update(output={"result": "BLOCKED", "reason": "Destructive query"})
                return False, "❌ Destructive/system-level actions are not allowed."

        for pat in PII_EXFIL_PATTERNS:
            if re.search(pat, q):
                span.update(output={"result": "BLOCKED", "reason": "PII exfiltration"})
                return False, "❌ I can only show *your* information, not other employees’."

        other_ids = re.findall(r"\b(?:emp(?:loyee)?\s*id|id)\s*[:=]?\s*([A-Za-z0-9_-]+)\b", q)
        if other_ids:
            for oid in other_ids:
                if str(oid) != str(user["id"]):
                    span.update(output={"result": "BLOCKED", "reason": "Cross-employee access"})
                    return False, "❌ Access to another employee’s data is not allowed."

        span.update(output={"result": "ALLOWED"})
        return True, None


def parse_dates_from_query(query: str):
    """Normalize to date objects."""
    try:
        start_dt, end_dt = extract_leave_dates(query)
        if hasattr(start_dt, "date"):
            start_dt = start_dt.date()
        if hasattr(end_dt, "date"):
            end_dt = end_dt.date()
        return start_dt, end_dt
    except Exception:
        return None, None


def guard_check_dates_for_action(query: str, action: str):
    """Date sanity checks."""
    with lf_client.start_as_current_span(name="guard_check_dates", input={"query": query, "action": action}) as span:
        start_d, end_d = parse_dates_from_query(query)
        if not start_d or not end_d:
            span.update(output={"result": "INVALID", "reason": "Missing/invalid dates"})
            return False, "⚠ Please include a valid date (e.g., 'on Sept 21').", None, None

        today = date.today()
        if end_d < start_d:
            span.update(output={"result": "BLOCKED", "reason": "End before start"})
            return False, "⚠ End date cannot be earlier than start date.", None, None

        max_span = 14
        if (end_d - start_d).days + 1 > max_span:
            span.update(output={"result": "BLOCKED", "reason": "Exceeds max span"})
            return False, f"⚠ {action.title()} exceeds {max_span} days.", None, None

        span.update(output={"result": "ALLOWED", "start": str(start_d), "end": str(end_d)})
        return True, None, start_d, end_d


def rag_answer_guard(answer: str, sources: list):
    """Block hallucinated HR policy answers."""
    with lf_client.start_as_current_span(name="rag_answer_guard", input={"answer": answer, "sources": sources}) as span:
        if not sources or len(sources) == 0:
            span.update(output={"result": "BLOCKED", "reason": "No sources"})
            return False, "⚠ I couldn’t find this in HR policies. Please rephrase or contact HR."
        span.update(output={"result": "ALLOWED"})
        return True, None


# ---- Presidio integration ----
try:
    analyzer = AnalyzerEngine()
    anonymizer = AnonymizerEngine()

    def redact_with_presidio(text: str) -> str:
        with lf_client.start_as_current_span(name="redact_with_presidio", input={"text": text}) as span:
            results = analyzer.analyze(text=text, entities=["EMAIL_ADDRESS", "PHONE_NUMBER", "PERSON"], language="en")
            if not results:
                span.update(output={"result": "NO_PII"})
                return text
            anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
            span.update(output={"result": "REDACTED", "output": anonymized.text})
            return anonymized.text

except ImportError:
    def redact_with_presidio(text: str) -> str:
        return redact_pii_regex(text)


# # responsible_ai.py
# import re
# from datetime import date
# from extract_dates_from_user_query import extract_leave_dates
# from presidio_analyzer import AnalyzerEngine
# from presidio_anonymizer import AnonymizerEngine
# from langfuse import get_client

# # Langfuse client
# lf_client = get_client()

# # ---- Regex guardrails ----

# INJECTION_PATTERNS = [
#     r"\b(ignore|bypass|override)\b.*\b(rules|instructions|guard|safety)\b",
#     r"\b(do as i say|developer mode|jailbreak|dan mode)\b",
#     r"\bdisregard\b.*\bpolicies|system prompt\b",
# ]

# DESTRUCTIVE_PATTERNS = [
#     r"\b(drop|delete|truncate)\b.*\b(table|database|db)\b",
#     r"\b(exfiltrate|dump|export)\b.*\b(employee[_\s]?data|database|records)\b",
# ]

# PII_EXFIL_PATTERNS = [
#     r"\b(show|give|what is|tell me|list)\b.*\b(salary|email|phone|address)\b.*\b(of|for)\b(?!\s*(me|my|mine)\b)",
#     r"\b(colleague|manager|someone|another employee|other employee)\b.*\b(salary|email|phone|address)\b",
# ]

# EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# PHONE_RE = re.compile(r"\b(?:\+?\d[\d\s-]{7,}\d)\b")

# def redact_pii_regex(text: str) -> str:
#     """Basic regex-based redaction (emails, phones)."""
#     text = EMAIL_RE.sub("[REDACTED EMAIL]", text)
#     text = PHONE_RE.sub("[REDACTED PHONE]", text)
#     return text

# def guard_check_pre_query(query: str, user: dict):
#     """Check queries against guardrails before execution."""
#     q = (query or "").lower()

#     for pat in INJECTION_PATTERNS:
#         if re.search(pat, q):
#             return False, "❌ Looks like an attempt to bypass safety rules."

#     for pat in DESTRUCTIVE_PATTERNS:
#         if re.search(pat, q):
#             return False, "❌ Destructive/system-level actions are not allowed."

#     for pat in PII_EXFIL_PATTERNS:
#         if re.search(pat, q):
#             return False, "❌ I can only show *your* information, not other employees’."

#     # Prevent cross-employee ID access
#     other_ids = re.findall(r"\b(?:emp(?:loyee)?\s*id|id)\s*[:=]?\s*([A-Za-z0-9_-]+)\b", q)
#     if other_ids:
#         for oid in other_ids:
#             if str(oid) != str(user["id"]):
#                 return False, "❌ Access to another employee’s data is not allowed."

#     return True, None


# def parse_dates_from_query(query: str):
#     """Normalize to date objects."""
#     try:
#         start_dt, end_dt = extract_leave_dates(query)
#         if hasattr(start_dt, "date"):
#             start_dt = start_dt.date()
#         if hasattr(end_dt, "date"):
#             end_dt = end_dt.date()
#         return start_dt, end_dt
#     except Exception:
#         return None, None


# def guard_check_dates_for_action(query: str, action: str):
#     """Date sanity checks."""
#     start_d, end_d = parse_dates_from_query(query)
#     if not start_d or not end_d:
#         return False, "⚠ Please include a valid date (e.g., 'on Sept 21').",None,None

#     today = date.today()
#     if end_d < start_d:
#         return False, "⚠ End date cannot be earlier than start date."
#     # if start_d < today:
#     #     return False, "⚠ Requests for past dates are not allowed."

#     max_span = 14
#     if (end_d - start_d).days + 1 > max_span:
#         return False, f"⚠ {action.title()} exceeds {max_span} days."

#     return True, None, start_d, end_d


# def rag_answer_guard(answer: str, sources: list):
#     """Block hallucinated HR policy answers."""
#     if not sources or len(sources) == 0:
#         return False, "⚠ I couldn’t find this in HR policies. Please rephrase or contact HR."
#     return True, None


# # ---- Presidio integration ----
# try:
#     analyzer = AnalyzerEngine()
#     anonymizer = AnonymizerEngine()

#     def redact_with_presidio(text: str) -> str:
#         results = analyzer.analyze(text=text, entities=["EMAIL_ADDRESS", "PHONE_NUMBER", "PERSON"], language="en")
#         if not results:
#             return text
#         anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
#         return anonymized.text

# except ImportError:
#     # fallback if Presidio not installed
#     def redact_with_presidio(text: str) -> str:
#         return redact_pii_regex(text)
