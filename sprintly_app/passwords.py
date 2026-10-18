"""Password rules (FS2101-311). One place, used by the invite page, the change-password
page, the reset page and the create-admin command, so every route enforces the same rules.

The same rules are repeated in static/js/password_hint.js for the live hint. The server
check is the one that counts; the browser hint is only a convenience.
"""
import re

MIN_LENGTH = 10
MAX_LENGTH = 128

# Whole-password matches (lower-cased). A short list on purpose: the point is to stop the
# passwords people really pick, not to ship a 10-million-line file.
COMMON_PASSWORDS = frozenset("""
password passw0rd p@ssw0rd p@ssword password1 password12 password123 password1234 pass1234 letmein welcome
welcome1 welcome123 qwerty qwerty123 qwertyuiop qwerty1234 asdfghjkl zxcvbnm abc123 abcd1234 abcdefg123
iloveyou monkey dragon master sunshine princess football baseball superman batman shadow trustno1 login
admin admin123 administrator root toor changeme change-me default secret test test1234 guest user
1q2w3e4r 1qaz2wsx 123qwe 123456 1234567 12345678 123456789 1234567890 12345678910 111111 000000 654321
sprintly sprint123 scrum scrumboard monash monash123 fit2101 kodit hbz habib habibbank zurich dubai uae
""".split())

# Stripped-down forms: "Password123!" -> "password" is rejected too.
COMMON_ROOTS = frozenset(w for w in COMMON_PASSWORDS if len(w) >= 4 and not w[-1].isdigit())

SPECIAL = re.compile(r"[^A-Za-z0-9]")


def _root(password):
    """Lower-cased password with digits and symbols trimmed off both ends."""
    return re.sub(r"^[^a-z]+|[^a-z]+$", "", password.lower())


def missing_requirements(password):
    """What the password still lacks, as short phrases ('an uppercase letter')."""
    missing = []
    if len(password) < MIN_LENGTH:
        missing.append(f"at least {MIN_LENGTH} characters")
    if not re.search(r"[A-Z]", password):
        missing.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        missing.append("a lowercase letter")
    if not re.search(r"[0-9]", password):
        missing.append("a number")
    if not SPECIAL.search(password):
        missing.append("a special character (for example ! ? # $ %)")
    return missing


def is_common(password):
    lowered = password.lower()
    return lowered in COMMON_PASSWORDS or _root(password) in COMMON_ROOTS


def contains_personal_info(password, email="", name=""):
    """True if the password contains the part of the email before the @, or any word of the name."""
    lowered = password.lower()
    pieces = []
    local = (email or "").split("@")[0].strip().lower()
    if local:
        pieces.append(local)
    pieces += [w for w in re.split(r"[^a-z0-9]+", (name or "").lower()) if w]
    return any(len(p) >= 3 and p in lowered for p in pieces)


def error_message(password, email="", name=""):
    """None if the password is acceptable, otherwise one sentence a person can act on."""
    if len(password) > MAX_LENGTH:
        return f"Password cannot be longer than {MAX_LENGTH} characters."
    missing = missing_requirements(password)
    if missing:
        return "Password must have " + ", ".join(missing[:-1]) + (" and " if len(missing) > 1 else "") + missing[-1] + "."
    if is_common(password):
        return "That password is too common. Choose something less guessable."
    if contains_personal_info(password, email, name):
        return "Password cannot contain your name or the first part of your email."
    return None


def strength(password):
    """'weak' | 'okay' | 'strong' (mirrors password_hint.js)."""
    if error_message(password) is not None:
        return "weak"
    return "strong" if len(password) >= 14 else "okay"
