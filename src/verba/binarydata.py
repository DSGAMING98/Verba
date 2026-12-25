"""Bounded binary buffers and capability pointers; never host addresses."""
from .runtime import RuntimeFault
class Buffer:
    def __init__(self,n,t):
        if type(n) is not int or not 0<=n<=1048576: raise RuntimeFault('Invalid buffer size',t)
        self.data=bytearray(n); self.freed=False
    def check(self,t):
        if self.freed: raise RuntimeFault('Buffer freed',t)
    def __str__(self): return 'buffer freed' if self.freed else self.data.hex()
class Pointer:
    def __init__(self,b,offset,t):
        if not isinstance(b,Buffer): raise RuntimeFault('Expected buffer',t)
        b.check(t)
        if type(offset) is not int or not 0<=offset<=len(b.data): raise RuntimeFault('Invalid pointer offset',t)
        self.buffer=b; self.offset=offset
    def access(self,width,t):
        self.buffer.check(t)
        if type(width) is not int or width not in (1,2,4,8) or self.offset+width>len(self.buffer.data): raise RuntimeFault('Invalid binary access',t)
        return self.buffer.data
    def read(self,width,t): return int.from_bytes(self.access(width,t)[self.offset:self.offset+width],'little')
    def write(self,value,width,t):
        data=self.access(width,t)
        if type(value) is not int or not 0<=value<1<<(8*width): raise RuntimeFault('Invalid unsigned value',t)
        data[self.offset:self.offset+width]=value.to_bytes(width,'little')
    def __str__(self): return f'pointer offset {self.offset}'

class PackedLayout:
    """Explicit packed unsigned fields, independent of host ABI."""
    def __init__(self, widths, token):
        if not widths or any(type(w) is not int or w not in (1,2,4,8) for w in widths):
            raise RuntimeFault('Invalid packed field widths', token)
        self.widths=tuple(widths); self.size=sum(widths)
        if self.size>1048576: raise RuntimeFault('Packed layout too large',token)
    def pack(self, values, token):
        if len(values)!=len(self.widths): raise RuntimeFault('Packed field count mismatch',token)
        b=Buffer(self.size,token); offset=0
        for v,w in zip(values,self.widths):
            Pointer(b,offset,token).write(v,w,token); offset+=w
        return b
    def unpack(self,b,token):
        if not isinstance(b,Buffer): raise RuntimeFault('Expected buffer',token)
        b.check(token)
        if len(b.data)!=self.size: raise RuntimeFault('Packed size mismatch',token)
        result=[]; offset=0
        for w in self.widths:
            result.append(Pointer(b,offset,token).read(w,token)); offset+=w
        return result
