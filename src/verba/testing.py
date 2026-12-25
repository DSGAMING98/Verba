"""Isolated source-file tests with deterministic input/output doubles."""
import argparse
from pathlib import Path
from .interpreter import Interpreter, ExecutionLimit
from .lexer import SyntaxFault
from .runtime import RuntimeFault

def run_case(path, root, steps=100000):
    output=[]
    try:
        source=path.read_text(encoding='utf-8')
        if len(source.encode('utf-8'))>262144: raise ValueError('Source too large')
        fixture=path.with_suffix('.input')
        inputs=iter(fixture.read_text(encoding='utf-8').splitlines() if fixture.exists() else [])
        def read(prompt=''):
            try: return next(inputs)
            except StopIteration: raise ValueError('Mock input exhausted') from None
        engine=Interpreter(input_fn=read,output_fn=lambda v: output.append(str(v)),max_steps=steps,allow_workers=False,module_root=root)
        engine.run(source)
        expected=path.with_suffix('.expected')
        if expected.exists() and '\n'.join(output)!=expected.read_text(encoding='utf-8').removesuffix('\n'):
            raise ValueError('Output differs from expected fixture')
        return True,''
    except (OSError,ValueError,SyntaxFault,RuntimeFault,ExecutionLimit,RecursionError,OverflowError) as exc:
        return False,str(exc)

def main(argv):
    p=argparse.ArgumentParser(prog='verba test')
    p.add_argument('directory'); p.add_argument('--max-steps',type=int,default=100000)
    a=p.parse_args(argv)
    if a.max_steps<=0: p.error('positive step limit required')
    root=Path(a.directory).resolve()
    if not root.is_dir(): p.error('test directory required')
    paths=sorted(x for x in root.rglob('test_*.vrb') if x.is_file() and x.resolve().is_relative_to(root))
    if not paths: print('No tests found'); return 1
    failures=0
    for path in paths:
        ok,detail=run_case(path,root,a.max_steps)
        failures+=not ok
        print(f"{'PASS' if ok else 'FAIL'} {path.relative_to(root)}"+(f': {detail}' if detail else ''))
    print(f'{len(paths)-failures}/{len(paths)} passed')
    return int(bool(failures))
