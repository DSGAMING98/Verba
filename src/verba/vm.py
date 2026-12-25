"""Verified stack-machine backend for version 1 scalar bytecode."""
import json, math
from .bytecode import Bytecode, Instruction, Op
from .runtime import RuntimeFault, Environment, binary, boolean, numeric, convert, display

class BytecodeError(ValueError): pass

BINARY = frozenset('plus,minus,times,divided by,divided whole by,mod,power,equals,differs,above,below,at least,at most,bit and,bit or,bit xor,shift left,shift right,same as,contains,union,intersection,difference'.split(','))
UNARY = frozenset(('not','negative','number of'))

def verify(code):
    ins, constants = code.instructions, code.constants
    if not 1 <= len(ins) <= 100000 or len(constants)>100000: raise BytecodeError('Invalid bytecode size')
    for v in constants:
        if type(v) is int and v.bit_length()>1000000 or type(v) is str and len(v)>1048576: raise BytecodeError('Constant size limit exceeded')
        if type(v) not in (int,float,str,bool,type(None)) or type(v) is float and not math.isfinite(v): raise BytecodeError('Invalid constant')
    for i in ins:
        op,a=i.op,i.arg
        if not isinstance(op,Op) or type(i.line) is not int or type(i.column) is not int or min(i.line,i.column)<0: raise BytecodeError('Invalid instruction')
        if op in (Op.CONST,Op.JUMP,Op.JUMP_FALSE):
            if type(a) is not int or not 0<=a<(len(constants) if op==Op.CONST else len(ins)): raise BytecodeError('Invalid index')
        elif op in (Op.LOAD,Op.STORE):
            if type(a) is not str or not a.isascii() or not a.isidentifier(): raise BytecodeError('Invalid name')
        elif op in (Op.BINARY,Op.UNARY):
            if type(a) is not str or a not in (BINARY if op==Op.BINARY else UNARY): raise BytecodeError('Invalid operator')
        elif a is not None: raise BytecodeError('Unexpected operand')
    if ins[-1].op!=Op.HALT: raise BytecodeError('Missing final HALT')
    depths={0:0}; pending=[0]
    while pending:
        pc=pending.pop(); i=ins[pc]; d=depths[pc]
        need=2 if i.op==Op.BINARY else 1 if i.op in (Op.STORE,Op.PRINT,Op.ASSERT,Op.JUMP_FALSE,Op.UNARY) else 0
        if d<need: raise BytecodeError('Stack underflow')
        delta=1 if i.op in (Op.CONST,Op.LOAD) else -1 if i.op in (Op.BINARY,Op.STORE,Op.PRINT,Op.ASSERT,Op.JUMP_FALSE) else 0
        nd=d+delta
        if nd>4096: raise BytecodeError('Stack limit exceeded')
        if i.op==Op.HALT:
            if d: raise BytecodeError('Nonempty stack at HALT')
            continue
        targets=[i.arg] if i.op==Op.JUMP else [pc+1,i.arg] if i.op==Op.JUMP_FALSE else [pc+1]
        for target in targets:
            if target>=len(ins): raise BytecodeError('Instruction fallthrough')
            if target in depths:
                if depths[target]!=nd: raise BytecodeError('Inconsistent stack depth')
            else: depths[target]=nd; pending.append(target)
    return code

def decode(source):
    if len(source)>4*1024*1024: raise BytecodeError('Bytecode file too large')
    try:
        obj=json.loads(source)
        if type(obj) is not dict or set(obj)!={'format','version','constants','instructions'} or obj['format']!='verba-bytecode' or type(obj['version']) is not int or obj['version']!=1: raise BytecodeError('Unsupported bytecode format')
        if type(obj['constants']) is not list or type(obj['instructions']) is not list: raise BytecodeError('Invalid bytecode arrays')
        instructions=[]
        for row in obj['instructions']:
            if type(row) is not list or len(row)!=4 or type(row[0]) is not int: raise BytecodeError('Invalid instruction record')
            instructions.append(Instruction(Op(row[0]),*row[1:]))
        return verify(Bytecode(tuple(instructions),tuple(obj['constants'])))
    except (ValueError,TypeError,RecursionError) as e: raise BytecodeError(str(e)) from None

class VM:
    def __init__(self,output_fn=print,max_steps=100000):
        if type(max_steps) is not int or max_steps<=0: raise ValueError('Expected positive instruction budget')
        self.output_fn=output_fn; self.max_steps=max_steps
    def run(self,code):
        verify(code); self.steps=0; self.stack=[]; self.environment=Environment(); self.pc=0
        s=self.stack
        while True:
            i=code.instructions[self.pc]; op,a=i.op,i.arg
            if self.steps>=self.max_steps: raise RuntimeFault('VM instruction budget exceeded',i,'ExecutionLimit')
            self.steps+=1; self.pc+=1
            if op==Op.CONST: s.append(code.constants[a])
            elif op==Op.LOAD: s.append(self.environment.get(a,i))
            elif op==Op.STORE: self.environment.set(a,s.pop(),i)
            elif op==Op.BINARY:
                b=s.pop(); x=s.pop(); s.append(binary(a,x,b,i))
            elif op==Op.UNARY:
                x=s.pop()
                if a=='not': s.append(not boolean(x,i))
                elif a=='number of': s.append(convert(x,i))
                elif numeric(x): s.append(-x)
                else: raise RuntimeFault('Negation requires a number',i)
            elif op==Op.PRINT: self.output_fn(display(s.pop()))
            elif op==Op.ASSERT:
                if not boolean(s.pop(),i): raise RuntimeFault('Assertion failed',i,'AssertionError')
            elif op==Op.JUMP: self.pc=a
            elif op==Op.JUMP_FALSE:
                if not boolean(s.pop(),i): self.pc=a
            elif op==Op.HALT: return

def main(argv):
    import argparse,sys
    from pathlib import Path
    from .cli import positive
    p=argparse.ArgumentParser(prog='verba vm'); p.add_argument('file'); p.add_argument('--max-steps',type=positive,default=100000); p.add_argument('--verify',action='store_true'); a=p.parse_args(argv)
    try:
        with Path(a.file).open('rb') as f: raw=f.read(4*1024*1024+1)
        if len(raw)>4*1024*1024: raise BytecodeError('Bytecode file too large')
        code=decode(raw.decode('utf-8'))
        if a.verify: print('Bytecode OK')
        else: VM(max_steps=a.max_steps).run(code)
        return 0
    except (OSError,ValueError,RuntimeFault,OverflowError) as e: print(e,file=sys.stderr); return 1
