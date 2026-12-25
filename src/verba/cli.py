"""Command-line interface and persistent interactive shell."""
import argparse
import sys
from pathlib import Path
from . import __version__
from .lexer import SyntaxFault
from .parser import parse
from .runtime import RuntimeFault
from .interpreter import Interpreter, ExecutionLimit
from .diagnostics import Diagnostics, format_fault

FAULTS = (SyntaxFault, RuntimeFault, ExecutionLimit, RecursionError, OverflowError, ValueError)

def positive(value):
    try: n = int(value)
    except ValueError: raise argparse.ArgumentTypeError('expected a positive integer') from None
    if n <= 0: raise argparse.ArgumentTypeError('expected a positive integer')
    return n

def repl(engine, read=input, write=print, error=None):
    error = error or write
    write(f'Verba {__version__} | exit to quit | blank line runs a block')
    pending = []
    while True:
        try: line = read('... ' if pending else 'verba> ')
        except EOFError: return 0
        except KeyboardInterrupt:
            pending.clear(); write('Cancelled'); continue
        if not pending and line.strip() == 'exit': return 0
        if not pending and not line.strip(): continue
        if pending and line.strip(): pending.append(line); continue
        if pending:
            source = '\n'.join(pending); pending.clear()
        elif line.split()[0] in ('if','while','repeat','for','define','try'):
            pending.append(line); continue
        else: source = line
        try: engine.run(source)
        except FAULTS as exc: error(str(exc))
        except KeyboardInterrupt: error('Cancelled')

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "studio":
        from .studio import main as studio_main
        studio_main(); return 0
    if argv and argv[0] == "native":
        from .native import main as native_main
        return native_main(argv[1:])
    if argv and argv[0] == "vm":
        from .vm import main as vm_main
        return vm_main(argv[1:])
    if argv and argv[0] == "compile":
        from .bytecode import main as compile_main
        return compile_main(argv[1:])
    if argv and argv[0] in ("format","lint","lsp"):
        from .tooling import main as tooling_main
        return tooling_main(argv[0],argv[1:])
    if argv and argv[0] == 'test':
        from .testing import main as test_main
        return test_main(argv[1:])
    if argv and argv[0] == 'package':
        from .packages import main as package_main
        return package_main(argv[1:])
    p = argparse.ArgumentParser(prog='verba', description='Run English source code.')
    p.add_argument('file', nargs='?', help='source file, or - for standard input')
    p.add_argument('--version', action='version', version=f'Verba {__version__}')
    p.add_argument('--check', action='store_true', help='check syntax without execution')
    p.add_argument('--max-steps', type=positive, default=100000, help='AST node budget per run (default 100000)')
    p.add_argument('--allow-native', action='store_true', help='enable allowlisted native calls')
    p.add_argument("--file-root", help="enable file access within this existing workspace")
    p.add_argument("--allow-network", action="store_true", help="enable loopback networking")
    p.add_argument("--allow-os", action="store_true", help="enable OS operations")
    p.add_argument("--allow-executable", action="append", default=[], help="approve an executable path (trusted programs only)")
    p.add_argument("--profile", action="store_true", help="report AST execution counts")
    p.add_argument("--stack-trace", action="store_true", help="show Verba call sites on failure")
    p.add_argument("--log-level", choices=("debug","info","warn","error","off"), default="off")
    p.add_argument("--module-root", help="enable imports within this existing directory")
    args = p.parse_args(argv)
    if args.check and args.file is None: p.error('--check requires a source file')
    diagnostics = Diagnostics(args.profile, args.log_level, lambda msg: print(msg,file=sys.stderr))
    engine = Interpreter(diagnostics=diagnostics, max_steps=args.max_steps, allow_native=args.allow_native, file_root=args.file_root, allow_network=args.allow_network, allow_os=args.allow_os, executables=args.allow_executable, module_root=args.module_root)
    if args.file is None: return repl(engine, error=lambda msg: print(msg,file=sys.stderr))
    try:
        if args.file == '-': source = sys.stdin.read(1048577)
        else:
            with Path(args.file).open('rb') as f: source = f.read(1048577).decode('utf-8')
        if len(source.encode('utf-8'))>1048576: raise ValueError('Source size limit exceeded')
        if args.check: parse(source); print('Syntax OK')
        else: engine.run(source)
    except (OSError, UnicodeError, *FAULTS) as exc:
        print(f'{args.file}: {format_fault(exc) if args.stack_trace else exc}', file=sys.stderr); return 1
    except KeyboardInterrupt: return 130
    finally:
        if args.profile and not args.check: print(diagnostics.report(),file=sys.stderr)
    return 0
