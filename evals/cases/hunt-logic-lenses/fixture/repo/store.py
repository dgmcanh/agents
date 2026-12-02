"""In-memory stand-in for the database. Each call reads or writes the current row; lock() serialises callers on one key."""
import threading
from collections import defaultdict


class Store:
    def __init__(self):
        self._rows = defaultdict(dict)
        self._locks = defaultdict(threading.Lock)

    def lock(self, key: str):
        return self._locks[key]

    def payment(self, pid): return self._rows["payment"][pid]
    def save_payment(self, p): self._rows["payment"][p.id] = p
    def add_allocation(self, pid, iid, amount): self._rows["allocation"][(pid, iid)] = amount
    def contract(self, cid): return self._rows["contract"][cid]
    def periods(self, cid): return [p for p in self._rows["period"].values() if p.contract_id == cid]
    def save_period(self, p): self._rows["period"][(p.contract_id, p.start)] = p
    def document(self, did): return self._rows["document"][did]
    def save_document(self, d): self._rows["document"][d.id] = d


store = Store()
