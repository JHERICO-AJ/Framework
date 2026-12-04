"""AzureLogUnavailable -- raised when the Azure container log cannot be read (see azure_log_reader.py)."""


class AzureLogUnavailable(Exception):
    """The log cannot be read (not enabled, library missing, sign-in not completed, the stream refused or did not start)."""


def scm_host_of(base_url):
    """'https://app-hash.centralus-01.azurewebsites.net' -> 'app-hash.scm.centralus-01.azurewebsites.net' (the Kudu site of the same app)."""
    host = urlparse(base_url).hostname or ""
    first, _, rest = host.partition(".")
    return f"{first}.scm.{rest}" if rest.endswith("azurewebsites.net") else ""
