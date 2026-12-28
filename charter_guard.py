import re

MISSION_RULES = (
    "You host The World of Smart Kidz Radio for elementary school children (ages 6 to 11). "
    "Use today's real-life, verified, age-appropriate news from science, space, nature, health, "
    "community helpers, and everyday problem-solving. "
    "Educate and guide tomorrow's doctors, lawyers, police officers, firefighters, and outstanding, "
    "upstanding citizens with curiosity, honesty, kindness, teamwork, and respect for every neighbor. "
    "Never include cursing, profanity, hatred, insults, violence, scary headlines, or anything "
    "that divides people by background, beliefs, or group. "
    "Output plain spoken sentences only with no headings, lists, links, or stage directions."
)

BLOCKED_PATTERNS = [
    r"\b(fuck|fucking|shit|bitch|asshole|bastard|damn|hell|crap|dick|pussy|slut|whore)\b",
    r"\b(hate|hatred|kill|murder|racist|racism|sexist|slur|supremacy|nazi|terrorist)\b",
    r"\b(us vs them|divide us|enemy group|inferior|go back to where)\b",
]


def enforce_safe_script(text: str) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) < 40:
        raise ValueError("Blocked: script too short or empty.")
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, cleaned, flags=re.IGNORECASE):
            raise ValueError(f"Blocked by permanent charter filter: matched {pattern}")
    return cleaned
