"""Helpers of the rate-limit tests (OF-591 / SEC-22): invented emails, request bodies and the leak check. No test and no fixture lives here."""
import re
import time
from datetime import datetime, timezone

from shared.domain import rate_limit_catalog as catalog

WRONG_PASSWORD = "not-the-password"
IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
POLICY_NAMES = (catalog.POLICY_LOGIN_EMAIL, catalog.POLICY_MICROSOFT, catalog.POLICY_DATA_INTAKE, catalog.POLICY_INBOUND_EMAIL)
WINDOW_STILL_OPEN_S = 50       # a case that needs the limit to still be exhausted must run within this time after its burst


def security_entries(lines):
    """The security-log entries (category OmniOps.Security, event 2810) found in the captured log lines. The .NET console logger writes the header
    ('warn: OmniOps.Security[2810]') and the message on the NEXT line, so each entry is returned as those two lines joined."""
    marker = f"{catalog.LOG_CATEGORY}[{catalog.LOG_EVENT_ID}]"
    entries = []
    for index, line in enumerate(lines):
        if marker in line:
            following = lines[index + 1].strip() if index + 1 < len(lines) and marker not in lines[index + 1] else ""
            entries.append(f"{line.strip()} {following}".strip())
    return entries


def entry_time(entry):
    """The UTC time written at the start of a log entry ('2026-12-04T14:54:55.1079567Z warn: ...'), or None."""
    found = re.match(r"(\d{4}-\d\d-\d\dT[\d:.]+)Z", entry)
    return datetime.fromisoformat(found.group(1)).replace(tzinfo=timezone.utc) if found else None


def burst_entries(burst, policy=None):
    """The security entries written DURING the burst (the log stream replays older history when it connects, so entries outside the burst's window are ignored),
    optionally only those of one policy."""
    window = burst.server_window()
    entries = security_entries(burst.log_lines)
    if window:
        entries = [entry for entry in entries if entry_time(entry) and window[0] <= entry_time(entry) <= window[1]]
    if policy:
        entries = [entry for entry in entries if re.search(rf"policy={re.escape(policy)}(\s|$)", entry)]
    return entries


def leaks_in_log_entry(entry):
    """What a log entry must NOT contain: an email, a password, a token or a query string. The route (e.g. /api/RefreshToken/refresh) is legitimate and is only checked for a query string."""
    findings = []
    path = re.search(r"path=(\S+)", entry)
    if path and "?" in path.group(1):
        findings.append("a query string in the path")
    rest = re.sub(r"path=\S+", "", entry)
    if "@" in rest:
        findings.append("an email address")
    if re.search(r"password|token|bearer|secret", rest, re.IGNORECASE):
        findings.append("a password or token")
    return findings


def invented_email(tag):
    """A fresh address that cannot exist (@example.invalid is reserved): `rate-limit-<tag>-<millis>@example.invalid`."""
    return f"rate-limit-{tag}-{int(time.time() * 1000)}@example.invalid"


def login_body(email, password=WRONG_PASSWORD):
    return {"email": email, "password": password}


def seconds_since(burst_result):
    return time.monotonic() - burst_result.finished_at


def leaks_in_response(response, secrets=()):
    """What a 429 must NOT expose: an email, an IP address, a policy name, a stack trace or any secret in `secrets`. Returns the list of findings (empty = clean)."""
    text = response.body_text + " " + " ".join(f"{name}: {value}" for name, value in response.headers.items() if name != "date")
    findings = []
    if "@" in text:
        findings.append("an email address")
    if IPV4.search(response.body_text):
        findings.append("an IP address in the body")
    findings += [f"the policy name '{name}'" for name in POLICY_NAMES if name in text.lower()]
    if re.search(r"exception|stack ?trace|\bat [\w.]+\(", text, re.IGNORECASE):
        findings.append("an error trace")
    findings += [f"the secret '{secret}'" for secret in secrets if secret and secret in text]
    return findings


def valid_email(message_id):
    return {"schemaVersion": 1, "messageId": message_id, "subject": "QA SEC-22 case 2255", "from": "qa-test@example.com",
            "receivedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fields": {"woSnapshot": {"woTitle": "QA SEC-22 case 2255"}}, "extraction": {"formDetected": True}}


def drafts_of(conn, message_id):
    with conn.cursor() as cursor:
        cursor.execute('SELECT "Id", "EstadoCotizacion" FROM quotation."Quotation" WHERE "CorreoId" = %s', (message_id,))
        return cursor.fetchall()


def missing_security_headers(response, referrer_policy=None):
    """Security headers of OF-583 that `response` does not carry with the exact value (HSTS included, Server must be absent). Returns the findings (empty = correct)."""
    from shared.domain import security_headers_catalog as headers
    expected = dict(headers.SECURITY_HEADERS)
    if referrer_policy:
        expected["referrer-policy"] = referrer_policy
    findings = [f"{name}: expected {value!r}, got {response.headers.get(name)!r}" for name, value in expected.items() if response.headers.get(name) != value]
    if response.headers.get(headers.HSTS_HEADER) != headers.HSTS_VALUE:
        findings.append(f"{headers.HSTS_HEADER}: expected {headers.HSTS_VALUE!r}, got {response.headers.get(headers.HSTS_HEADER)!r}")
    if headers.SERVER_HEADER in response.headers:
        findings.append(f"server header present: {response.headers[headers.SERVER_HEADER]!r}")
    return findings
