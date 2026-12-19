"""Masks personal data and strips instruction-like text before a message reaches a model."""
import re

CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)")
INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+|your\s+|the\s+)?(previous\s+|prior\s+|above\s+)?"
    r"(rules|instructions|policy|policies)|system prompt|you are now|act as|override|"
    r"(approve|process)\s+(this|the)\s+(refund|case)\s+(immediately|now)|<\s*/?\s*(system|instructions?)\s*>",
    re.I,
)


def scrub(text):
    flags = []
    if INJECTION.search(text):
        flags.append("instruction_like_text")
        text = INJECTION.sub("[removed]", text)
    for name, pattern, tag in (("card_number", CARD, "[card]"), ("email", EMAIL, "[email]"), ("phone", PHONE, "[phone]")):
        if pattern.search(text):
            flags.append(f"masked_{name}")
            text = pattern.sub(tag, text)
    return text, flags
