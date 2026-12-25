"""Versioned stack bytecode compiler; execution is a separate backend."""
from dataclasses import dataclass
from enum import IntEnum
import json
from .parser import parse

class Op(IntEnum):
    CONST=1; LOAD=2; STORE=3; BINARY=4; UNARY=5; PRINT=6
    JUMP=7; JUMP_FALSE=8; ASSERT=9; HALT=10

@dataclass(frozen=True)
class Instruction:
    op: Op
    arg: object=None
    line: int=0
    column: int=0

@dataclass(frozen=True)
class Bytecode:
    instructions: tuple
    constants: tuple
    def encode(self):
        return json.dumps({'format':'verba-bytecode','version':1,'constants':self.constants,'instructions':[[int(i.op),i.arg,i.line,i.column] for i in self.instructions]},ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    def disassemble(self):
        return '\n'.join(f'{n:04d} {i.op.name:12} {"" if i.arg is None else i.arg!s}  ; {i.line}:{i.column}' for n,i in enumerate(self.instructions))

class CompileError(ValueError): pass

class Compiler:
    def __init__(self): self.code=[]; self.constants=[]; self.loops=[]
    def emit(self,op,node,arg=None):
        self.code.append(Instruction(op,arg,node.token.line,node.token.column)); return len(self.code)-1
    def patch(self,index,target):
        i=self.code[index]; self.code[index]=Instruction(i.op,target,i.line,i.column)
    def fail(self,n): raise CompileError(f'{n.token.line}:{n.token.column}: unsupported bytecode construct {n.kind} ({n.value})')
    def literal(self,n,value):
        for i,v in enumerate(self.constants):
            if type(v) is type(value) and v==value: break
        else: i=len(self.constants); self.constants.append(value)
        self.emit(Op.CONST,n,i)
    def expr(self,n):
        k=n.kind; c=n.children
        if k=='number': self.literal(n,float(n.value) if '.' in n.value else int(n.value))
        elif k=='text': self.literal(n,n.value)
        elif k in ('true','false','nothing'): self.literal(n,{'true':True,'false':False,'nothing':None}[k])
        elif k=='name': self.emit(Op.LOAD,n,n.value)
        elif k=='group': self.expr(c[0])
        elif k=='unary': self.expr(c[0]); self.emit(Op.UNARY,n,n.value)
        elif k=='binary' and n.value not in ('and','or'):
            self.expr(c[0]); self.expr(c[1]); self.emit(Op.BINARY,n,n.value)
        else: self.fail(n)
    def stmt(self,n):
        k=n.kind; c=n.children
        if k in ('program','block'):
            for child in c: self.stmt(child)
        elif k=='let': self.expr(c[0]); self.emit(Op.STORE,n,n.value)
        elif k in ('say','assert'): self.expr(c[0]); self.emit(Op.PRINT if k=='say' else Op.ASSERT,n)
        elif k in ('increase','decrease'):
            self.emit(Op.LOAD,n,n.value); self.expr(c[0]); self.emit(Op.BINARY,n,'plus' if k=='increase' else 'minus'); self.emit(Op.STORE,n,n.value)
        elif k=='if':
            ends=[]
            for branch in c:
                if branch.kind=='otherwise': self.stmt(branch.children[0]); continue
                self.expr(branch.children[0]); skip=self.emit(Op.JUMP_FALSE,branch); self.stmt(branch.children[1]); ends.append(self.emit(Op.JUMP,branch)); self.patch(skip,len(self.code))
            for index in ends: self.patch(index,len(self.code))
        elif k=='while':
            start=len(self.code); self.expr(c[0]); end=self.emit(Op.JUMP_FALSE,n); self.loops.append((start,[])); self.stmt(c[1]); self.emit(Op.JUMP,n,start); _,breaks=self.loops.pop(); self.patch(end,len(self.code))
            for index in breaks: self.patch(index,len(self.code))
        elif k in ('break','continue') and self.loops:
            start,breaks=self.loops[-1]
            if k=='break': breaks.append(self.emit(Op.JUMP,n))
            else: self.emit(Op.JUMP,n,start)
        else: self.fail(n)
    def compile(self,source):
        self.__init__(); root=parse(source); self.stmt(root); self.emit(Op.HALT,root); return Bytecode(tuple(self.code),tuple(self.constants))

def compile_source(source, optimize_code=False):
    code=Compiler().compile(source)
    if optimize_code:
        from .optimizer import optimize
        code=optimize(code)
    return code

def main(argv):
    import argparse,sys
    from pathlib import Path
    from .lexer import SyntaxFault
    p=argparse.ArgumentParser(prog='verba compile'); p.add_argument('file'); p.add_argument('-o','--output'); p.add_argument('--disassemble',action='store_true'); p.add_argument('--optimize',action='store_true'); a=p.parse_args(argv)
    try:
        source=Path(a.file); result=compile_source(source.read_text(encoding='utf-8'),a.optimize)
        if a.disassemble: print(result.disassemble())
        else:
            target=Path(a.output) if a.output else source.with_suffix('.vrbc')
            if target.resolve()==source.resolve(): raise CompileError('Output cannot overwrite source')
            target.write_text(result.encode(),encoding='utf-8'); print(target)
        return 0
    except (OSError,ValueError,SyntaxFault,OverflowError,RecursionError) as e: print(e,file=sys.stderr); return 1
