"""Custom algorithms over Python-managed backing storage."""
class Array:
    def __init__(self):
        self._data = [None] * 4
        self._size = 0
    def __len__(self): return self._size
    def append(self, value):
        if self._size == len(self._data):
            new = [None] * (2 * self._size)
            for i in range(self._size): new[i] = self._data[i]
            self._data = new
        self._data[self._size] = value
        self._size += 1
    def _check(self, i):
        if type(i) is not int or not 0 <= i < self._size: raise IndexError(i)
    def __getitem__(self, i):
        self._check(i)
        return self._data[i]
    def __setitem__(self, i, value):
        self._check(i)
        self._data[i] = value
    def pop(self):
        if not self._size: raise IndexError('empty array')
        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None
        return value
    def __iter__(self):
        for i in range(self._size): yield self._data[i]

class Stack:
    def __init__(self): self._items = Array()
    def __len__(self): return len(self._items)
    def push(self, value): self._items.append(value)
    def pop(self): return self._items.pop()
    def peek(self): return self._items[len(self)-1]

class HashTable:
    """String-keyed separate chaining, deterministic FNV-1a, insertion order."""
    def __init__(self):
        self._buckets = [Array() for _ in range(8)]
        self._entries = Array()
    @staticmethod
    def hash(key):
        if not isinstance(key, str): raise TypeError('key must be text')
        h = 2166136261
        for byte in key.encode('utf-8'):
            h = ((h ^ byte) * 16777619) & 0xffffffff
        return h
    def __len__(self): return len(self._entries)
    def _bucket(self, key): return self._buckets[self.hash(key) % len(self._buckets)]
    def __setitem__(self, key, value):
        bucket = self._bucket(key)
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return
        entry = [key, value]
        bucket.append(entry)
        self._entries.append(entry)
        if len(self)*4 > len(self._buckets)*3:
            self._buckets = [Array() for _ in range(len(self._buckets)*2)]
            for entry in self._entries: self._bucket(entry[0]).append(entry)
    def __getitem__(self, key):
        for entry in self._bucket(key):
            if entry[0] == key: return entry[1]
        raise KeyError(key)
    def __iter__(self):
        for entry in self._entries: yield entry[0]
