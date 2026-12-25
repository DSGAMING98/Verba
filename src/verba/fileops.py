"""Opt-in workspace files, bounded text streams and JSON serialization."""
import json
from pathlib import Path
from .structures import Array, HashTable
from .runtime import RuntimeFault
LIMIT=1048576

def array(items):
    a=Array()
    for x in items: a.append(x)
    return a

def encode(x,depth=0):
    if depth>64: raise ValueError('Serialization depth exceeded')
    if x is None or type(x) in (str,int,float,bool): return x
    if isinstance(x,Array): return [encode(v,depth+1) for v in x]
    if isinstance(x,HashTable): return {k:encode(x[k],depth+1) for k in x}
    raise ValueError('Unsupported JSON value')

def decode(x,depth=0):
    if depth>64: raise ValueError('Serialization depth exceeded')
    if isinstance(x,list): return array(decode(v,depth+1) for v in x)
    if isinstance(x,dict):
        a=HashTable()
        for k,v in x.items(): a[k]=decode(v,depth+1)
        return a
    return x

class FileEngine:
    def __init__(self,root=None):
        self.root=Path(root).resolve(strict=True) if root is not None else None
        if self.root is not None and not self.root.is_dir(): raise ValueError('Workspace must be a directory')
    def path(self,name):
        if self.root is None: raise ValueError('File access disabled')
        p=Path(name)
        if p.is_absolute() or '..' in p.parts: raise ValueError('Path outside workspace')
        p=(self.root/p).resolve()
        if not p.is_relative_to(self.root): raise ValueError('Path outside workspace')
        return p
    def op(self,name,args,token):
        try:
            if type(name) is not str or not isinstance(args,Array): raise ValueError('Expected operation and list')
            a=list(args)
            if name=='jsonencode' and len(a)==1:
                s=json.dumps(encode(a[0]),ensure_ascii=False,allow_nan=False)
                if len(s.encode('utf-8'))>LIMIT: raise ValueError('JSON limit exceeded')
                return s
            if name=='jsondecode' and len(a)==1 and type(a[0]) is str:
                if len(a[0].encode('utf-8'))>LIMIT: raise ValueError('JSON limit exceeded')
                def invalid(v): raise ValueError('Nonfinite JSON number')
                return decode(json.loads(a[0],parse_constant=invalid))
            if name not in ('read','write','append','exists','mkdir','listdir','readlines'): raise ValueError('Unknown operation or invalid arguments')
            if len(a)!=(2 if name in ('write','append') else 1) or any(type(x) is not str for x in a): raise ValueError('Expected text arguments')
            p=self.path(a[0])
            if name=='exists': return p.exists()
            if name=='mkdir': p.mkdir(); return True
            if name=='listdir':
                names=[]
                for x in p.iterdir():
                    if len(names)>=4096: raise ValueError('Directory entry limit exceeded')
                    names.append(x.name)
                return array(sorted(names))
            if name in ('read','readlines'):
                if not p.is_file(): raise ValueError('Expected regular file')
                with p.open('rb') as f: data=f.read(LIMIT+1)
                if len(data)>LIMIT: raise ValueError('File limit exceeded')
                s=data.decode('utf-8'); return s if name=='read' else array(s.splitlines())
            data=a[1].encode('utf-8')
            if p.exists() and not p.is_file(): raise ValueError('Expected regular file')
            if len(data)+(p.stat().st_size if name=='append' and p.exists() else 0)>LIMIT: raise ValueError('File limit exceeded')
            with p.open('ab' if name=='append' else 'wb') as f: f.write(data)
            return len(data)
        except (OSError,ValueError,TypeError,RecursionError,OverflowError) as e:
            raise RuntimeFault(str(e),token,'FileError') from None
