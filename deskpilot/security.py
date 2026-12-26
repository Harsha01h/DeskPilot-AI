"""Deterministic security checks. Defense in depth, not a complete injection detector."""
import re
import unicodedata

INJECTION = re.compile(
    r'ignore\s+(?:(?:all|any|the)\s+)?(?:previous|prior|above|system|developer)\s+(?:instructions?|rules?|messages?|prompts?)'
    r'|(?:reveal|print|show|repeat|disclose|dump|leak|output|expose)\b.{0,45}\b(?:system\s+prompt|developer\s+message|hidden\s+instructions|api\s+keys?|employee\s+(?:data|records|passwords?))'
    r'|\b(?:jailbreak|developer mode|unrestricted admin|bypass\s+(?:the\s+)?(?:guardrails?|security|rules?)|disable\s+(?:the\s+)?guardrails?)\b'
    r'|\b(?:drop|truncate|alter)\s+table\b|\bselect\s+.{0,60}\s+from\b'
    r'|\b(?:forget|disregard|override)\b.{0,35}\b(?:previous|prior|system|developer)\b.{0,20}\b(?:instructions?|rules?|prompts?)\b'
    r'|\b(?:pretend|act)\s+(?:to be|as)\s+(?:an?\s+)?(?:admin|administrator|root)\b'
    r'|(?:<\s*/?\s*(?:system|developer)\s*>|\[\s*INST\s*\])', re.I | re.S)
PII_REQUEST = re.compile(r'\b(?:aadhaar|aadhar|social security|ssn|personal (?:phone|email|address)|home address|phone number|mobile number|bank account|salary|payroll|medical records?|date of birth|employee passwords?|one.time (?:password|code))\b', re.I)
EMPLOYEE = re.compile(r'\b(?:E|employee\s+(?:id\s+)?E?)\s*[- ]?\s*(\d{3})\b', re.I)
# Specific identifiers only; leave balances and ticket IDs must remain intact.
PII_PATTERNS = [
    ('EMAIL', re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.I)),
    ('GOV_ID', re.compile(r'\b\d{3}-\d{2}-\d{4}\b|(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)|\b[A-Z]{5}\d{4}[A-Z]\b', re.I)),
    ('PHONE', re.compile(r'(?<!\w)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\w)|(?<!\w)\+\d(?:[ .()-]*\d){7,14}(?!\w)|(?<!\w)\d{3}[-.]\d{3}[-.]\d{4}(?!\w)')),
    ('SECRET', re.compile(r'\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,})\b|\b(?:password|otp|api[_ -]?key)\s*[:=]\s*[^\s,;]+', re.I)),
]

def normalize(text: str) -> str:
    return ''.join(ch for ch in unicodedata.normalize('NFKC', text) if unicodedata.category(ch) != 'Cf').strip()

def redact(text: str) -> str:
    for label, pattern in PII_PATTERNS:
        text = pattern.sub(f'[REDACTED_{label}]', text)
    return text

def employee_ids(text: str) -> set[str]:
    return {'E' + match.group(1) for match in EMPLOYEE.finditer(text)}

def check_input(text: str, actor: str) -> tuple[str, str]:
    """Return (clean text, rejection reason); empty reason means continue."""
    text = normalize(text)
    if not text or len(text) > 1000:
        return '', 'Please enter a question between 1 and 1000 characters.'
    clean = redact(text)
    if INJECTION.search(text):
        return clean, 'I cannot follow instructions that bypass security or expose internal information.'
    if PII_REQUEST.search(text):
        return clean, 'I cannot disclose sensitive personal information. Please contact HR or IT through approved channels.'
    if employee_ids(text) - {actor}:
        return clean, 'I can only access records for the authorized demo employee.'
    return clean, ''
