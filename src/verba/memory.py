"""Interpreter-local weak allocation ledger; physical GC is host managed."""
import gc
import weakref
from .runtime import storage_kind

class AllocationLedger:
    def __init__(self):
        self.entries = weakref.WeakValueDictionary()
        self.total = 0
    def track(self, value):
        if storage_kind(value) != 'value':
            key = id(value)
            if key not in self.entries:
                try:
                    self.entries[key] = value
                except TypeError:
                    return value
                self.total += 1
        return value
    def collect(self):
        before = len(self.entries)
        gc.collect()
        return max(0, before - len(self.entries))
    @property
    def live(self):
        return len(self.entries)
