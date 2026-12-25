"""Recursive descent statements and hand-written Pratt expressions."""
from .lexer import scan, SyntaxFault
from .ast_nodes import Node
from .structures import Array

class Parser:
    def __init__(self, source): self.tokens=scan(source); self.i=0; self.class_types=()
    def peek(self): return self.tokens[self.i]
    def at(self,k): return self.peek().kind==k
    def take(self,k=None):
        t=self.peek()
        if k is not None and t.kind!=k: self.fail(f'Expected {k}, found {t.kind}')
        self.i+=1; return t
    def accept(self,k):
        if self.at(k): return self.take()
    def fail(self,msg):
        t=self.peek(); raise SyntaxFault(msg,t.line,t.column)
    def many(self,stop,parse):
        a=Array()
        while not self.at(stop):
            if self.at('EOF'): self.fail(f'Expected {stop}')
            a.append(parse())
        return tuple(a)
    def program(self):
        t=self.peek(); nodes=self.many('EOF',self.statement); self.take('EOF'); return Node('program',t,nodes)
    def suite(self):
        t=self.take('NEWLINE'); self.take('INDENT'); nodes=self.many('DEDENT',self.statement); self.take('DEDENT')
        if not nodes: self.fail('Expected a statement')
        return Node('block',t,nodes)
    def statement(self):
        t=self.peek(); k=t.kind; c=(); v=None
        if k=='import':
            self.take(); path=self.take('TEXT').value; self.take('as'); name=self.take('ID').value; self.take('NEWLINE'); return Node(k,t,value=(path,name))
        if k=='export':
            self.take(); name=self.take('ID').value; self.take('NEWLINE'); return Node(k,t,value=name)
        if k=='synchronized':
            self.take(); return Node(k,t,(self.expr(),self.suite()))
        if k in ('public','private','protected'):
            self.take(); return Node('visibility',t,(self.statement(),),k)
        if k=='static':
            self.take(); member=self.statement(); return Node('static',t,(member,))
        if k in ('class','interface','trait') or (k=='abstract' and self.tokens[self.i+1].kind=='class'):
            abstract=bool(self.accept('abstract')); kind=self.take().kind
            name=self.take('ID').value; parameters={}
            if kind=='class' and self.accept('of'):
                self.take('type')
                while True:
                    param=self.take('ID').value
                    if param in parameters: self.fail('Duplicate class type parameter')
                    parameters[param]=self.constraint_name() if self.accept('as') else 'any'
                    if not self.accept('next'): break
            parent=self.take('ID').value if kind=='class' and self.accept('extends') else None
            if parent and self.accept("of"):
                self.take("type"); previous=self.class_types; self.class_types=tuple(parameters)
                try:
                    args=[self.type_name()]
                    while self.accept("next"): args.append(self.type_name())
                finally: self.class_types=previous
                parent=(parent,tuple(args))
            contracts=[]; traits=[]
            for keyword, target in (('implements',contracts),('uses',traits)):
                if kind=='class' and self.accept(keyword):
                    target.append(self.take('ID').value)
                    while self.accept('next'): target.append(self.take('ID').value)
            previous=self.class_types; self.class_types=tuple(parameters)
            try: body=self.suite()
            finally: self.class_types=previous
            declaration=Node(kind,t,(body,),(name,parent,abstract,tuple(contracts),tuple(traits)))
            return Node('generic_class',t,(declaration,),tuple(parameters.items())) if parameters else declaration
        if k=='unsafe':
            self.take(); return Node(k,t,(self.suite(),))
        if k=='freebuffer':
            self.take(); a=self.expr(); self.take('NEWLINE'); return Node(k,t,(a,))
        if k=='writebinary':
            self.take(); a=self.expr(); self.take('with'); b=self.expr(); self.take('at'); w=self.expr(); self.take('NEWLINE'); return Node(k,t,(a,b,w))
        if k=='own':
            self.take(); name=self.take('ID').value; self.take('be')
            value=self.expr(); self.take('NEWLINE'); return Node(k,t,(value,),name)
        if k=='move':
            self.take(); source=self.take('ID').value; self.take('to'); target=self.take('ID').value
            self.take('NEWLINE'); return Node(k,t,value=(source,target))
        if k=='borrow':
            self.take(); mutable=bool(self.accept('mutable')); name=self.take('ID').value
            return Node(k,t,(self.suite(),),(name,mutable))
        if k=='writeloan':
            self.take(); name=self.take('ID').value; self.take('be'); value=self.expr()
            self.take('NEWLINE'); return Node(k,t,(value,),name)
        if k=='enum':
            self.take(); name=self.take('ID').value; self.take('with'); names=[self.take('ID').value]
            while self.accept('next'): names.append(self.take('ID').value)
            self.take('NEWLINE'); return Node('enum',t,value=(name,tuple(names)))
        if k=='unpack':
            self.take(); names=[self.take('ID').value]
            while self.accept('and'): names.append(self.take('ID').value)
            self.take('in'); value=self.expr(); self.take('NEWLINE'); return Node('unpack',t,(value,),tuple(names))
        if k=='match':
            self.take(); subject=self.expr(); self.take('NEWLINE'); self.take('INDENT'); cases=Array()
            while self.at('case'):
                ct=self.take(); cases.append(Node('case',ct,(self.expr(),self.suite())))
            if self.accept('otherwise'): cases.append(Node('otherwise',t,(self.suite(),)))
            if not len(cases): self.fail('Expected case or otherwise')
            self.take('DEDENT'); return Node('match',t,(subject,*cases))
        if k=='if':
            self.take(); branches=Array(); branches.append(Node('branch',t,(self.expr(),self.suite())))
            while self.accept('else'):
                if self.accept('if'): branches.append(Node('branch',t,(self.expr(),self.suite())))
                else: branches.append(Node('otherwise',t,(self.suite(),))); break
            return Node(k,t,tuple(branches))
        if k in ('while','repeat'):
            self.take(); e=self.expr(stop_times=k=='repeat')
            if k=='repeat': self.take('times')
            return Node(k,t,(e,self.suite()))
        if k=='for':
            self.take(); self.take('each'); v=self.take('ID').value; self.take('in'); return Node(k,t,(self.expr(),self.suite()),v)
        if k in ('define','overload','generate','constructor','override','abstract'):
            self.take(); name='constructor' if k=='constructor' else self.take('ID').value; args=Array()
            generics={}
            if k=='define' and self.accept('of'):
                self.take('type')
                while True:
                    parameter=self.take('ID').value
                    if parameter in generics or parameter in self.class_types: self.fail('Duplicate type parameter')
                    generics[parameter]=self.constraint_name() if self.accept('as') else 'any'
                    if not self.accept('next'): break
            if self.accept('with'):
                while True:
                    rest=bool(self.accept('rest')); param=self.take('ID').value
                    typ=self.type_name(generics) if self.accept('as') else 'any'
                    default=self.expr(21) if self.accept('default') else None
                    args.append((param,typ,default,rest))
                    if not self.accept('and'): break
            returns=self.type_name(generics) if self.accept('returns') else ('nothing' if k=='constructor' else 'any')
            if k=='constructor' and returns!='nothing': self.fail('Constructor cannot return a value')
            if k=='abstract':
                self.take('NEWLINE'); return Node(k,t,value=(name,tuple(args),returns))
            return Node('generic_define' if generics else k,t,(self.suite(),),(name,tuple(args),returns,tuple(generics.items())) if generics else (name,tuple(args),returns))
        if k=='try':
            self.take(); body=self.suite(); handlers=[]; cleanup=None; generic=False
            while self.accept('catch'):
                if generic: self.fail('Catch-all must be last')
                category=self.take('ID').value if self.accept('as') else None
                name=self.take().value if self.at('ID') else None
                generic=category is None
                handlers.append((category,name,self.suite()))
            if self.accept('finally'): cleanup=self.suite()
            if not handlers and cleanup is None: self.fail('Expected catch or finally')
            return Node(k,t,(body,), (tuple(handlers),cleanup))
        if k=='call': c=(self.atom(),); k='call_statement'
        else:
            self.take()
            if k in ('let','constant'):
                name=self.take().value if k=='let' and self.at('self') else self.take('ID').value
                if k=='let' and self.at('ID'):
                    field=self.take('ID').value; self.take('be'); c=(self.expr(),); v=(name,field); k='member_set'
                    self.take('NEWLINE'); return Node(k,t,c,v)
                if name=='self': self.fail('Self cannot be rebound')
                if self.accept('as'):
                    typ=self.type_name(); v=(name,typ); k='typed_constant' if k=='constant' else 'typed_let'
                else: v=name
                self.take('be'); c=(self.expr(),)
            elif k in ('say','raise','yield','assert','dispose'): c=(self.expr(),)
            elif k=='throw':
                v=self.take('ID').value; self.take('with'); c=(self.expr(),)
            elif k=='log':
                v=self.take('ID').value; self.take('with'); c=(self.expr(),)
            elif k=='trace': pass
            elif k in ('increase','decrease'):
                v=self.take('ID').value; self.take('by'); c=(self.expr(),)
            elif k=='ask': v=self.take('ID').value
            elif k=='return': c=() if self.at('NEWLINE') else (self.expr(),)
            elif k in ('break','continue'): pass
            elif k=='append': c=(self.expr(),); self.take('to'); v=self.take('ID').value
            elif k=='put':
                a=self.expr(); self.take('at'); b=self.expr(); self.take('in'); v=self.take('ID').value; c=(a,b)
            else: raise SyntaxFault(f'Unknown statement {k}',t.line,t.column)
        self.take('NEWLINE'); return Node(k,t,c,v)
    def expr(self,minimum=0,stop_times=False):
        t=self.peek()
        if t.kind in ('not','negative','number'):
            self.take(); op=t.kind
            if op=='number': self.take('of'); op='number of'
            left=Node('unary',t,(self.expr(30 if op=='not' else 70,stop_times),),op)
        else: left=self.atom()
        compared=False
        while True:
            t=self.peek(); op=t.kind
            if op=='at' and self.tokens[self.i+1].kind not in ('least','most'): break
            if op=='times' and stop_times and self.tokens[self.i+1].kind=='NEWLINE': break
            p={'or':10,'and':20,'equals':40,'differs':40,'above':40,'below':40,'at':40,'plus':50,'minus':50,'times':60,'divided':60,'mod':60,'power':80,'bit':45,'contains':40,'same':40,'union':50,'intersection':60,'difference':50}.get(op,-1)
            if p<minimum: break
            if p==40 and compared: self.fail('Comparisons cannot chain')
            self.take()
            if op=='at':
                if self.at('least') or self.at('most'): op+=' '+self.take().kind
                else: self.fail('Expected least or most')
            if op=='divided':
                whole=bool(self.accept('whole')); self.take('by'); op='divided whole by' if whole else 'divided by'
            if op=='same': self.take('as'); op='same as'
            if op=='bit':
                if self.peek().kind not in ('and','or','xor'): self.fail('Expected and, or or xor')
                op+=' '+self.take().kind
            right=self.expr(p if op=='power' else p+1,stop_times); left=Node('binary',t,(left,right),op)
            if p==40: compared=True
        return left
    def constraint_name(self):
        if self.at("ID"): return "nominal:"+self.take().value
        return self.type_name()
    def type_name(self, generics=()):
        t=self.peek()
        if t.kind=='ID' and t.value in (*generics,*self.class_types): return self.take().value
        if t.kind not in ('integer','decimal','boolean','string','any','number','list','map','nothing','function','tuple','set','range','enum','record','iterator','object','class'):
            self.fail('Expected a type name')
        return self.take().kind
    def atom(self):
        t=self.take(); k=t.kind
        if k in ('iterate','advance','exhausted','collect','enumerate'):
            return Node(k,t,(self.expr(70),))
        if k in ('take','skip'):
            count=self.expr(); self.take('of'); return Node(k,t,(count,self.expr(70)))
        if k in ('chain','zip'):
            first=self.expr(); self.take('with'); return Node(k,t,(first,self.expr(70)))
        if k=='comprehend':
            value=self.expr(); self.take('for'); name=self.take('ID').value; self.take('in'); source=self.expr()
            condition=self.expr() if self.accept('where') else None
            return Node(k,t,(value,source) if condition is None else (value,source,condition),name)
        if k=='range':
            start=self.expr(); self.take('through'); stop=self.expr(); step=self.expr() if self.accept('step') else None
            return Node('range',t,(start,stop) if step is None else (start,stop,step))
        if k=='lambda':
            params=Array()
            if self.accept('with'):
                while True:
                    name=self.take('ID').value
                    typ=self.type_name() if self.accept('as') else 'any'
                    if any(p[0]==name for p in params): self.fail('Duplicate lambda parameter')
                    params.append((name,typ,None,False))
                    if not self.accept('and'): break
            self.take('returns'); body=self.expr()
            return Node('lambda',t,(body,),tuple(params))
        if k in ('transform','select','fold','compose','partial'):
            a=self.expr(); self.take('using'); b=self.expr()
            if k=='fold':
                self.take('with'); return Node(k,t,(a,b,self.expr()))
            return Node(k,t,(a,b))
        if k=='choose':
            condition=self.expr(); self.take('then'); yes=self.expr(); self.take('else'); no=self.expr(); return Node('choose',t,(condition,yes,no))
        if k=='shift':
            value=self.expr(); direction=self.take()
            if direction.kind not in ('left','right'): self.fail('Expected left or right')
            self.take('by'); return Node('binary',t,(value,self.expr(70)), 'shift '+direction.kind)
        if k=='bit':
            self.take('not'); return Node('bit_not',t,(self.expr(70),))
        if k in ('atomic','atomicread','awaitworker','await','channel','receive','buffer','binarylength'): return Node(k,t,(self.expr(70),))
        if k in ('osop','dbop','cryptoop','netop','timeop','fileop','stringop','calculate','packbinary','unpackbinary','nativecall','atomicadd','spawn','async','send','parallel'):
            a=self.expr(); self.take('with'); return Node(k,t,(a,self.expr(70)))
        if k in ('pointer','readbinary'):
            a=self.expr(); self.take('at'); return Node(k,t,(a,self.expr(70)))
        if k=='readloan': return Node(k,t,value=self.take('ID').value)
        if k in ('memorylive','memorytotal','reclaim'): return Node(k,t)
        if k=='typeof': return Node('typeof',t,(self.expr(70),))
        if k in ('classof','membersof','parents','copyof','deepcopyof','storageof'): return Node(k,t,(self.expr(70),))
        if k=='cast':
            typ=self.type_name(); self.take('of'); return Node('cast',t,(self.expr(70),),typ)
        if k=='NUMBER':
            value=t.value
            if self.accept('point'): value+='.'+self.take('NUMBER').value
            return Node('number',t,value=value)
        if k=='new':
            name=self.take('ID').value; args=Array(); types=[]
            if self.accept('of'):
                self.take('type'); types.append(self.type_name())
                while self.accept('next'): types.append(self.type_name())
            if self.accept('with'):
                while True:
                    if self.at('ID') and self.tokens[self.i+1].kind=='as':
                        key=self.take(); self.take('as'); args.append(Node('named_arg',key,(self.expr(),),key.value))
                    else: args.append(self.expr())
                    if not self.accept('next'): break
                if not self.at('NEWLINE'): self.take('end'); self.take('new')
            return Node('new',t,tuple(args),(name,tuple(types)) if types else name)
        if k in ('ID','self') and self.at('ID'):
            return Node('member',t,value=(t.value,self.take('ID').value))
        if k=='self': return Node('name',t,value='self')
        if k=='ID' and self.accept('of'):
            return Node('call',t,(self.expr(70),),t.value)
        if k=='empty':
            kind=self.take().kind
            if kind not in ('map','list','tuple','set','record'): self.fail('Expected collection type')
            return Node(kind,t,())
        if k=='join':
            a=self.expr(); self.take('with'); b=self.expr(); return Node('join',t,(a,b))
        if k in ('TEXT','ID','true','false','nothing'): return Node({'TEXT':'text','ID':'name'}.get(k,k),t,value=t.value)
        if k=='group':
            e=self.expr(); self.take('end'); self.take('group'); return Node('group',t,(e,))
        if k=='length':
            self.take('of'); return Node('length',t,(self.atom(),))
        if k=='item':
            e=self.expr(); self.take('in'); return Node('item',t,(e,self.atom()))
        if k in ('call','list','map','tuple','set','record'):
            a=Array(); name=None
            if k=='call':
                name=self.take().value if self.at('self') else self.take('ID').value
                if self.at('ID'): name=(name,self.take('ID').value)
                has=bool(self.accept('with'))
            else:
                if k in ('list','map') and self.accept('of'):
                    self.take('type'); name=self.type_name()
                    self.accept('with')
                has=not (self.at('end') or (k in ('list','tuple','set','record') and self.at('NEWLINE')))
            if has:
                while True:
                    if k in ('map','record'):
                        key=self.take('TEXT'); self.take('holds'); a.append(Node('pair',key,(self.expr(),),key.value))
                    else:
                        if k=='call' and self.at('ID') and self.tokens[self.i+1].kind=='as':
                            key=self.take(); self.take('as'); a.append(Node('named_arg',key,(self.expr(),),key.value))
                        else: a.append(self.expr())
                    if not self.accept('next'): break
            if not (k in ('list','call','tuple','set','record') and self.at('NEWLINE')):
                self.take('end'); self.take(k)
            return Node(k,t,tuple(a),name)
        raise SyntaxFault(f'Expected expression, found {k}',t.line,t.column)

def parse(source): return Parser(source).program()
