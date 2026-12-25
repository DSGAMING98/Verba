"""Explicit owned slots with dynamically scoped exclusive/shared loans."""
from .runtime import RuntimeFault

class OwnedSlot:
    def __init__(self, value):
        self.value = value
        self.moved = False
        self.readers = 0
        self.writer = False
    def check(self, token):
        if self.moved: raise RuntimeFault('Ownership already moved', token, 'OwnershipError')
    def move(self, token):
        self.check(token)
        if self.readers or self.writer: raise RuntimeFault('Cannot move borrowed value', token, 'OwnershipError')
        self.moved = True
        value, self.value = self.value, None
        return OwnedSlot(value)
    def acquire(self, mutable, token):
        self.check(token)
        if self.writer or (mutable and self.readers): raise RuntimeFault('Conflicting borrow', token, 'OwnershipError')
        if mutable: self.writer = True
        else: self.readers += 1
    def release(self, mutable):
        if mutable: self.writer = False
        else: self.readers -= 1
