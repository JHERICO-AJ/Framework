"""parsing.py — shared pure parsing/format helpers used across layers."""
from __future__ import annotations

import datetime
import re


def parse_first_number(text):
    """'SoC range: 49.1-49.1%' / '2.486,5 kW' / '2486.5' -> 49.1 / 2486.5 /
    2486.5 (the first number found, or None). Unit-agnostic -- use this
    directly for anything that isn't specifically kW (percentages, volts,
    amps, ...); parse_kw is a thin, descriptively-named wrapper for the
    kW case."""
    if not text:
        return None
    m = re.search(r"-?\d[\d,]*\.?\d*", text.replace(",", ""))
    return float(m.group()) if m else None


def parse_kw(text):
    """'2.486,5 kW' / '2486.5' -> 2486.5 (or None)."""
    return parse_first_number(text)


def parse_api_datetime(text):
    """'2026-08-18 13:29:15' (UTC) -> UTC-aware datetime (or None)."""
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return datetime.datetime.strptime(text, fmt).replace(
                tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
    return None


def parse_value_and_source(text):
    """'25.0°C (On-site)' -> (25.0, "On-site"); '50% (API)' -> (50.0, "API");
    '—' (no numeric value at all) -> (None, None). Generic across any
    metric that pairs a numeric reading with a trailing "(Source)" flag --
    used by Environmental Monitoring's Ambient Temp/Humidity (Jira story OF-151),
    and reusable anywhere else the same "(On-site)"/"(API)" convention shows up."""
    if not text:
        return None, None
    source_match = re.search(r"\(([^)]+)\)\s*$", text)
    source = source_match.group(1) if source_match else None
    return parse_first_number(text), source


def parse_json_or_none(text):
    """'{"status":429}' -> {'status': 429}; an empty or non-JSON body -> None."""
    import json
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def parse_wait_seconds(text):
    """'Wait 47s' -> 47; text that is not a countdown ('Sign in') -> None."""
    found = re.fullmatch(r"\s*Wait\s+(\d+)\s*s\s*", text or "", re.IGNORECASE)
    return int(found.group(1)) if found else None


def extreme_raw_value(dir_, type_):
    """Extreme raw value to inject depending on direction and type (crosses the
    threshold with any reasonable scale factor). For a negative int16 we use
    two's complement.
    """
    if dir_ == "high":
        return 60000 if type_ == "uint16" else 30000
    # low
    if type_ == "uint16":
        return 0
    return (-30000) & 0xFFFF        # very negative int16, in 16 bits


def parse_iso_datetime(iso_text):
    if not iso_text:
        return None
    try:
        iso_text = iso_text.replace("Z", "+00:00")
        iso_text = re.sub(r"(\.\d{6})\d+", r"\1", iso_text)
        return datetime.datetime.fromisoformat(iso_text)
    except Exception:
        return None


def parse_csharp_int_defaults(source):
    """C# auto-properties with an integer default -> {name: value}: 'public int LoginPerIpPerMinute { get; set; } = 30;' gives {'LoginPerIpPerMinute': 30}."""
    found = re.findall(r"public\s+int\s+(\w+)\s*\{\s*get;\s*set;\s*\}\s*=\s*([\d_]+)\s*;", source or "")
    return {name: int(digits.replace("_", "")) for name, digits in found}


def parse_dotnet_test_summary(text):
    """dotnet test summary -> {'failed', 'passed', 'skipped', 'total'}; None when there is none. Reads both the one-line form
    ('Failed: 0, Passed: 21, Skipped: 0, Total: 21') and the block form ('Total tests: 31' / '     Passed: 31' / '     Failed: 1' / '     Skipped: 2')."""
    text = text or ""
    line = re.search(r"Failed:\s*(\d+),\s*Passed:\s*(\d+),\s*Skipped:\s*(\d+),\s*Total:\s*(\d+)", text)
    if line:
        return dict(zip(("failed", "passed", "skipped", "total"), map(int, line.groups())))
    total = re.search(r"^\s*Total tests:\s*(\d+)", text, re.MULTILINE)
    if not total:
        return None
    count = lambda word: int(found.group(1)) if (found := re.search(rf"^\s+{word}:\s*(\d+)", text, re.MULTILINE)) else 0
    return {"failed": count("Failed"), "passed": count("Passed"), "skipped": count("Skipped"), "total": int(total.group(1))}


def parse_vitest_summary(text):
    """'Tests  1 failed | 6 passed (7)' (vitest) -> {'failed': 1, 'passed': 6, 'total': 7}; None when there is no summary."""
    line = re.search(r"^\s*Tests\s+(.*?)\((\d+)\)", text or "", re.MULTILINE)
    if not line:
        return None
    count = lambda word: int(found.group(1)) if (found := re.search(rf"(\d+)\s+{word}", line.group(1))) else 0
    return {"failed": count("failed"), "passed": count("passed"), "total": int(line.group(2))}
