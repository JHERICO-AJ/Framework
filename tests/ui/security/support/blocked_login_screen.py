"""BlockedLoginScreen -- the login screen after the 11 attempts (OF-591 / SEC-22, cases 2252-2253)."""


class BlockedLoginScreen:
    """The login screen after the 11 attempts: the page, the email used, the status each attempt got and whether the 429 warning showed up too early."""
    def __init__(self, login, email, statuses, warning_before_last):
        self.login = login
        self.email = email
        self.statuses = statuses
        self.warning_before_last = warning_before_last
