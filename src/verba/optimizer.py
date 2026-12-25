"""Conservative, opt-in integer constant folding with jump relocation."""
from .bytecode import Bytecode, Instruction, Op
from .vm import verify
from .runtime import binary


def optimize(code):
    verify(code)
    ins=code.instructions; constants=list(code.constants)
    targets={i.arg for i in ins if i.op in (Op.JUMP,Op.JUMP_FALSE)}
    out=[]; mapping={}; p=0
    while p<len(ins):
        mapping[p]=len(out)
        if p+2<len(ins) and p+1 not in targets and p+2 not in targets:
            a,b,c=ins[p:p+3]
            if a.op==b.op==Op.CONST and c.op==Op.BINARY and c.arg in ('plus','minus','times'):
                x,y=constants[a.arg],constants[b.arg]
                if type(x) is type(y) is int and max(x.bit_length(),y.bit_length())<=256:
                    v=binary(c.arg,x,y,c)
                    idx=next((j for j,z in enumerate(constants) if type(z) is int and z==v),None)
                    if idx is None: idx=len(constants); constants.append(v)
                    out.append(Instruction(Op.CONST,idx,c.line,c.column)); p+=3; continue
        out.append(ins[p]); p+=1
    out=[Instruction(i.op,mapping[i.arg],i.line,i.column) if i.op in (Op.JUMP,Op.JUMP_FALSE) else i for i in out]
    used=sorted({i.arg for i in out if i.op==Op.CONST}); remap={old:new for new,old in enumerate(used)}
    out=[Instruction(i.op,remap[i.arg],i.line,i.column) if i.op==Op.CONST else i for i in out]
    return verify(Bytecode(tuple(out),tuple(constants[j] for j in used)))
