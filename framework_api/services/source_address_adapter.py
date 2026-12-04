"""SourceAddressAdapter -- makes every connection of a requests session leave from one local address (OF-591 / SEC-22, case 2256)."""
from requests.adapters import HTTPAdapter


class SourceAddressAdapter(HTTPAdapter):
    """Makes every connection leave from one local address (the IPv4 of one network adapter): with two active networks it chooses the network, so the server sees that network's public IP."""
    def __init__(self, local_address):
        self.local_address = local_address
        super().__init__()

    def init_poolmanager(self, *args, **kwargs):
        kwargs["source_address"] = (self.local_address, 0)
        super().init_poolmanager(*args, **kwargs)
