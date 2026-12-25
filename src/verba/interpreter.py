"""Direct AST execution, without host source evaluation."""
from .parser import parse
from .numerics import compute
from .textops import textop
from .fileops import FileEngine
from .timeops import TimeEngine
from .netops import NetworkEngine
from .cryptoops import CryptoEngine
from .dbops import DatabaseEngine
from .osops import OSEngine
from .modules import Module, ModuleLoader
import random
from .diagnostics import Diagnostics
from .ffi import NativeBridge
from .concurrency import Atomic, Worker, Channel
from .memory import AllocationLedger
from .ownership import OwnedSlot
from .binarydata import Buffer, Pointer, PackedLayout
from .runtime import IteratorValue, GeneratorFunction, ClassValue, ObjectValue, deep_copy, storage_kind
from itertools import islice, chain
from .structures import Stack, HashTable, Array
from .ast_nodes import Node
from .runtime import TupleValue, SetValue, RangeValue, RecordValue, EnumValue, COLLECTIONS
from .runtime import DerivedFunction, Function, CallFrame, collection_item, collection_put, snapshot
from .runtime import Environment, RuntimeFault, boolean, numeric, display, convert, binary, type_name, cast, require_type

class GenericClass:
    def __init__(self,declaration,parameters,closure):
        self.declaration,self.parameters,self.closure=declaration,parameters,closure
        self.cache={}

def specialize_class_node(node,types):
    k,v=node.kind,node.value
    if k in ('typed_let','typed_constant'):
        v=(v[0],types.get(v[1],v[1]))
    elif k in ('define','constructor','override','abstract','generic_define','generate','overload'):
        name,params,returns=v[:3]
        v=(name,tuple((n,types.get(typ,typ),specialize_class_node(d,types) if d else None,r) for n,typ,d,r in params),types.get(returns,returns),*v[3:])
    elif k=='class' and isinstance(v[1],tuple):
        v=(v[0],(v[1][0],tuple(types.get(x,x) for x in v[1][1])),*v[2:])
    elif k in ('list','map') and v is not None:
        v=types.get(v,v)
    elif k=='new' and isinstance(v,tuple):
        v=(v[0],tuple(types.get(x,x) for x in v[1]))
    return Node(k,node.token,tuple(specialize_class_node(c,types) for c in node.children),v)

class ExecutionLimit(Exception):
    """Host-side limit, deliberately not catchable by Verba programs."""

class _Break(Exception): pass
class _Continue(Exception): pass
class _Return(Exception):
    def __init__(self, value): self.value = value

class Interpreter:
    def __init__(self, input_fn=input, output_fn=print, max_steps=None, allow_native=False, allow_workers=True, file_root=None, allow_network=False, allow_os=False, executables=(), module_root=None, diagnostics=None):
        self.diagnostics=diagnostics or Diagnostics()
        self.allow_workers=allow_workers; self.workers=[]; self.lock_depth=0
        self.rng=random.Random(0)
        self.files=FileEngine(file_root)
        self.modules=ModuleLoader(module_root)
        self.clock=TimeEngine()
        self.network=NetworkEngine(allow_network)
        self.os=OSEngine(allow_os, executables)
        self.crypto=CryptoEngine()
        self.database=DatabaseEngine()
        self.allow_native=allow_native; self.native=NativeBridge()
        if max_steps is not None and (type(max_steps) is not int or max_steps <= 0):
            raise ValueError("max_steps must be a positive integer")
        self.max_steps = max_steps
        self.steps = 0
        self.memory = AllocationLedger()
        self.owned = {}
        self.loans = []
        self.unsafe_depth = 0
        self.environment = Environment()
        self.loop_depth = 0
        self.frames = Stack()
        self.active_fault = None
        self.max_call_depth = 64
        self.input_fn, self.output_fn = input_fn, output_fn
    def run(self, source):
        self.steps = 0
        self.diagnostics.reset()
        tree = parse(source)
        self.execute(tree)
    def tick(self, node):
        self.steps += 1
        self.diagnostics.tick(node)
        if self.max_steps is not None and self.steps > self.max_steps:
            raise ExecutionLimit(f"Line {node.token.line}: execution step limit exceeded ({self.max_steps})")
    def execute(self, node):
        self.tick(node)
        k, t, c = node.kind, node.token, node.children
        if k in ('program','block'):
            for child in c: self.execute(child)
        elif k=='import':
            path,name=node.value
            if name in tuple(self.environment.bindings): raise RuntimeFault('Import alias already declared',t)
            self.environment.declare(name,self.modules.load(path,self,t),'any',True,t)
        elif k=='export': raise RuntimeFault('Export requires module top level',t)
        elif k=='synchronized':
            a=self.evaluate(c[0])
            if not isinstance(a,Atomic): raise RuntimeFault('Expected atomic',t)
            with a.lock:
                self.lock_depth+=1
                try: self.execute(c[1])
                finally: self.lock_depth-=1
        elif k=='unsafe':
            self.unsafe_depth+=1
            try: self.execute(c[0])
            finally: self.unsafe_depth-=1
        elif k in ('freebuffer','writebinary'):
            if not self.unsafe_depth: raise RuntimeFault('Unsafe block required',t)
            a=self.evaluate(c[0])
            if k=='freebuffer':
                if not isinstance(a,Buffer): raise RuntimeFault('Expected buffer',t)
                a.check(t); a.freed=True; a.data.clear()
            else:
                if not isinstance(a,Pointer): raise RuntimeFault('Expected pointer',t)
                a.write(self.evaluate(c[1]),self.evaluate(c[2]),t)
        elif k=='own':
            if node.value in self.owned: raise RuntimeFault('Owned name already exists',t,'OwnershipError')
            value=self.evaluate(c[0])
            if storage_kind(value)!='value': raise RuntimeFault('Owned slots currently require scalar values',t,'OwnershipError')
            self.owned[node.value]=OwnedSlot(value)
        elif k=='move':
            source,target=node.value
            if target in self.owned: raise RuntimeFault('Owned destination already exists',t,'OwnershipError')
            self.owned[target]=self.owned_slot(source,t).move(t)
        elif k=='borrow':
            name,mutable=node.value; slot=self.owned_slot(name,t); slot.acquire(mutable,t)
            self.loans.append((slot,mutable))
            try: self.execute(c[0])
            finally: self.loans.pop(); slot.release(mutable)
        elif k=='writeloan':
            slot=self.owned_slot(node.value,t)
            if (slot,True) not in self.loans: raise RuntimeFault('Mutable loan required',t,'OwnershipError')
            value=self.evaluate(c[0])
            if storage_kind(value)!='value': raise RuntimeFault('Owned slots currently require scalar values',t,'OwnershipError')
            slot.value=value
        elif k=='generic_class':
            declaration=c[0]; name,parent,abstract,contracts,traits=declaration.value
            # Contracts are checked after specialization.
            self.environment.declare(name,GenericClass(declaration,dict(node.value),self.environment),'any',True,t)
        elif k in ('class','interface','trait'):
            fields=Array(); methods=HashTable(); names=HashTable()
            class_name,parent_name,abstract,contract_names,trait_names=node.value
            cls=ClassValue(class_name,(),methods,self.environment)
            cls.abstract=abstract or k!='class'; cls.kind=k
            signature=lambda f: (tuple((p[0],p[1],p[2] is not None,p[3]) for p in f.params),f.returns)
            def require(name,fn):
                if name in cls.contracts and signature(cls.contracts[name])!=signature(fn): raise RuntimeFault("Conflicting contract "+name,t)
                cls.contracts[name]=fn
            if parent_name:
                parent=self.resolve_class(parent_name,t)
                if not isinstance(parent,ClassValue) or parent.kind!='class': raise RuntimeFault('Parent must be a class',t)
                cls.parent=parent
                cls.interfaces.update(parent.interfaces)
                cls.required.update(parent.required); cls.contracts.update(parent.contracts)
                for name in parent.methods: methods[name]=parent.methods[name]
                cls.declaring.update(parent.declaring)
                for field in parent.fields: fields.append(field)
            for contract_name in contract_names:
                contract=self.environment.get(contract_name,t)
                if not isinstance(contract,ClassValue) or contract.kind!='interface': raise RuntimeFault('Expected interface',t)
                cls.interfaces.add(contract)
                for name,fn in contract.contracts.items(): require(name,fn)
            for trait_name in trait_names:
                trait=self.environment.get(trait_name,t)
                if not isinstance(trait,ClassValue) or trait.kind!='trait': raise RuntimeFault('Expected trait',t)
                for name,fn in trait.contracts.items(): require(name,fn)
                for name in trait.methods:
                    if name in trait.required: continue
                    if name in cls.declaring: raise RuntimeFault('Trait member conflict '+name,t)
                    methods[name]=trait.methods[name]; cls.declaring[name]=cls; cls.visibility[name]='public'
            constructors=[]; static_fields=[]
            for member in c[0].children:
                self.tick(member)
                static=False; visibility='public'; explicit=False
                while member.kind in ('static','visibility'):
                    if member.kind=='static':
                        if static: raise RuntimeFault('Duplicate static modifier',member.token)
                        static=True
                    else:
                        if explicit: raise RuntimeFault('Duplicate visibility modifier',member.token)
                        visibility=member.value; explicit=True
                    member=member.children[0]
                if k=='interface' and member.kind!='abstract': raise RuntimeFault('Interface requires abstract methods',member.token)
                if k=='trait' and (member.kind not in ('abstract','define') or static or visibility!='public'): raise RuntimeFault('Trait requires public instance methods',member.token)
                if member.kind in ('let','typed_let','constant','typed_constant'):
                    name=member.value[0] if member.kind.startswith('typed') else member.value
                    (static_fields if static else fields).append(member)
                elif member.kind in ('define','constructor','override','abstract','generic_define'):
                    name,params,returns=member.value[:3]
                    seen=set(); optional=False
                    for i,(param,typ,default,rest) in enumerate(params):
                        if param in seen or (rest and (i!=len(params)-1 or default is not None)) or (optional and default is None and not rest):
                            raise RuntimeFault('Invalid method parameters',member.token)
                        seen.add(param); optional=optional or default is not None
                    fn=Function(name,params,member.children[0] if member.children else None,self.environment,returns)
                    if member.kind=='generic_define':
                        fn.generics=dict(member.value[3])
                        if any(p[1] in fn.generics and (p[2] is not None or p[3]) for p in params): raise RuntimeFault('Generic parameters cannot be optional or variadic',member.token)
                        if any(g not in [p[1] for p in params] for g in fn.generics): raise RuntimeFault('Cannot infer unused type parameter',member.token)
                        if name in cls.contracts or name in cls.declaring: raise RuntimeFault('Generic contract methods are not supported',member.token)
                    if member.kind=='abstract':
                        if not cls.abstract or static or visibility=='private' or any(p[2] is not None for p in params): raise RuntimeFault('Invalid abstract method',member.token)
                        if k=='interface' and visibility!='public': raise RuntimeFault('Interface methods must be public',member.token)
                        cls.required[name]=fn
                        if k!='class': require(name,fn)
                    if member.kind=='constructor':
                        if explicit: raise RuntimeFault('Constructor visibility is not supported',member.token)
                        if static: raise RuntimeFault('Constructor cannot be static',member.token)
                        sig=lambda f: tuple((p[1],p[3]) for p in f.params)
                        if any(sig(f)==sig(fn) for f in constructors): raise RuntimeFault('Duplicate constructor signature',member.token)
                        constructors.append(fn); continue
                    inherited=cls.declaring.get(name)
                    if member.kind=='override':
                        if static or inherited is None or name not in tuple(methods) or inherited.visibility.get(name)=='private': raise RuntimeFault('Invalid override',member.token)
                        previous=methods[name]
                        if tuple((p[0],p[1],p[2] is not None,p[3]) for p in previous.params)!=tuple((p[0],p[1],p[2] is not None,p[3]) for p in fn.params) or previous.returns!=fn.returns: raise RuntimeFault('Override signature mismatch',member.token)
                        if not explicit: visibility=inherited.visibility[name]
                        cls.required.pop(name,None)
                        if visibility!=inherited.visibility[name]: raise RuntimeFault('Override visibility mismatch',member.token)
                    elif inherited is not None: raise RuntimeFault('Inherited member requires override',member.token)
                    elif member.kind!='abstract' and not static: cls.required.pop(name,None)
                    if static:
                        fn.closure=Environment(self.environment); fn.closure.owner=cls
                    (cls.static_methods if static else methods)[name]=fn
                else: raise RuntimeFault('Class body requires fields or methods',member.token)
                if name in tuple(names): raise RuntimeFault(f'Duplicate member {name}',member.token)
                if name in cls.declaring and member.kind!='override': raise RuntimeFault('Inherited member collision',member.token)
                names[name]=True; cls.visibility[name]=visibility; cls.declaring[name]=cls
            for name,fn in cls.contracts.items():
                if name not in tuple(methods) or name in cls.required:
                    if name in tuple(methods) and signature(methods[name])!=signature(fn): raise RuntimeFault('Contract signature mismatch '+name,t)
                    cls.required[name]=fn
                elif signature(methods[name])!=signature(fn) or cls.declaring[name].visibility.get(name)!='public':
                    raise RuntimeFault('Contract signature or visibility mismatch '+name,t)
            if cls.required and not cls.abstract: raise RuntimeFault('Unimplemented abstract methods: '+', '.join(cls.required),t)
            cls.fields=tuple(fields); cls.constructors=tuple(constructors)
            for field in static_fields:
                name,typ=field.value if field.kind.startswith('typed') else (field.value,'any')
                cls.static_fields.declare(name,self.evaluate(field.children[0]),typ,'constant' in field.kind,field.token)
            self.environment.declare(class_name,cls,'class',True,t)
        elif k == 'dispose':
            obj=self.evaluate(c[0])
            if not isinstance(obj,ObjectValue): raise RuntimeFault('Dispose requires an object',t)
            if obj.disposed: return
            if 'cleanup' in tuple(obj.cls.methods): self.invoke(obj.member('cleanup',t,self.environment.owner),[],t)
            obj.disposed=True
        elif k == 'member_set':
            name,field=node.value; obj=self.environment.get(name,t)
            if not isinstance(obj,(ObjectValue,ClassValue)): raise RuntimeFault('Member assignment requires an object',t)
            obj.assign(field,self.evaluate(c[0]),t,self.environment.owner)
        elif k == 'enum':
            name,names=node.value
            self.environment.declare(name,EnumValue(name,names,t),'enum',True,t)
        elif k == 'unpack':
            value=self.evaluate(c[0]); names=node.value
            if not isinstance(value,(Array,TupleValue)) or len(value)!=len(names): raise RuntimeFault('Unpack requires matching list or tuple length',t)
            if len(set(names))!=len(names): raise RuntimeFault('Duplicate unpack name',t)
            for name,item in zip(names,value):
                if name in tuple(self.environment.constants): raise RuntimeFault(f'Cannot rebind constant {name}',t)
                if name in tuple(self.environment.types): require_type(item,self.environment.types[name],t)
            for name,item in zip(names,value): self.environment.set(name,item,t)
        elif k == 'let': self.environment.set(node.value, self.evaluate(c[0]), t)
        elif k in ('constant','typed_constant','typed_let'):
            name, kind = node.value if k.startswith('typed') else (node.value, 'any')
            self.environment.declare(name, self.evaluate(c[0]), kind, k != 'typed_let', t)
        elif k in ('increase','decrease'):
            old = self.environment.get(node.value,t); amount = self.evaluate(c[0])
            if not numeric(old) or not numeric(amount): raise RuntimeFault('Update requires numbers',t)
            self.environment.set(node.value,binary('plus' if k=='increase' else 'minus',old,amount,t),t)
        elif k in ('define','overload','generate','generic_define'):
            name, params, returns = node.value[:3]
            generics=dict(node.value[3]) if k=='generic_define' else {}
            if generics:
                for typ in generics.values():
                    if not typ.startswith('nominal:') and typ not in ('any','number','integer','decimal','string','boolean','list','map','object','tuple','set','record','iterator','range','enum','function','class','nothing'): raise RuntimeFault('Unknown type constraint '+typ,t)
                for param,typ,default,rest in params:
                    if typ in generics and (default is not None or rest): raise RuntimeFault('Generic parameters cannot be optional or variadic',t)
                if any(g not in [p[1] for p in params] for g in generics): raise RuntimeFault('Cannot infer unused type parameter',t)
            seen = HashTable(); optional = False
            for i,(param,typ,default,rest) in enumerate(params):
                if param in tuple(seen): raise RuntimeFault(f'Duplicate parameter {param}', t)
                seen[param] = True
                if rest and (i != len(params)-1 or default is not None): raise RuntimeFault('Rest parameter must be last and cannot have a default',t)
                if optional and default is None and not rest: raise RuntimeFault('Required parameter after default',t)
                optional = optional or default is not None
            fn = (GeneratorFunction if k=='generate' else Function)(name,params,c[0],self.environment,returns)
            fn.generics=generics
            if k == 'overload':
                try: old = self.environment.bindings[name]
                except KeyError: raise RuntimeFault('Overload requires a local function',t) from None
                if not isinstance(old,Function): raise RuntimeFault('Overload requires a function',t)
                variants = old.variants or (old,)
                signature = lambda f: tuple((p[1],p[3]) for p in f.params)
                if any(signature(v)==signature(fn) for v in variants): raise RuntimeFault('Duplicate overload signature',t)
                fn = Function(name,(),None,self.environment,variants=(*variants,fn))
            self.environment.set(name,fn,t)
        elif k == 'yield': raise RuntimeFault('Yield requires a generator',t)
        elif k == 'return':
            if not len(self.frames): raise RuntimeFault('Return requires a function', t)
            raise _Return(self.evaluate(c[0]) if c else None)
        elif k == 'call_statement': self.evaluate(c[0])
        elif k == 'say': self.output_fn(display(self.evaluate(c[0])))
        elif k == 'ask':
            try: value = self.input_fn()
            except EOFError: raise RuntimeFault('No input available', t) from None
            if type(value) is not str: raise RuntimeFault('Input must be text', t)
            self.environment.set(node.value, value, t)
        elif k == 'append':
            item = self.evaluate(c[0])
            target = self.environment.get(node.value, t)
            if not isinstance(target, Array): raise RuntimeFault('Append requires a list', t)
            require_type(item,getattr(target,"element_type","any"),t)
            target.append(item)
        elif k == 'put':
            item, key = self.evaluate(c[0]), self.evaluate(c[1])
            collection_put(self.environment.get(node.value, t), key, item, t)
        elif k in ('raise','throw'):
            message = self.evaluate(c[0])
            if type(message) is not str: raise RuntimeFault('Raise requires text', t)
            raise RuntimeFault(message,t,node.value if k=='throw' else 'RuntimeError')
        elif k == 'assert':
            if not boolean(self.evaluate(c[0]),t): raise RuntimeFault('Assertion failed',t,'AssertionError')
        elif k == 'log':
            self.diagnostics.log(node.value, display(self.evaluate(c[0])), t)
        elif k == 'trace':
            if self.active_fault is None: raise RuntimeFault('Trace requires an active catch',t)
            fault=self.active_fault
            self.output_fn(str(fault))
            for line,column in fault.trace: self.output_fn(f'Called at line {line}, column {column}')
        elif k == 'try':
            handlers,cleanup=node.value
            try:
                try: self.execute(c[0])
                except RuntimeFault as fault:
                    for category,name,body in handlers:
                        if category is None or category==fault.category:
                            previous=self.active_fault; self.active_fault=fault
                            try:
                                if name is not None: self.environment.set(name,fault.message,t)
                                self.execute(body)
                            finally: self.active_fault=previous
                            break
                    else: raise
            finally:
                if cleanup is not None: self.execute(cleanup)
        elif k == 'for':
            items = self.iterate(self.evaluate(c[0]), t)
            self.loop_depth += 1
            try:
                for item in items:
                    self.environment.set(node.value, item, t)
                    try: self.execute(c[1])
                    except _Continue: continue
                    except _Break: break
            finally: self.loop_depth -= 1
        elif k == 'match':
            subject = self.evaluate(c[0])
            for branch in c[1:]:
                self.tick(branch)
                if branch.kind == 'otherwise': self.execute(branch.children[0]); break
                if binary('equals',subject,self.evaluate(branch.children[0]),branch.token):
                    self.execute(branch.children[1]); break
        elif k == 'if':
            for branch in c:
                if branch.kind == 'otherwise':
                    self.execute(branch.children[0]); break
                if boolean(self.evaluate(branch.children[0]), branch.token):
                    self.execute(branch.children[1]); break
        elif k in ('while', 'repeat'):
            if k == 'repeat':
                remaining = self.evaluate(c[0])
                if type(remaining) is not int or remaining < 0:
                    raise RuntimeFault('Repeat requires a nonnegative integer', t)
            self.loop_depth += 1
            try:
                while (remaining > 0 if k == 'repeat' else boolean(self.evaluate(c[0]), t)):
                    if k == 'repeat': remaining -= 1
                    try: self.execute(c[1])
                    except _Continue: continue
                    except _Break: break
            finally: self.loop_depth -= 1
        elif k in ('break', 'continue'):
            if not self.loop_depth: raise RuntimeFault(f'{k} requires a loop', t)
            if k == 'break': raise _Break()
            raise _Continue()
        else: raise RuntimeFault(f'Statement {k} is not implemented', t)
    def evaluate(self, node):
        return self.memory.track(self._evaluate(node))
    def _evaluate(self, node):
        self.tick(node)
        k,t,c,v = node.kind,node.token,node.children,node.value
        if k in ('iterate','advance','exhausted','collect','enumerate','take','skip','chain','zip','comprehend'):
            if k=='comprehend':
                source=self.iterate(self.evaluate(c[1]),t); result=Array()
                old=self.environment; self.environment=Environment(old)
                try:
                    for item in source:
                        self.tick(node); self.environment.set(v,item,t)
                        if len(c)==2 or boolean(self.evaluate(c[2]),t): result.append(self.evaluate(c[0]))
                finally: self.environment=old
                return result
            if k in ('take','skip'):
                count=self.evaluate(c[0])
                if type(count) is not int or not 0<=count<=100000: raise RuntimeFault('Invalid sequence count',t)
                source=self.iterate(self.evaluate(c[1]),t)
                def bounded():
                    if k=='take':
                        for item in islice(source,count): self.tick(node); yield item
                    else:
                        for item in islice(source,count): self.tick(node)
                        for item in source: self.tick(node); yield item
                return IteratorValue(bounded())
            a=self.evaluate(c[0])
            if k in ('advance','exhausted'):
                if not isinstance(a,IteratorValue): raise RuntimeFault('Expected iterator',t)
                if k=='exhausted': return a.done
                try: return next(a)
                except StopIteration: raise RuntimeFault('Iterator exhausted',t) from None
                except RuntimeError as e: raise RuntimeFault(str(e),t) from None
            if k=='iterate' and isinstance(a,IteratorValue): return a
            source=self.iterate(a,t)
            if k=='collect':
                result=Array()
                for item in source: self.tick(node); result.append(item)
                return result
            if k=='enumerate': return IteratorValue(TupleValue((i,x)) for i,x in enumerate(source))
            if k=='iterate': return IteratorValue(source)
            other=self.iterate(self.evaluate(c[1]),t)
            return IteratorValue(chain(source,other) if k=='chain' else (TupleValue(pair) for pair in zip(source,other)))
        if k == 'lambda':
            body=Node('return',t,(c[0],))
            return Function('lambda',v,body,self.environment)
        if k in ('transform','select','fold','compose','partial'):
            a,b=self.evaluate(c[0]),self.evaluate(c[1])
            if k in ('compose','partial'):
                if not isinstance(a,Function) or (k=='compose' and not isinstance(b,Function)):
                    raise RuntimeFault('Expected a function',t)
                return DerivedFunction(k,a,b)
            if not isinstance(a,Array): raise RuntimeFault('Expected a list',t)
            if not isinstance(b,Function): raise RuntimeFault('Expected a function',t)
            result=self.evaluate(c[2]) if k=='fold' else Array()
            for item in snapshot(a,t):
                self.tick(node)
                if k=='fold': result=self.invoke(b,((None,result),(None,item)),t)
                else:
                    value=self.invoke(b,((None,item),),t)
                    if k=='transform': result.append(value)
                    elif boolean(value,t): result.append(item)
            return result
        if k == 'choose': return self.evaluate(c[1] if boolean(self.evaluate(c[0]),t) else c[2])
        if k == 'bit_not':
            a=self.evaluate(c[0])
            if type(a) is not int: raise RuntimeFault('Bitwise operations require integers',t)
            return ~a
        if k == 'typeof': return type_name(self.evaluate(c[0]))
        if k=='atomic': return Atomic(self.evaluate(c[0]),t)
        if k in ('atomicread','atomicadd'):
            a=self.evaluate(c[0])
            if not isinstance(a,Atomic): raise RuntimeFault('Expected atomic',t)
            return a.read() if k=='atomicread' else a.add(self.evaluate(c[1]),t)
        if k=='channel': return Channel(self.evaluate(c[0]),t)
        if k in ('send','receive'):
            if self.lock_depth: raise RuntimeFault('Cannot use channel while synchronized',t)
            ch=self.evaluate(c[0])
            if not isinstance(ch,Channel): raise RuntimeFault('Expected channel',t)
            return ch.send(self.evaluate(c[1]),t) if k=='send' else ch.receive(t)
        if k=='parallel':
            if self.lock_depth: raise RuntimeFault('Cannot wait while synchronized',t)
            sources,shared=self.evaluate(c[0]),self.evaluate(c[1])
            if not isinstance(sources,Array) or not isinstance(shared,(Atomic,Channel)) or any(type(x) is not str for x in sources): raise RuntimeFault('Expected source list and shared capability',t)
            if not self.allow_workers or len(self.workers)+len(sources)>16: raise RuntimeFault('Worker limit or permission denied',t)
            group=[Worker(x,shared,t) for x in sources]; self.workers.extend(group)
            result=Array()
            for w in group: result.append(w.wait(t))
            return result
        if k in ('spawn','async'):
            if not self.allow_workers or len(self.workers)>=16: raise RuntimeFault('Worker limit or permission denied',t)
            w=Worker(self.evaluate(c[0]),self.evaluate(c[1]),t); self.workers.append(w); return w
        if k in ('awaitworker','await'):
            if self.lock_depth: raise RuntimeFault('Cannot wait while synchronized',t)
            w=self.evaluate(c[0])
            if not isinstance(w,Worker): raise RuntimeFault('Expected worker',t)
            return w.wait(t)
        if k=='calculate': return compute(self.evaluate(c[0]),self.evaluate(c[1]),self.rng,t)
        if k=='stringop': return textop(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='timeop': return self.clock.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='netop': return self.network.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='cryptoop': return self.crypto.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='osop': return self.os.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='dbop': return self.database.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='fileop': return self.files.op(self.evaluate(c[0]),self.evaluate(c[1]),t)
        if k=='nativecall':
            if not self.allow_native or not self.unsafe_depth: raise RuntimeFault('Native calls require host permission and unsafe block',t)
            name,args=self.evaluate(c[0]),self.evaluate(c[1])
            if not isinstance(args,Array): raise RuntimeFault('Expected native argument list',t)
            return self.native.call(name,list(args),t)
        if k in ('packbinary','unpackbinary'):
            a,b=self.evaluate(c[0]),self.evaluate(c[1])
            if not isinstance(b,Array): raise RuntimeFault('Expected width list',t)
            layout=PackedLayout(list(b),t)
            if k=='packbinary':
                if not isinstance(a,Array): raise RuntimeFault('Expected value list',t)
                return layout.pack(list(a),t)
            result=Array()
            for value in layout.unpack(a,t): result.append(value)
            return result
        if k=='buffer': return Buffer(self.evaluate(c[0]),t)
        if k=='binarylength':
            a=self.evaluate(c[0])
            if not isinstance(a,Buffer): raise RuntimeFault('Expected buffer',t)
            a.check(t); return len(a.data)
        if k in ('pointer','readbinary'):
            if not self.unsafe_depth: raise RuntimeFault('Unsafe block required',t)
            a,b=self.evaluate(c[0]),self.evaluate(c[1])
            if k=='pointer': return Pointer(a,b,t)
            if not isinstance(a,Pointer): raise RuntimeFault('Expected pointer',t)
            return a.read(b,t)
        if k=='readloan':
            slot=self.owned_slot(v,t); slot.check(t)
            if not any(s is slot for s,m in self.loans): raise RuntimeFault('Active loan required',t,'OwnershipError')
            return slot.value
        if k == 'memorylive': return self.memory.live
        if k == 'memorytotal': return self.memory.total
        if k == 'reclaim': return self.memory.collect()
        if k == 'storageof': return storage_kind(self.evaluate(c[0]))
        if k == 'deepcopyof': return deep_copy(self.evaluate(c[0]),t,lambda: self.tick(node))
        if k in ('membersof','parents','copyof'):
            obj=self.evaluate(c[0])
            if not isinstance(obj,ObjectValue): raise RuntimeFault('Expected object',t)
            if obj.disposed: raise RuntimeFault('Object disposed',t)
            if k in ('parents','membersof'):
                result=Array()
                for n in ([x.name for x in tuple(obj.cls.lineage())[1:]] if k=='parents' else [n for n in obj.cls.declaring if obj.cls.declaring[n].visibility.get(n,'public')=='public']): result.append(n)
                return result
            result=ObjectValue(obj.cls)
            for n in obj.fields.bindings: result.fields.declare(n,obj.fields.bindings[n],obj.fields.types[n],n in tuple(obj.fields.constants),t)
            return result
        if k == 'classof':
            obj=self.evaluate(c[0])
            if isinstance(obj,ObjectValue): return obj.cls.name
            if isinstance(obj,ClassValue): return obj.name
            return type_name(obj)
        if k == 'cast': return cast(self.evaluate(c[0]),v,t)
        if k == 'number': return convert(v,t)
        if k == 'text': return v
        if k == 'join': return display(self.evaluate(c[0])) + ' ' + display(self.evaluate(c[1]))
        if k == 'true': return True
        if k == 'false': return False
        if k == 'nothing': return None
        if k == 'new':
            cls=self.resolve_class(v,t)
            if not isinstance(cls,ClassValue): raise RuntimeFault('New requires a class',t)
            if cls.abstract: raise RuntimeFault('Cannot instantiate abstract class or contract',t)
            if len(self.frames)>=self.max_call_depth: raise RuntimeFault('Maximum initialization depth exceeded',t)
            args=self.evaluate_arguments(c,t)
            if args and not cls.constructors: raise RuntimeFault('Default constructor takes no arguments',t)
            obj=ObjectValue(cls); old=self.environment
            self.frames.push(CallFrame(old,self.loop_depth))
            self.environment=Environment(cls.closure); self.environment.owner=cls; self.loop_depth=0
            try:
                self.environment.declare('self',obj,'object',True,t)
                for field in cls.fields:
                    self.tick(field)
                    name,typ=field.value if field.kind.startswith('typed') else (field.value,'any')
                    self.environment.owner=cls.declaring.get(name,cls)
                    obj.fields.declare(name,self.evaluate(field.children[0]),typ,'constant' in field.kind,field.token)
                for ancestor in reversed(tuple(cls.lineage())[1:]):
                    if ancestor.constructors:
                        self.environment.owner=ancestor
                        variants=tuple(Function(f.name,f.params,f.body,self.environment,f.returns) for f in ancestor.constructors)
                        fn=variants[0] if len(variants)==1 else Function('constructor',(),None,self.environment,variants=variants)
                        self.invoke(fn,Array(),t)
                self.environment.owner=cls
                if cls.constructors:
                    variants=tuple(Function(f.name,f.params,f.body,self.environment,f.returns) for f in cls.constructors)
                    fn=variants[0] if len(variants)==1 else Function('constructor',(),None,self.environment,variants=variants)
                    self.invoke(fn,args,t)
                return obj
            except RecursionError: raise RuntimeFault('Host recursion limit exceeded',t) from None
            finally:
                frame=self.frames.pop(); self.environment,self.loop_depth=frame.environment,frame.loop_depth
        if k == 'member':
            name,field=v; obj=self.environment.get(name,t)
            if not isinstance(obj,(ObjectValue,ClassValue,Module)): raise RuntimeFault('Member access requires an object',t)
            return obj.member(field,t,self.environment.owner)
        if k == 'name': return self.environment.get(v,t)
        if k == 'call': return self.call(node)
        if k == 'tuple': return TupleValue(tuple(self.evaluate(child) for child in c))
        if k == 'set': return SetValue((self.evaluate(child) for child in c),t)
        if k == 'range':
            values=[self.evaluate(child) for child in c]
            if any(type(x) is not int for x in values): raise RuntimeFault('Range requires integers',t)
            start,stop=values[:2]; step=values[2] if len(values)==3 else 1
            if step==0: raise RuntimeFault('Range step cannot be zero',t)
            result=range(start,stop+(1 if step>0 else -1),step)
            try: size=len(result)
            except OverflowError: raise RuntimeFault('Range too large',t) from None
            if size>100000: raise RuntimeFault('Range too large',t)
            return RangeValue(result)
        if k == 'record':
            fields=HashTable()
            for pair in c:
                if pair.value in tuple(fields): raise RuntimeFault('Duplicate record field',t)
                fields[pair.value]=self.evaluate(pair.children[0])
            return RecordValue(fields)
        if k == 'list':
            result = Array()
            result.element_type=v or "any"
            for child in c: result.append(require_type(self.evaluate(child),result.element_type,t))
            return result
        if k == 'map':
            result = HashTable()
            result.element_type=v or "any"
            for pair in c: result[pair.value] = require_type(self.evaluate(pair.children[0]),result.element_type,t)
            return result
        if k == 'item': return collection_item(self.evaluate(c[1]), self.evaluate(c[0]), t)
        if k == 'length':
            value = self.evaluate(c[0])
            if not isinstance(value, COLLECTIONS) and type(value) is not str:
                raise RuntimeFault('Length requires a list, map or text', t)
            return len(value)
        if k == 'group': return self.evaluate(c[0])
        if k == 'unary':
            a = self.evaluate(c[0])
            if v == 'not': return not boolean(a,t)
            if v == 'number of': return convert(a,t)
            if v == 'negative' and isinstance(a,ObjectValue) and 'operatorNegative' in tuple(a.cls.methods): return self.invoke(a.member('operatorNegative',t,self.environment.owner),[],t)
            if v == 'negative' and numeric(a): return -a
            raise RuntimeFault('Negation requires a number',t)
        if k == 'binary':
            a = self.evaluate(c[0])
            if v == 'and': return boolean(a,t) and boolean(self.evaluate(c[1]),t)
            if v == 'or': return boolean(a,t) or boolean(self.evaluate(c[1]),t)
            b=self.evaluate(c[1])
            operators={"plus":"operatorPlus","minus":"operatorMinus","times":"operatorTimes","divided by":"operatorDivide","divided whole by":"operatorFloorDivide","mod":"operatorMod","power":"operatorPower","equals":"operatorEquals","differs":"operatorDiffers","above":"operatorAbove","below":"operatorBelow","at least":"operatorAtLeast","at most":"operatorAtMost","bit and":"operatorBitAnd","bit or":"operatorBitOr","bit xor":"operatorBitXor","shift left":"operatorShiftLeft","shift right":"operatorShiftRight","contains":"operatorContains"}
            if isinstance(a,ObjectValue) and v in operators and operators[v] in tuple(a.cls.methods):
                result=self.invoke(a.member(operators[v],t,self.environment.owner),[(None,b)],t)
                if v in ("equals","differs","above","below","at least","at most","contains"): return boolean(result,t)
                return result
            return binary(v,a,b,t)
        raise RuntimeFault(f'Expression {k} is not implemented',t)

    def call(self, node):
        t = node.token
        if isinstance(node.value,tuple):
            name,field=node.value; obj=self.environment.get(name,t)
            if not isinstance(obj,(ObjectValue,ClassValue,Module)): raise RuntimeFault('Method call requires an object',t)
            fn=obj.member(field,t,self.environment.owner)
        else: fn = self.environment.get(node.value, t)
        if not isinstance(fn, Function): raise RuntimeFault(f'{node.value} is not a function', t)
        if len(self.frames) >= self.max_call_depth: raise RuntimeFault('Maximum function call depth exceeded', t)
        return self.invoke(fn,self.evaluate_arguments(node.children,t),t)

    def evaluate_arguments(self,children,t):
        args=Array(); names=HashTable(); named=False
        for arg in children:
            if arg.kind=='named_arg':
                named=True
                if arg.value in tuple(names): raise RuntimeFault('Duplicate named argument',t)
                names[arg.value]=True
                args.append((arg.value,self.evaluate(arg.children[0])))
            else:
                if named: raise RuntimeFault('Positional argument after named argument',t)
                args.append((None,self.evaluate(arg)))
        return args

    def invoke(self,fn,args,t):
        if len(self.frames) >= self.max_call_depth: raise RuntimeFault('Maximum function call depth exceeded', t)
        if isinstance(fn,DerivedFunction):
            self.frames.push(CallFrame(self.environment,self.loop_depth))
            try:
                if fn.mode=='partial': return self.invoke(fn.first,((None,fn.second),*args),t)
                intermediate=self.invoke(fn.second,args,t)
                return self.invoke(fn.first,((None,intermediate),),t)
            finally: self.frames.pop()
        candidates=Array()
        for variant in fn.variants or (fn,):
            try:
                variant=self.specialize(variant,args,t)
                bound,score=self.bind_arguments(variant,args,t)
            except RuntimeFault as error:
                if not fn.variants: raise
                continue
            candidates.append((score,variant,bound))
        if not len(candidates): raise RuntimeFault('No matching overload',t)
        best=max(x[0] for x in candidates)
        winners=[x for x in candidates if x[0]==best]
        if len(winners)!=1: raise RuntimeFault('Ambiguous overload',t)
        _,fn,bound=winners[0]
        local=Environment(fn.closure)
        self.frames.push(CallFrame(self.environment,self.loop_depth))
        self.environment,self.loop_depth=local,0
        try:
            for name,typ,default,rest in fn.params:
                if name in tuple(bound): value=bound[name]
                else: value=self.evaluate(default)
                local.declare(name,value,'list' if rest else typ,False,t)
            if isinstance(fn,GeneratorFunction):
                if fn.returns!='any': raise RuntimeFault('Generator return annotation unsupported',t)
                return self.make_generator(fn.body,local,t)
            result=None
            try: self.execute(fn.body)
            except _Return as signal: result=signal.value
            return require_type(result,fn.returns,t)
        except RuntimeFault as fault:
            fault.trace.append((t.line,t.column)); raise
        except RecursionError:
            raise RuntimeFault('Host recursion limit exceeded',t) from None
        finally:
            frame=self.frames.pop(); self.environment,self.loop_depth=frame.environment,frame.loop_depth

    def iterate(self,value,t):
        if isinstance(value,IteratorValue): return value
        if isinstance(value,RangeValue): return iter(value)
        return iter(snapshot(value,t))

    def make_generator(self,body,local,t):
        # Resume only while the generator's own lexical frame is installed.
        worker=self.generator_execute(body)
        depth=0
        def resume():
            nonlocal depth
            while True:
                if len(self.frames)>=self.max_call_depth: raise RuntimeFault('Maximum function call depth exceeded',t)
                self.frames.push(CallFrame(self.environment,self.loop_depth))
                self.environment,self.loop_depth=local,depth
                try:
                    value=next(worker)
                except (StopIteration,_Return): return
                finally:
                    depth=self.loop_depth
                    frame=self.frames.pop(); self.environment,self.loop_depth=frame.environment,frame.loop_depth
                yield value
        return IteratorValue(resume())

    def generator_execute(self,node):
        k,t,c=node.kind,node.token,node.children
        if k=='yield':
            self.tick(node); yield self.evaluate(c[0]); return
        if k in ('program','block'):
            self.tick(node)
            for child in c: yield from self.generator_execute(child)
        elif k in ('if','match'):
            self.tick(node)
            subject=self.evaluate(c[0]) if k=='match' else None
            for branch in (c[1:] if k=='match' else c):
                if branch.kind=='otherwise': yield from self.generator_execute(branch.children[0]); break
                test=self.evaluate(branch.children[0])
                if (binary('equals',subject,test,t) if k=='match' else boolean(test,t)):
                    yield from self.generator_execute(branch.children[1]); break
        elif k in ('for','while','repeat'):
            self.tick(node)
            if k=='for': items=self.iterate(self.evaluate(c[0]),t)
            elif k=='repeat':
                count=self.evaluate(c[0])
                if type(count) is not int or count<0: raise RuntimeFault('Repeat requires a nonnegative integer',t)
                items=range(count)
            else: items=iter(int,1)
            self.loop_depth+=1
            try:
                for item in items:
                    self.tick(node)
                    if k=='while' and not boolean(self.evaluate(c[0]),t): break
                    if k=='for': self.environment.set(node.value,item,t)
                    try: yield from self.generator_execute(c[1])
                    except _Continue: continue
                    except _Break: break
            except GeneratorExit:
                # An abandoned suspended generator must not mutate the caller's depth.
                raise
            except BaseException:
                self.loop_depth-=1; raise
            else: self.loop_depth-=1
        elif k=='try':
            self.tick(node)
            handlers,cleanup=node.value
            if cleanup is not None: raise RuntimeFault("Finally in generators is not supported",t)
            try:
                try: yield from self.generator_execute(c[0])
                except RuntimeFault as fault:
                    for category,name,body in handlers:
                        if category is None or category==fault.category:
                            if name is not None: self.environment.set(name,fault.message,t)
                            # Install the fault only during each resume, not while suspended.
                            worker=self.generator_execute(body)
                            while True:
                                previous=self.active_fault; self.active_fault=fault
                                try: value=next(worker)
                                except StopIteration: break
                                finally: self.active_fault=previous
                                yield value
                            break
                    else: raise
            finally:
                if cleanup is not None: yield from self.generator_execute(cleanup)
        else: self.execute(node)

    def owned_slot(self,name,t):
        if name not in self.owned: raise RuntimeFault("Unknown owned name",t,"OwnershipError")
        return self.owned[name]

    def resolve_class(self,v,t):
        name,types=v if isinstance(v,tuple) else (v,())
        cls=self.environment.get(name,t)
        if isinstance(cls,GenericClass):
            if len(types)!=len(cls.parameters): raise RuntimeFault('Wrong number of class type arguments',t)
            for actual,constraint in zip(types,cls.parameters.values()):
                if constraint!='any' and actual!=constraint and not (constraint=='number' and actual in ('integer','decimal')): raise RuntimeFault('Class type constraint mismatch',t)
            if types not in cls.cache:
                if getattr(cls,"building",False): raise RuntimeFault("Cyclic generic specialization",t)
                cls.building=True
                scope=Environment(cls.closure); old=self.environment; self.environment=scope
                try:
                    self.execute(specialize_class_node(cls.declaration,dict(zip(cls.parameters,types))))
                    cls.cache[types]=scope.get(name,t)
                finally: self.environment=old; cls.building=False
            cls=cls.cache[types]
        elif types: raise RuntimeFault('Class is not generic',t)
        return cls

    def specialize(self,fn,args,t):
        generics=getattr(fn,'generics',{})
        if not generics: return fn
        inferred={}; pos=0
        for name,value in args:
            if name is None:
                if pos>=len(fn.params): raise RuntimeFault('Too many arguments',t)
                param=fn.params[pos]
                if not param[3]: pos+=1
            else:
                param=next((p for p in fn.params if p[0]==name and not p[3]),None)
                if param is None: raise RuntimeFault('Unknown named argument '+name,t)
            typ=param[1]
            if typ in generics:
                constraint=generics[typ]
                if constraint.startswith("nominal:"):
                    target=fn.closure.get(constraint[8:],t)
                    if not isinstance(target,ClassValue) or not isinstance(value,ObjectValue) or not (target in value.cls.lineage() or target in value.cls.interfaces): raise RuntimeFault("Nominal constraint mismatch",t)
                else: require_type(value,constraint,t)
                actual=value.cls if isinstance(value,ObjectValue) else type_name(value)
                if typ in inferred and inferred[typ]!=actual: raise RuntimeFault('Inconsistent generic type '+typ,t)
                inferred[typ]=actual
        if set(inferred)!=set(generics): raise RuntimeFault('Cannot infer generic type',t)
        params=tuple((n,inferred.get(typ,typ),d,r) for n,typ,d,r in fn.params)
        return Function(fn.name,params,fn.body,fn.closure,inferred.get(fn.returns,fn.returns))

    def bind_arguments(self,fn,args,t):
        bound=HashTable(); rest_values=Array(); pos=0; exact=0; broad=0; defaults=0
        params=fn.params
        for name,value in args:
            if name is None:
                if pos>=len(params): raise RuntimeFault('Too many arguments',t)
                param=params[pos]
                if not param[3]: pos+=1
            else:
                param=next((p for p in params if p[0]==name and not p[3]),None)
                if param is None: raise RuntimeFault(f'Unknown named argument {name}',t)
            key,typ,_,rest=param
            require_type(value,typ,t)
            exact+=typ==type_name(value); broad+=typ=='number'
            if rest: rest_values.append(value)
            else:
                if key in tuple(bound): raise RuntimeFault(f'Duplicate argument {key}',t)
                bound[key]=value
        for key,typ,default,rest in params:
            if rest: bound[key]=rest_values
            elif key not in tuple(bound):
                if default is None: raise RuntimeFault(f'Missing argument {key}',t)
                defaults+=1
        return bound,(exact,broad,-int(any(p[3] for p in params)),-defaults)

def run(source, input_fn=input, output_fn=print, max_steps=None):
    engine = Interpreter(input_fn,output_fn,max_steps)
    engine.run(source)
    return engine
