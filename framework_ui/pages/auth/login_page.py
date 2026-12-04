"""LoginPage — login actions. The selectors live in login_locators.py.

OmniOps' /login page offers BOTH a native email/password form and a
"Sign in with Microsoft" button (confirmed 2026-08-28) -- see
login_locators.py's docstring. LOGIN_METHOD (shared/config/settings.py,
.env) picks which one login() uses; defaults to "microsoft" since that's
the credentials currently in .env (a Microsoft account, no MFA on it).
"""
from __future__ import annotations

from framework_ui.base.base_page import BasePage
from framework_ui.pages.auth import login_locators as loc
from shared.config.settings import LOGIN_METHOD
from shared.utils.parsing import parse_wait_seconds


class LoginPage(BasePage):
    PATH = "/login"

    def login(self, email, password, method=None):
        method = method or LOGIN_METHOD
        if method == "native":
            return self._login_native(email, password)
        if method == "microsoft":
            return self._login_microsoft(email, password)
        raise ValueError(f"LOGIN_METHOD must be 'native' or 'microsoft', got {method!r}")

    # ---- the login screen itself (OF-591 / SEC-22): one attempt at a time, and what the screen shows about it ----
    def open_form(self):
        self.goto()
        self.page.wait_for_selector(loc.EMAIL_INPUT)
        return self

    def attempt(self, email, password):
        """Types the credentials, presses the login button and returns the HTTP status the login endpoint answered."""
        self.page.fill(loc.EMAIL_INPUT, email)
        self.page.fill(loc.PASSWORD_INPUT, password)
        with self.page.expect_response(lambda reply: reply.request.method == "POST" and "/api/ExternalUserAuth/login" in reply.url) as answer:
            self.page.click(loc.SUBMIT_BUTTON)
        return answer.value.status

    def rate_limit_message(self):
        """The 429 warning element (it must be visible), or None when the screen does not show it."""
        warning = self.page.get_by_text(loc.RATE_LIMIT_MESSAGE_START)
        return warning.first if warning.count() and warning.first.is_visible() else None

    def card_text(self):
        """Everything the login card shows, one line per element -- put in the failure message when an expectation about the screen is not met."""
        return " | ".join(line for line in self.page.locator(loc.LOGIN_CARD).inner_text().splitlines() if line.strip())

    def wrong_credentials_message(self):
        """Text of the normal wrong-credentials message, or None when it is not shown."""
        message = self.page.locator(loc.FIELD_ERROR)
        return message.first.inner_text().strip() if message.count() and message.first.is_visible() else None

    def submit_text(self):
        return self.page.locator(loc.SUBMIT_BUTTON).inner_text().strip()

    def countdown_seconds(self):
        """Seconds left on the 'Wait Ns' button, or None when the button shows its normal text."""
        return parse_wait_seconds(self.submit_text())

    def disabled_controls(self):
        """{'email': bool, 'password': bool, 'submit': bool, 'microsoft': bool} -- True = disabled."""
        return {"email": self.page.locator(loc.EMAIL_INPUT).first.is_disabled(),
                "password": self.page.locator(loc.PASSWORD_INPUT).first.is_disabled(),
                "submit": self.page.locator(loc.SUBMIT_BUTTON).first.is_disabled(),
                "microsoft": self.page.locator(loc.MS_SIGNIN_BUTTON).first.is_disabled()}

    def wait_blocked(self, timeout_s=10):
        """After a 429 the screen needs about a second to lock (the button reads 'Wait 0s' with the form still enabled): waits until the login button is disabled and counting."""
        blocked = r"""() => { const button = document.querySelector("button[type='submit']"); return button.disabled && /^\s*Wait\s+[1-9]\d*\s*s\s*$/i.test(button.innerText); }"""
        self.page.wait_for_function(blocked, timeout=timeout_s * 1000)

    def wait_countdown_end(self, timeout_s=75):
        countdown_over = r"""() => !/^\s*Wait\s+\d+\s*s\s*$/i.test(document.querySelector("button[type='submit']").innerText)"""
        self.page.wait_for_function(countdown_over, timeout=timeout_s * 1000)

    def _login_native(self, email, password):
        self.goto()
        self.page.fill(loc.EMAIL_INPUT, email)
        self.page.fill(loc.PASSWORD_INPUT, password)
        self.page.click(loc.SUBMIT_BUTTON)
        self.wait_loaded()
        return self

    def _login_microsoft(self, email, password):
        """The "Sign in with Microsoft" button opens the identity platform
        in a POPUP window (confirmed 2026-08-28), not a same-page redirect
        -- MSAL's default popup flow. The opener page (self.page) picks up
        the auth result once the popup completes/closes itself."""
        self.goto()
        with self.page.context.expect_page() as popup_info:
            self.page.click(loc.MS_SIGNIN_BUTTON)
        popup = popup_info.value
        popup.wait_for_load_state()

        popup.fill(loc.MS_EMAIL_INPUT, email)
        popup.click(loc.MS_NEXT_BUTTON)

        popup.fill(loc.MS_PASSWORD_INPUT, password)
        popup.click(loc.MS_SIGNIN_SUBMIT)

        # "Stay signed in?" only shows up sometimes -- don't fail if it doesn't.
        try:
            popup.locator(loc.MS_STAY_SIGNED_IN_NO).wait_for(timeout=5000)
            popup.click(loc.MS_STAY_SIGNED_IN_NO)
        except Exception:
            pass

        # MSAL's popup flow closes the popup itself once auth completes.
        # Don't fail if it stays open -- fall through to wait_loaded() on
        # the main page either way, since that's what proves login worked.
        try:
            popup.wait_for_event("close", timeout=15000)
        except Exception:
            pass

        self.wait_loaded()
        return self
