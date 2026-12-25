"""Bootstrap scalar runtime and lexical environments."""
import math
from dataclasses import dataclass
from .structures import HashTable, Array

class RuntimeFault(Exception):
    def __init__(self, message, token, category="RuntimeError"):
        self.message = message
        self.category = category
        self.trace = []
        self.line, self.column = token.line, token.column
        super().__init__(f'Line {self.line}, column {self.column}: {message}')

class Environment:
    def __init__(self, parent=None):
        self.bindings = HashTable()
        self.parent = parent
        self.owner = parent.owner if parent is not None else None
        self.types = HashTable()
        self.constants = HashTable()
    def set(self, name, value, token=None):
        if token is not None:
            try: self.constants[name]
            except KeyError: pass
            else: raise RuntimeFault(f'Cannot rebind constant {name}', token)
            try: kind = self.types[name]
            except KeyError: pass
            else: require_type(value, kind, token)
        self.bindings[name] = value
    def declare(self, name, value, kind, constant, token):
        try: self.bindings[name]
        except KeyError: pass
        else: raise RuntimeFault(f'Name {name} already declared', token)
        require_type(value, kind, token)
        self.set(name, value, token)
        self.types[name] = kind
        if constant: self.constants[name] = True
    def get(self, name, token):
        scope = self
        while scope is not None:
            try: return scope.bindings[name]
            except KeyError: scope = scope.parent
        raise RuntimeFault(f'Unknown name {name}', token)

def numeric(value): return type(value) in (int, float)
def boolean(value, token):
    if type(value) is not bool: raise RuntimeFault('Expected a boolean', token)
    return value

def display(value, active=()):
    if isinstance(value, COLLECTIONS):
        if any(value is ancestor for ancestor in active): return '<cycle>'
        active = active + (value,)
        if isinstance(value, TupleValue): return 'tuple ' + '[' + ', '.join(display(v,active) for v in value) + ']'
        if isinstance(value, SetValue): return 'set {' + ', '.join(display(v,active) for v in value) + '}'
        if isinstance(value, RangeValue): return f'range {value.values.start} through {value.values.stop- (1 if value.values.step>0 else -1)} step {value.values.step}'
        if isinstance(value, EnumValue): return 'enum ' + value.name
        if isinstance(value, RecordValue): return 'record {' + ', '.join(k + ': ' + display(value.fields[k],active) for k in value) + '}'
        if isinstance(value, Array): return '[' + ', '.join(display(v, active) for v in value) + ']'
        return '{' + ', '.join(k + ': ' + display(value[k], active) for k in value) + '}' 
    if value is None: return 'nothing'
    if type(value) is bool: return 'true' if value else 'false'
    return str(value)

def finite(value, token):
    if type(value) is float and not math.isfinite(value):
        raise RuntimeFault('Number is outside the supported range', token)
    return value

def convert(value, token):
    if numeric(value): return value
    if type(value) is not str: raise RuntimeFault('Expected numeric text', token)
    s = value.strip(); body = s[1:] if s.startswith(('+','-')) else s
    parts = body.split('.')
    if len(parts) not in (1,2) or not all(p and all('0' <= c <= '9' for c in p) for p in parts):
        raise RuntimeFault('Expected numeric text', token)
    try: return finite(float(s) if len(parts)==2 else int(s), token)
    except (ValueError, OverflowError): raise RuntimeFault('Number is outside the supported range', token) from None

def binary(op, a, b, token):
    if op == 'same as':
        if isinstance(a,(*COLLECTIONS,Function,EnumMember)) or isinstance(b,(*COLLECTIONS,Function,EnumMember)): return a is b
        return type(a) is type(b) and a == b
    if op in ('union','intersection','difference'):
        if not isinstance(a,SetValue) or not isinstance(b,SetValue): raise RuntimeFault('Set operator requires two sets',token)
        if op=='union': return SetValue((*a,*b),token)
        return SetValue((x for x in a if any(structural_equal(x,y) for y in b)==(op=='intersection')),token)
    if op == 'contains':
        if type(a) is str:
            if type(b) is not str: raise RuntimeFault('Text membership requires text',token)
            return b in a
        if isinstance(a,(RecordValue,EnumValue)): a=a.fields
        if isinstance(a,HashTable):
            if type(b) is not str: raise RuntimeFault('Map key must be text',token)
            try: a[b]; return True
            except KeyError: return False
        if isinstance(a,RangeValue): return type(b) is int and b in a.values
        if isinstance(a,(Array,TupleValue,SetValue)): return any(binary('equals',v,b,token) for v in a)
        raise RuntimeFault('Contains requires a list, map or text',token)
    if op in ('bit and','bit or','bit xor','shift left','shift right','divided whole by'):
        if type(a) is not int or type(b) is not int: raise RuntimeFault('Operator requires integers',token)
        if op == 'bit and': return a & b
        if op == 'bit or': return a | b
        if op == 'bit xor': return a ^ b
        if op == 'divided whole by':
            if b == 0: raise RuntimeFault('Division or modulo by zero',token)
            return a // b
        if not 0 <= b <= 100000: raise RuntimeFault('Shift count outside supported range',token)
        if op == 'shift left' and a.bit_length()+b>1000000: raise RuntimeFault('Integer size limit exceeded',token)
        return a << b if op == 'shift left' else a >> b
    if op in ('equals','differs'):
        equal = structural_equal(a,b)
        return equal if op == 'equals' else not equal
    if op in ('above','below','at least','at most'):
        if not (numeric(a) and numeric(b) or type(a) is type(b) is str):
            raise RuntimeFault('Ordering requires two numbers or two texts', token)
        if op == 'above': return a > b
        if op == 'below': return a < b
        if op == 'at least': return a >= b
        return a <= b
    if op == 'plus' and type(a) is type(b) is str:
        if len(a)+len(b)>1048576: raise RuntimeFault('Text size limit exceeded',token)
        return a+b
    if not (numeric(a) and numeric(b)): raise RuntimeFault('Arithmetic requires numbers', token)
    try:
        if op == 'plus': result = a+b
        elif op == 'minus': result = a-b
        elif op == 'times':
            if type(a) is type(b) is int and a and b and a.bit_length()+b.bit_length()>1000001: raise RuntimeFault('Integer size limit exceeded',token)
            result = a*b
        elif op == 'divided by': result = a/b
        elif op == 'mod': result = a%b
        elif op == 'power':
            if abs(b)>10000 or (type(a) is int and b>0 and a.bit_length()*b>1000000): raise RuntimeFault('Power outside supported range',token)
            result = a**b
            if not numeric(result): raise RuntimeFault('Power requires a real result',token)
        else: raise RuntimeFault(f'Unsupported operator {op}', token)
        if type(result) is int and result.bit_length()>1000000: raise RuntimeFault('Integer size limit exceeded',token)
        return finite(result, token)
    except ZeroDivisionError: raise RuntimeFault('Division or modulo by zero', token) from None
    except OverflowError: raise RuntimeFault('Number is outside the supported range', token) from None


class Function:
    def __init__(self, name, params, body, closure, returns='any', variants=()):
        self.name, self.params, self.body, self.closure = name, params, body, closure
        self.returns, self.variants = returns, variants
    def __str__(self): return f'function {self.name}'

class DerivedFunction(Function):
    def __init__(self, mode, first, second):
        super().__init__(mode, (), None, None)
        self.mode, self.first, self.second = mode, first, second

class CallFrame:
    def __init__(self, environment, loop_depth):
        self.environment, self.loop_depth = environment, loop_depth


def collection_item(value, key, token):
    if isinstance(value, (Array,TupleValue,RangeValue)) or type(value) is str:
        if type(key) is not int or not 0 <= key < len(value):
            raise RuntimeFault('Index must be an integer within bounds', token)
        return value[key]
    if isinstance(value,(RecordValue,EnumValue)): value=value.fields
    if isinstance(value, HashTable):
        if type(key) is not str: raise RuntimeFault('Map key must be text', token)
        try: return value[key]
        except KeyError: raise RuntimeFault('Map key not found', token) from None
    raise RuntimeFault('Item requires a list, map or text', token)

def collection_put(value, key, item, token):
    if isinstance(value, Array):
        collection_item(value, key, token)
    elif isinstance(value, HashTable):
        if type(key) is not str: raise RuntimeFault('Map key must be text', token)
    else: raise RuntimeFault('Put requires a list or map', token)
    require_type(item,getattr(value,"element_type","any"),token)
    value[key] = item

def snapshot(value, token):
    if not isinstance(value, COLLECTIONS) and type(value) is not str:
        raise RuntimeFault('For each requires a list, map or text', token)
    result = Array()
    for item in value: result.append(item)
    return result


def type_name(value):
    if isinstance(value,ClassValue): return 'class'
    if isinstance(value,ObjectValue): return 'object'
    if value is None: return 'nothing'
    if type(value) is bool: return 'boolean'
    if type(value) is int: return 'integer'
    if type(value) is float: return 'decimal'
    if type(value) is str: return 'string'
    if isinstance(value, Array): return 'list'
    if isinstance(value, HashTable): return 'map'
    if isinstance(value, IteratorValue): return 'iterator'
    if isinstance(value, Function): return 'function'
    for cls,name in ((TupleValue,'tuple'),(SetValue,'set'),(RangeValue,'range'),(RecordValue,'record'),(EnumValue,'enum'),(EnumMember,'enum member')):
        if isinstance(value,cls): return name
    return 'unknown'

def require_type(value, kind, token):
    if isinstance(kind,ClassValue):
        if isinstance(value,ObjectValue) and (kind in value.cls.lineage() or kind in value.cls.interfaces): return value
        raise RuntimeFault('Expected class '+kind.name,token)
    if kind == 'any' or kind == type_name(value) or kind == 'number' and numeric(value): return value
    raise RuntimeFault(f'Expected {kind}, got {type_name(value)}', token)

def cast(value, kind, token):
    if kind == 'string': return display(value)
    if kind in ('integer','decimal','number'):
        value = convert(value, token)
        if kind == 'integer':
            if type(value) is float and not value.is_integer(): raise RuntimeFault('Integer cast would lose precision', token)
            return int(value)
        if kind == 'decimal':
            try: return finite(float(value), token)
            except OverflowError: raise RuntimeFault('Number is outside the supported range', token) from None
        return value
    if kind == 'boolean' and type(value) is str:
        if value in ('true','false'): return value == 'true'
    return require_type(value, kind, token)


@dataclass(frozen=True, eq=False)
class TupleValue:
    values: tuple
    def __len__(self): return len(self.values)
    def __iter__(self): return iter(self.values)
    def __getitem__(self,i): return self.values[i]

class SetValue:
    def __init__(self, values, token):
        self.values = Array()
        for value in values:
            if type(value) not in (int,float,str,bool,type(None)) and not isinstance(value,EnumMember):
                raise RuntimeFault('Set elements must be scalar or enum members',token)
            if not any(structural_equal(value,x) for x in self.values): self.values.append(value)
    def __len__(self): return len(self.values)
    def __iter__(self): return iter(self.values)

@dataclass(frozen=True, eq=False)
class RecordValue:
    fields: HashTable
    def __len__(self): return len(self.fields)
    def __iter__(self): return iter(self.fields)

@dataclass(frozen=True, eq=False)
class EnumMember:
    owner: object
    name: str
    def __str__(self): return self.owner.name + '.' + self.name

class EnumValue:
    def __init__(self,name,names,token):
        self.name=name; self.fields=HashTable()
        for member in names:
            if member in tuple(self.fields): raise RuntimeFault('Duplicate enum member',token)
            self.fields[member]=EnumMember(self,member)
    def __len__(self): return len(self.fields)
    def __iter__(self): return iter(self.fields)

@dataclass(frozen=True, eq=False)
class RangeValue:
    values: range
    def __len__(self): return len(self.values)
    def __iter__(self): return iter(self.values)
    def __getitem__(self,i): return self.values[i]

COLLECTIONS=(Array,HashTable,TupleValue,SetValue,RecordValue,EnumValue,RangeValue)

def structural_equal(a,b):
    # Iterative pair traversal, cycle-safe coinductive equality.
    pending=[(a,b)]; seen=set()
    while pending:
        x,y=pending.pop()
        if x is y: continue
        if type(x) is not type(y) and not (numeric(x) and numeric(y)): return False
        if isinstance(x,(Array,TupleValue,HashTable,RecordValue)):
            pair=(id(x),id(y))
            if pair in seen: continue
            seen.add(pair)
            if len(x)!=len(y): return False
            if isinstance(x,(HashTable,RecordValue)):
                u=x.fields if isinstance(x,RecordValue) else x
                v=y.fields if isinstance(y,RecordValue) else y
                for key in u:
                    try: pending.append((u[key],v[key]))
                    except KeyError: return False
            else: pending.extend(zip(x,y))
        elif isinstance(x,SetValue):
            if len(x)!=len(y) or not all(any(structural_equal(i,j) for j in y) for i in x): return False
        elif isinstance(x,RangeValue):
            if x.values!=y.values: return False
        elif x!=y: return False
    return True


class IteratorValue:
    """Single-pass sequence with explicit exhaustion and reentrancy protection."""
    def __init__(self, source):
        self.source = iter(source)
        self.done = False
        self.running = False
    def __iter__(self): return self
    def __next__(self):
        if self.done: raise StopIteration
        if self.running: raise RuntimeError('Iterator already running')
        self.running = True
        try: return next(self.source)
        except BaseException:
            self.done = True
            raise
        finally: self.running = False
    def __str__(self): return '<iterator>'

class GeneratorFunction(Function):
    pass


class ClassValue:
    def __init__(self,name,fields,methods,closure):
        self.name,self.fields,self.methods,self.closure=name,fields,methods,closure
        self.static_fields=Environment(); self.static_methods=HashTable(); self.constructors=(); self.visibility={}; self.parent=None; self.declaring={}; self.abstract=False; self.required={}; self.contracts={}; self.kind="class"; self.interfaces=set()
    def lineage(self):
        current=self
        while current is not None:
            yield current
            current=current.parent
    def check_access(self,name,token,owner):
        declaring=self.declaring.get(name,self)
        visibility=declaring.visibility.get(name,"public")
        if visibility != "public" and owner is not declaring and not (visibility == "protected" and owner is not None and declaring in owner.lineage()):
            raise RuntimeFault(f"Cannot access {visibility} member {name}",token)
    def member(self,name,token,owner=None):
        self.check_access(name,token,owner)
        if name in tuple(self.static_fields.bindings): return self.static_fields.get(name,token)
        try: return self.static_methods[name]
        except KeyError: raise RuntimeFault(f'Unknown static member {name}',token) from None
    def assign(self,name,value,token,owner=None):
        self.check_access(name,token,owner)
        if name not in tuple(self.static_fields.bindings): raise RuntimeFault(f'Unknown static field {name}',token)
        self.static_fields.set(name,value,token)
    def __str__(self): return 'class '+self.name

class ObjectValue:
    def __init__(self,cls):
        self.cls=cls
        self.disposed=False
        self.fields=Environment()
    def __str__(self): return 'object '+self.cls.name
    def member(self,name,token,owner=None):
        if self.disposed: raise RuntimeFault("Object disposed",token)
        self.cls.check_access(name,token,owner)
        if name in tuple(self.fields.bindings): return self.fields.get(name,token)
        try: method=self.cls.methods[name]
        except KeyError: raise RuntimeFault(f'Unknown member {name}',token) from None
        declaring=self.cls.declaring.get(name,self.cls)
        scope=Environment(declaring.closure)
        scope.owner=declaring
        scope.declare('self',self,'object',True,token)
        bound=Function(method.name,method.params,method.body,scope,method.returns)
        bound.generics=getattr(method,"generics",{})
        return bound
    def assign(self,name,value,token,owner=None):
        if self.disposed: raise RuntimeFault("Object disposed",token)
        self.cls.check_access(name,token,owner)
        if name not in tuple(self.fields.bindings): raise RuntimeFault(f'Unknown field {name}',token)
        self.fields.set(name,value,token)


def storage_kind(value):
    """Language-level storage category, not a host address or byte count."""
    if type(value) in (int,float,str,bool,type(None)): return 'value'
    if isinstance(value,(TupleValue,RangeValue,EnumMember)): return 'immutable reference'
    return 'reference'


def deep_copy(value, token, tick=lambda: None):
    """Copy mutable data graphs iteratively, preserving aliases and cycles.

    Classes and enum definitions retain identity. Executable state is rejected.
    Tuple wrappers are rebuilt after their children are allocated; direct cycles through
    tuples are rejected rather than silently sharing mutable state.
    """
    memo={}; pending=[]; active=set()
    def allocate(v):
        tick()
        if type(v) in (int,float,str,bool,type(None)) or isinstance(v,(RangeValue,EnumMember,EnumValue,ClassValue)): return v
        key=id(v)
        if key in memo: return memo[key]
        if isinstance(v,ObjectValue):
            if v.disposed: raise RuntimeFault('Object disposed',token)
            result=ObjectValue(v.cls)
        elif isinstance(v,Array): result=Array(); result.element_type=getattr(v,'element_type','any')
        elif isinstance(v,HashTable): result=HashTable(); result.element_type=getattr(v,'element_type','any')
        elif isinstance(v,RecordValue): result=RecordValue(HashTable())
        elif isinstance(v,SetValue): result=SetValue(v,token); memo[key]=result; return result
        elif isinstance(v,TupleValue):
            if key in active: raise RuntimeFault('Recursive tuple copy unsupported',token)
            if len(active)>=64: raise RuntimeFault('Tuple copy nesting limit exceeded',token)
            active.add(key)
            try: result=TupleValue(tuple(allocate(x) for x in v))
            finally: active.remove(key)
            memo[key]=result; return result
        else: raise RuntimeFault('Cannot deep copy executable or unsupported value',token)
        memo[key]=result; pending.append((v,result)); return result
    root=allocate(value)
    while pending:
        source,target=pending.pop()
        if isinstance(source,ObjectValue):
            for name in source.fields.bindings:
                target.fields.declare(name,allocate(source.fields.bindings[name]),source.fields.types[name],name in tuple(source.fields.constants),token)
        elif isinstance(source,Array):
            for item in source: target.append(allocate(item))
        else:
            a=source.fields if isinstance(source,RecordValue) else source
            b=target.fields if isinstance(target,RecordValue) else target
            for name in a: b[name]=allocate(a[name])
    return root
