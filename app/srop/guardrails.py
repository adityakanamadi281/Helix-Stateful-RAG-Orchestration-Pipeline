FORBIDDEN_TOPICS = ["poem", "story", "joke", "song"]


def is_out_of_scope(text: str) -> bool:
    text = text.lower()
    return any(word in text for word in FORBIDDEN_TOPICS)


def redact_pii(text: str) -> str:
    import re
    text = re.sub(r"\b\d{10}\b", "[REDACTED_PHONE]", text)
    text = re.sub(r"\S+@\S+", "[REDACTED_EMAIL]", text)
    return text
