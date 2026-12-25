"""Explicit-export source modules with per-interpreter caching."""
from pathlib import Path
from .runtime import RuntimeFault

class Module:
    def __init__(self, name, environment, exports):
        self.name, self.environment, self.exports = name, environment, frozenset(exports)
    def member(self, name, token, owner=None):
        if name not in self.exports: raise RuntimeFault('Module member is not exported: '+name, token)
        return self.environment.get(name, token)
    def __str__(self): return '<module '+self.name+'>'

class ModuleLoader:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True) if root is not None else None
        if self.root is not None and not self.root.is_dir(): raise ValueError('Module root must be a directory')
        self.cache, self.active = {}, set()
    def load(self, name, engine, token):
        from .parser import parse
        from .runtime import Environment
        from .lexer import SyntaxFault
        if self.root is None: raise RuntimeFault('Module imports disabled', token)
        try:
            p=Path(name)
            if p.is_absolute() or '..' in p.parts or p.suffix!='.vrb': raise ValueError('Invalid module path')
            p=(self.root/p).resolve(strict=True)
            if not p.is_relative_to(self.root) or not p.is_file(): raise ValueError('Invalid module path')
            if p in self.active: raise ValueError('Circular module import')
            if p in self.cache: return self.cache[p]
            if len(self.cache)+len(self.active)>=128 or len(self.active)>=32: raise ValueError('Module limit exceeded')
            with p.open('rb') as f: data=f.read(262145)
            if len(data)>262144: raise ValueError('Module source limit exceeded')
            tree=parse(data.decode('utf-8'))
        except (OSError, ValueError, SyntaxFault) as exc: raise RuntimeFault('Import failed: '+str(exc),token) from None
        local=Environment(); exports=set(); old=engine.environment
        self.active.add(p); engine.environment=local
        try:
            for node in tree.children:
                if node.kind=='export':
                    engine.tick(node)
                    if node.value in exports: raise RuntimeFault('Duplicate export',node.token)
                    exports.add(node.value)
                else: engine.execute(node)
            for key in exports: local.get(key,token)
            module=Module(name,local,exports); self.cache[p]=module; return module
        finally:
            engine.environment=old; self.active.remove(p)
