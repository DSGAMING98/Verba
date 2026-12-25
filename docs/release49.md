# Verba 0.1 development release: current contract
The executable parser and regression tests are authoritative. specification.md is a chronological design record, not a single normative grammar. The root grammar covers the early language through batch 19; docs/grammar.ebnf is a later extension fragment. Neither is a complete formal grammar. Do not interpret historical pending-feature notes as current status.

## Syntax and semantics
UTF-8 source, ASCII case-sensitive identifiers, lowercase reserved keywords, four-space indentation, one statement per line. Text may end at newline or explicit end text; explicit delimiters remain necessary in ambiguous compound expressions. Numeric decimals use point; negative uses negative. No mandatory punctuation for ordinary statements. See examples/short.vrb and the lexer/parser for exact precedence and contextual delimiters. Syntax acceptance does not imply runtime validity.

## Backend contract
Interpreter: broadest support, dynamic runtime types, functions, classes, collections, modules and opt-in host operations. VM: scalar subset, ten version-1 opcodes, verified JSON bytecode, optional integer folding. Native: restricted integer/boolean subset, signed 64-bit arithmetic with overflow faults, host C compiler required at build time, system libraries at runtime. No claim of complete parity. All backends have partial resource controls, not a sandbox. Windows/macOS CI configured but not verified.

## Install and verify
Python 3.12+; install the wheel with python -m pip install PATH_TO_WHEEL. Run verba --version and verba examples/hello.vrb from the source archive. For development run PYTHONPATH=src python -m unittest discover -s tests -q. Optional cryptography is needed for AES-GCM; C compiler cc is needed for native builds. No license has been selected; do not assume open-source redistribution rights. No package registry publication is implied.

## Benchmark
Run PYTHONPATH=src python benchmarks/backends.py. Seven samples per backend, median wall time, output checked on every run. AST includes parsing, VM excludes compilation but includes verification, native includes process startup and excludes compilation. Single scalar loop workload, not a general performance ranking.
Linux-6.18.64-x86_64-with-glibc2.41 3.13.5
AST (includes parsing): 54.965 ms median
VM optimize=False: 24.183 ms median
VM optimize=True: 25.980 ms median
Native (includes process startup): 1.379 ms median
