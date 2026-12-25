"""Ahead-of-time C lowering for bounded integer and boolean bytecode."""
from .bytecode import Op, compile_source, CompileError
from .vm import verify

HEADER = r'''#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdlib.h>
typedef struct { int64_t n; int t; } V;
static void fail(const char *s){fprintf(stderr,"Native runtime: %s\n",s);exit(1);}
static V integer(int64_t n){return (V){n,1};}
static V boolean(int n){return (V){n,2};}
static int truth(V v){if(v.t!=2)fail("Expected a boolean");return v.n!=0;}
static V load(V v){if(!v.t)fail("Undefined variable");return v;}
static V bin(int op,V a,V b){
 int64_t n=0;
 if(op==3||op==4)return boolean((a.t==b.t&&a.n==b.n)==(op==3));
 if(a.t!=1||b.t!=1)fail("Expected integers");
 switch(op){
 case 0: if(__builtin_add_overflow(a.n,b.n,&n))fail("Integer overflow");break;
 case 1: if(__builtin_sub_overflow(a.n,b.n,&n))fail("Integer overflow");break;
 case 2: if(__builtin_mul_overflow(a.n,b.n,&n))fail("Integer overflow");break;
 case 5:return boolean(a.n>b.n);case 6:return boolean(a.n<b.n);
 case 7:return boolean(a.n>=b.n);case 8:return boolean(a.n<=b.n);
 default:fail("Invalid operator");}
 return integer(n);
}
static V neg(V v){return bin(1,integer(0),v);}
static void show(V v){if(v.t==2)puts(v.n?"true":"false");else printf("%" PRId64 "\n",v.n);}
'''
OPS=('plus','minus','times','equals','differs','above','below','at least','at most')
def emit_c(code,max_steps=100000):
    verify(code)
    if type(max_steps) is not int or not 0<max_steps<2**63: raise CompileError('Invalid native budget')
    for v in code.constants:
        if type(v) not in (int,bool) or not -(2**63)<v<2**63: raise CompileError('Native constants require bounded integers or booleans')
    names={n:i for i,n in enumerate(sorted({x.arg for x in code.instructions if x.op in (Op.LOAD,Op.STORE)}))}
    if len(names)>4096: raise CompileError('Native variable limit exceeded')
    lines=[HEADER,f'int main(void){{ V s[4096], vars[{max(1,len(names))}]={{0}}, a,b; int sp=0; uint64_t steps=0; goto L0;']
    for pc,i in enumerate(code.instructions):
        op,x=i.op,i.arg
        lines.append(f'L{pc}: if(++steps>UINT64_C({max_steps}))fail("Instruction budget exceeded");')
        if op==Op.CONST:
            v=code.constants[x]; expr=f'boolean({int(v)})' if type(v) is bool else f'integer(INT64_C({abs(v)}))' if v>=0 else f'integer(-INT64_C({abs(v)}))'; stmt=f's[sp++]={expr};'
        elif op==Op.LOAD: stmt=f's[sp++]=load(vars[{names[x]}]);'
        elif op==Op.STORE: stmt=f'vars[{names[x]}]=s[--sp];'
        elif op==Op.BINARY and x in OPS: stmt=f'b=s[--sp];a=s[--sp];s[sp++]=bin({OPS.index(x)},a,b);'
        elif op==Op.UNARY and x in ('negative','not'): stmt='s[sp-1]=neg(s[sp-1]);' if x=='negative' else 's[sp-1]=boolean(!truth(s[sp-1]));'
        elif op==Op.PRINT: stmt='show(s[--sp]);'
        elif op==Op.ASSERT: stmt='if(!truth(s[--sp]))fail("Assertion failed");'
        elif op==Op.JUMP: stmt=f'goto L{x};'
        elif op==Op.JUMP_FALSE: stmt=f'if(!truth(s[--sp]))goto L{x};'
        elif op==Op.HALT: stmt='return 0;'
        else: raise CompileError(f'Unsupported native instruction {op.name} {x}')
        lines.append(stmt)
    return '\n'.join(lines)+'\n}\n'

def main(argv):
    import argparse, subprocess, tempfile, shutil, sys
    from pathlib import Path
    from .lexer import SyntaxFault
    p=argparse.ArgumentParser(prog='verba native');p.add_argument('file');p.add_argument('-o','--output',required=True);p.add_argument('--emit-c',action='store_true');p.add_argument('--optimize',action='store_true');a=p.parse_args(argv)
    try:
        source=Path(a.file); target=Path(a.output)
        if source.resolve()==target.resolve(): raise CompileError('Output cannot overwrite source')
        c=emit_c(compile_source(source.read_text(encoding='utf-8'),a.optimize))
        if a.emit_c: target.write_text(c,encoding='utf-8')
        else:
            cc=shutil.which('cc')
            if not cc: raise CompileError('C compiler cc required')
            with tempfile.TemporaryDirectory(dir=target.absolute().parent) as d:
                f=Path(d)/'program.c'; out=Path(d)/'program';f.write_text(c,encoding='utf-8')
                subprocess.run([cc,'-std=c11','-O2',str(f),'-o',str(out)],check=True,timeout=60)
                out.replace(target)
        print(target);return 0
    except (OSError,ValueError,SyntaxFault,subprocess.SubprocessError) as e: print(e,file=sys.stderr);return 1
