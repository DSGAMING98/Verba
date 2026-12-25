"""Repeatable end-to-end execution benchmark; native includes process startup."""
import shutil, subprocess, tempfile, sys, platform
from pathlib import Path
from statistics import median
from time import perf_counter
from verba.interpreter import Interpreter
from verba.bytecode import compile_source
from verba.vm import VM
from verba.native import emit_c
SOURCE='let x be 0\nwhile x below 5000\n    increase x by 1 plus 1\nsay x\n'
def measure(name, run):
    times=[]
    for _ in range(7):
        start=perf_counter(); result=run(); times.append(perf_counter()-start)
        assert result==['5000'], (name,result)
    print(f'{name}: {median(times)*1000:.3f} ms median')
def main():
    print(platform.platform(),sys.version.split()[0])
    def ast():
        out=[]; Interpreter(output_fn=out.append).run(SOURCE); return out
    measure('AST (includes parsing)',ast)
    for opt in (False,True):
        code=compile_source(SOURCE,opt)
        def vm():
            out=[]; VM(out.append).run(code); return out
        measure(f'VM optimize={opt}',vm)
    cc=shutil.which('cc')
    if cc:
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'main.c'; exe=Path(d)/'main.exe'; c.write_text(emit_c(compile_source(SOURCE,True)))
            subprocess.run([cc,'-std=c11','-O2',str(c),'-o',str(exe)],check=True,timeout=60)
            measure('Native (includes process startup)',lambda: subprocess.check_output([str(exe)],text=True,timeout=10).splitlines())
    else: print('Native skipped: cc unavailable')
if __name__=='__main__': main()
