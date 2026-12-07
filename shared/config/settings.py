"""
settings.py — CENTRAL CONFIGURATION for the framework.

Everything that used to be duplicated and scattered around (URLs, ports,
intervals, tolerances) now lives here. If something changes per environment,
only ONE place needs to change.
The rest of the files do `from shared.config.settings import ...`.
"""

import os

from shared.config.credentials import _load_dotenv

_load_dotenv()

# project root (to resolve file paths without depending on the cwd)
# project root. settings.py lives in shared/config/, so we go up 2 levels.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _env_bool(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# --- OmniOps (API) ----------------------------------------------------------
BASE_URL = os.environ.get("BASE_URL", "http://localhost:5173")

# "microsoft" (SSO, default -- matches the credentials currently in .env) or
# "native" (OmniOps' own email/password form, still present on /login).
LOGIN_METHOD = os.environ.get("LOGIN_METHOD", "microsoft")

# Default timeout (seconds) for every HTTP call made against OmniOps.
HTTP_TIMEOUT_S = float(os.environ.get("HTTP_TIMEOUT_S", 10))
# --- Rate limiting tests (OF-591 / SEC-22) ------------------------------------
# The bursts are opt-in (RATE_LIMIT_TESTS=1): an exhausted limit blocks every user behind the tester's public IP for up to 60 s.
RATE_LIMIT_TESTS = _env_bool("RATE_LIMIT_TESTS", False)
# Quiet time before a burst against an endpoint (the ticket asks for 2 minutes without traffic to it). Fixed 1-minute window.
RATE_LIMIT_QUIET_S = float(os.environ.get("RATE_LIMIT_QUIET_S", 120))
RATE_LIMIT_WINDOW_S = float(os.environ.get("RATE_LIMIT_WINDOW_S", 60))     # how long a limit stays exhausted (Retry-After is always 60)
RATE_LIMIT_BURST_WORKERS = int(os.environ.get("RATE_LIMIT_BURST_WORKERS", 10))
# Wait 15 minutes for the account lock (SEC-20) to expire -- off by default, the run would idle for a quarter of an hour.
RATE_LIMIT_WAIT_ACCOUNT_LOCK = _env_bool("RATE_LIMIT_WAIT_ACCOUNT_LOCK", False)
# Azure container log of the QA app, READ-ONLY (see shared/utils/azure_log_reader.py): a person signs in to Microsoft in a browser window, nothing is stored.
AZURE_LOG_READ = _env_bool("AZURE_LOG_READ", False)
AZURE_TENANT_ID = os.environ.get("AZURE_TENANT_ID", "")           # the company domain or tenant id used in the sign-in
AZURE_SCM_HOST = os.environ.get("AZURE_SCM_HOST", "")             # optional; by default worked out from BASE_URL
# Public IP of THIS machine, only to compare it with the ip= of the log (no lookup service is called: the tester sets it by hand).
TESTER_PUBLIC_IP = os.environ.get("TESTER_PUBLIC_IP", "")
# API key of the inbound-email endpoint (header x-api-key) of QA, given by the developers. SECRET: .env only, never printed, logged or committed.
INBOUND_EMAIL_API_KEY = os.environ.get("INBOUND_EMAIL_API_KEY", "")
# Local IPv4 of two network adapters of THIS machine that reach the internet through different public IPs (e.g. Wi-Fi and the phone's hotspot over Bluetooth): `ipconfig`.
# Backend started on this machine in Development (OF-583 cases 2286/2287); empty = those cases are skipped
LOCAL_BACKEND_URL = os.environ.get("LOCAL_BACKEND_URL", "")
NETWORK_A_LOCAL_IP = os.environ.get("NETWORK_A_LOCAL_IP", "")
NETWORK_B_LOCAL_IP = os.environ.get("NETWORK_B_LOCAL_IP", "")
# --- Source review of the backend/frontend (OF-591 / SEC-22: AC3 and the developer's tests) -- READ-ONLY on GitHub, through the GitHub CLI (`gh`) the tester is signed in with.
BACKEND_REPO = os.environ.get("BACKEND_REPO", "")                 # "<owner>/<repository>" of the application code
BACKEND_REF = os.environ.get("BACKEND_REF", "")                   # commit or branch to review (SEC-22: the commit of PR #813)
# Run the developer's own test projects (clone of BACKEND_REF into DEV_TESTS_DIR, `dotnet test` and the frontend test). Opt-in: it executes the repository's code on this machine.
DEV_TESTS = _env_bool("DEV_TESTS", False)
DEV_TESTS_DIR = os.environ.get("DEV_TESTS_DIR", os.path.join(ROOT, "reports", "dev_tests"))
DEV_TESTS_TIMEOUT_S = float(os.environ.get("DEV_TESTS_TIMEOUT_S", 1500))

SITE_ID = "10000000-0000-0000-0000-000000000001"
SUMMARY_PATH = f"/api/monitoring/summary/{SITE_ID}"
ALARMS_PATH = "/api/events/alarms/filtered"
ALARMS_UI_PATH = "/alarms"      # alarms table view in the frontend

# plausible physical power range (for the smoke test)
POWER_MIN_KW = -50000
POWER_MAX_KW = 50000

# --- Simulator (Modbus) -----------------------------------------------------
SIM_HOST = "127.0.0.1"
SIM_PORT = 5020         # port that the edge and the oracle READ (with the proxy, it's the proxy)
SIM_UNIT = 1
PCS_W_REGS = [(17014, 17015), (17114, 17115), (17214, 17215)]  # power W per PCS (Model 103)

# --- Injection proxy (to trigger alarms) ------------------------------------
# The proxy listens on SIM_HOST:SIM_PORT (5020, where the edge already points) and
# forwards to the REAL simulator, which runs on SIM_REAL_PORT (5021). On every
# read it applies whatever is in INJECT_STATE_FILE (written by alarms/inject.py).
SIM_REAL_HOST = "127.0.0.1"
SIM_REAL_PORT = 5021
INJECT_STATE_FILE = os.path.join(ROOT, "inject_state.json")

# --- Fractal simulators (per-BOLIVIA-site Modbus TCP, for cross-layer power
# checks -- shared/datasource/fractal_modbus_source.py). {site_name: (port,
# unit_id)}. Ports come from launch_sites.py's own startup log each run
# (auto-assigned, confirmed stable across restarts as of 2026-08-28); unit_ids
# come from each site's fractal-*.local.yaml (modbus_unit_id).
FRACTAL_SITE_MODBUS = {
    "BOLIVIA":   (5020, 9),
    "BOLIVIA 1": (5021, 7),
    "BOLIVIA 2": (5022, 8),
    "BOLIVIA 3": (5023, 10),
    "BOLIVIA 4": (5024, 11),
    "BOLIVIA 5": (5025, 12),
}

# --- Fractal alarm injection proxy (shared/domain/fractal_register_injection.py
# + tools/fractal_sim_proxy.py) -------------------------------------------
# Same pattern as the EPC proxy above, per site: the proxy claims the port
# in FRACTAL_SITE_MODBUS (the one edge/OmniOps already expects for that
# site), and forwards to the REAL simulator, which the user launches on a
# DIFFERENT port (passed explicitly with --real-port when starting
# tools/fractal_sim_proxy.py) -- e.g. real simulator moved to 6024, proxy
# claims 5024 in its place. One override-state JSON file per site (site
# name -> BOLIVIA/BOLIVIA_1/etc, spaces replaced with '_').
FRACTAL_INJECT_STATE_DIR = os.path.join(ROOT, "fractal_inject_state")

# --- DB (read-only cross-layer checks) ---------------------------------------
# All None if unset -- tests/conftest.py's db_conn fixture SKIPS (not fails)
# when any of these is missing, same pattern as require_omniops.
DB_HOST = os.environ.get("DB_HOST")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME")
DB_USER = os.environ.get("DB_USER")
DB_PASSWORD = os.environ.get("DB_PASSWORD")

# --- Quotation DB (read-only cross-layer checks, MySQL) ---------------------
# All None if unset -- tests/conftest.py's quotation_db_conn fixture SKIPS
# (not fails) when any of these is missing, same pattern as db_conn above.
QUOTATION_DB_HOST = os.environ.get("QUOTATION_DB_HOST")
QUOTATION_DB_PORT = os.environ.get("QUOTATION_DB_PORT", "3306")
QUOTATION_DB_NAME = os.environ.get("QUOTATION_DB_NAME")
QUOTATION_DB_USER = os.environ.get("QUOTATION_DB_USER")
QUOTATION_DB_PASSWORD = os.environ.get("QUOTATION_DB_PASSWORD")

# --- Quotation OEM tests ------------------------------------------------------
# The OEM is an external contact that decides from the link of an email. Every quotation that reaches its turn sends one REAL email to this
# address, so it must be the QA test mailbox and never a real OEM (the QoS document warns that only the QA environment exists).
OEM_TEST_EMAIL = os.environ.get("OEM_TEST_EMAIL", "")   # required for the OEM tests: set it in .env
OEM_TEST_NAME = os.environ.get("OEM_TEST_NAME", "QA Test OEM")
# Address the OmniOps notification emails are sent from (required by the notification tests).
NOTIFICATION_SENDER_EMAIL = os.environ.get("NOTIFICATION_SENDER_EMAIL", "").lower()

# --- Launcher (bring up sim + proxy + edge in order) ------------------------
# Path to the simulator/edge repo (omniops-bess-edge). By default it looks for it
# as a sibling folder of this project; override with SIM_REPO_DIR in .env if
# it's somewhere else on your machine.
SIM_REPO_DIR = os.environ.get(
    "SIM_REPO_DIR", os.path.abspath(os.path.join(ROOT, "..", "omniops-bess-edge")))
SIM_SCRIPT = os.path.join(SIM_REPO_DIR, "simulator", "bess_modbus_simulator.py")
EDGE_SCRIPT = os.path.join(SIM_REPO_DIR, "edge", "main.py")
EDGE_CONFIG = os.path.join(SIM_REPO_DIR, "data", "generated_configs",
                           f"site_snapshot_config_{SITE_ID}.yaml")
SIM_TICK_S = 5          # how often (seconds) the simulator sends data
# Python interpreter used to run the EDGE (has its own deps: pyyaml, dotenv, azure SDK).
# Machine-specific: set EDGE_PYTHON in .env. No hardcoded machine path here -- if unset,
# this is empty and the caller (tools/start_alarms_stack.py) falls back to sys.executable.
EDGE_PYTHON = os.environ.get("EDGE_PYTHON", "")

# --- Tolerances for the CALC layer (sim vs API) -----------------------------
TOL_ABS_KW = 50.0
TOL_REL = 0.02

# Confirmed via network capture 2026-09-16: the real frontend always sends
# this as the 'ClientTimeZone' query param on analytics endpoints (e.g.
# GET /api/events/analytics/hourly-distribution) -- the BACKEND uses it to
# convert UTC timestamps to local bucket boundaries/labels. Every browser in
# this project's test environment is in America/La_Paz (UTC-4, confirmed
# live via getTimezoneOffset()=240) -- calling one of these endpoints
# without this parameter is a genuinely different request than what the
# real UI ever sends, not an equivalent shortcut.
CLIENT_TIMEZONE = "America/La_Paz"

# --- Live monitoring (timings) ----------------------------------------------
OMNIOPS_EVERY_S = 6     # how often we ask OmniOps. Lower = more responsive but
                        # risks a 429 error. 6 is safe.
SIM_EVERY_S = 1         # anchor resolution. With a persistent Modbus connection
                        # (modbus_source) reading every 1s is almost free.
BUFFER_S = 30           # simulator history. The anchor only looks back ~1-2s,
                        # so 30 is plenty (used to be 90).

# --- Time anchoring (TWO thresholds, deliberately different) ---------------
# Beyond this, the comparison is NOT reliable -> DISCARDED.
RELIABLE_GAP_S = 1.0
# In watch_compare_anchored: it tries to anchor up to this gap (between this and
# RELIABLE_GAP_S it records it but the reporter marks it discarded). In
# watch_three_layers the cutoff is directly RELIABLE_GAP_S.
MAX_ANCHOR_GAP_S = 1.5

# --- SCREEN layer (UI / Playwright) -----------------------------------------
UI_TOL_KW = 0.6         # margin for the screen's rounding to 1 decimal
HEADLESS = _env_bool("HEADLESS", False)  # True = hidden browser (starts lighter/
                        # faster); False = visible window (for demos). This is
                        # the one that most changes startup speed. Override with
                        # HEADLESS=true in .env (e.g. for CI).

# Visual evidence: take a screenshot of the dashboard when a FAILURE appears.
# Only fires when ENTERING a failure (one capture per episode), so it doesn't
# affect speed under normal conditions (everything PASSing).
CAPTURE_FAILURES = _env_bool("CAPTURE_FAILURES", True)
CAPTURES_DIR = "reports/captures"

# Playwright trace (step-by-step replay: screenshots, DOM snapshots, network,
# console -- viewable with `playwright show-trace <file>.zip`, same UI as
# Playwright Test's trace viewer). Same "only on failure" principle as
# CAPTURE_FAILURES -- see tests/conftest.py's _trace_per_test fixture.
CAPTURE_TRACES = _env_bool("CAPTURE_TRACES", True)
TRACES_DIR = "reports/traces"

# Alternative command (used by tools/sim_launcher.py, which brings up sim+edge
# together via launch_site.py). For injection use the launcher (tools/start_alarms_stack).
SIM_LAUNCH_SCRIPT = os.environ.get("SIM_LAUNCH_SCRIPT", os.path.join("utils", "launch_site.py"))   # relative to SIM_REPO_DIR
SIM_LAUNCH_CMD = ["py", SIM_LAUNCH_SCRIPT, "{site}", "{port}", "{tick}"]
