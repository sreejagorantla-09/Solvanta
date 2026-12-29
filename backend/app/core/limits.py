"""Bound request bursts per client address within one API process."""
from collections import OrderedDict, deque
from math import ceil
from time import monotonic


class RequestWindow:
    def __init__(self, limit=300, capacity=4096):
        self.limit = limit
        self.capacity = capacity
        self.clients = OrderedDict()

    def retry_after(self, address: str) -> int:
        # Called synchronously from the ASGI event loop, before any await.
        now = monotonic()
        hits = self.clients.pop(address, None)
        if hits is None:
            if len(self.clients) >= self.capacity:
                self.clients.popitem(last=False)
            hits = deque()
        self.clients[address] = hits
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= self.limit:
            return ceil(hits[0] + 60 - now)
        hits.append(now)
        return 0
