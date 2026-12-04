"""OF-591 / SEC-22 -- an inbound email rejected with 429 creates no quotation draft; resent after the window it creates exactly one (Qase case 2255).

Needs INBOUND_EMAIL_API_KEY (header x-api-key) and the read-only QA database (db_conn). The limit of the endpoint (120 per minute per IP) is exhausted with requests without credentials, then a VALID email (unique
messageId) is sent: 429 expected and no quotation.Quotation row with that CorreoId may exist. The endpoint answers 201 {messageId, alreadyReceived, quotationId} and remembers each
messageId: after the window the SAME email answers 201 with alreadyReceived=false and a quotationId, and exactly ONE Draft row exists; sending it once more answers
alreadyReceived=true with the SAME quotationId and still one row. A burst that does not reach the limit (a window restart split it) is repeated once with a new messageId.
Leaves ONE draft titled "QA SEC-22 case 2255" in QA per run: nothing here can remove it.
"""
import time
import uuid

import pytest

from shared.config.settings import INBOUND_EMAIL_API_KEY, RATE_LIMIT_WINDOW_S
from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import drafts_of, valid_email

pytestmark = [pytest.mark.api, pytest.mark.rate_limit]


@pytest.fixture(scope="module")
def rejected_then_resent(rate_limit_probe, quiet_window, run_burst, db_conn):
    if not INBOUND_EMAIL_API_KEY:
        pytest.skip("set INBOUND_EMAIL_API_KEY in .env (asked to the developers)")
    headers = {"x-api-key": INBOUND_EMAIL_API_KEY, "Content-Type": "application/json"}
    for _ in range(2):
        message_id = f"qa-sec22-2255-{uuid.uuid4().hex[:12]}"
        run_burst("inbound-email", catalog.INBOUND_EMAIL, catalog.INBOUND_EMAIL_PER_IP + 5, lambda index: {"json_body": {}}, capture_log=False)
        rejected = rate_limit_probe.send(catalog.INBOUND_EMAIL, json_body=valid_email(message_id), headers=headers)
        if rejected.status_code == 429:
            break
    drafts_after_rejection = drafts_of(db_conn, message_id)
    time.sleep(RATE_LIMIT_WINDOW_S + 5)
    resent = rate_limit_probe.send(catalog.INBOUND_EMAIL, json_body=valid_email(message_id), headers=headers)
    resent_again = rate_limit_probe.send(catalog.INBOUND_EMAIL, json_body=valid_email(message_id), headers=headers)
    quiet_window.mark("inbound-email")
    drafts_after_resend = drafts_of(db_conn, message_id)
    return rejected, resent, resent_again, drafts_after_rejection, drafts_after_resend


def test_c2255_the_email_rejected_with_429_answers_429_and_stores_nothing(rejected_then_resent):
    rejected, resent, _, drafts_after_rejection, _ = rejected_then_resent
    assert rejected.status_code == 429, f"the valid email answered {rejected.status_code} instead of 429 (limit not exhausted twice in a row)"
    assert rejected.retry_after == catalog.RETRY_AFTER_SECONDS
    assert not drafts_after_rejection, f"the rejected email left a draft: {drafts_after_rejection}"
    assert resent.body_json and resent.body_json.get("alreadyReceived") is False, f"the 429 email was remembered by the endpoint: {resent.body_text[:200]!r}"


def test_c2255_resent_after_the_window_it_answers_201_and_creates_exactly_one_draft(rejected_then_resent):
    _, resent, resent_again, _, drafts_after_resend = rejected_then_resent
    assert resent.status_code == 201, f"the resent email answered {resent.status_code}: {resent.body_text[:200]!r}"
    first, second = resent.body_json, resent_again.body_json
    assert first.get("quotationId"), f"no quotationId in {resent.body_text[:200]!r}"
    assert second.get("alreadyReceived") is True and second.get("quotationId") == first["quotationId"], f"second send: {resent_again.body_text[:200]!r}"
    assert len(drafts_after_resend) == 1 and drafts_after_resend[0][1] == "Draft", f"expected exactly one Draft row, found {drafts_after_resend}"
