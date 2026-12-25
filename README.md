<div align="center">

# VERBA

### Write in English. Execute with precision.

A deterministic, English-first programming language and local development environment.

![Release](https://img.shields.io/badge/release-0.1.0--rc1-6366f1) ![Python](https://img.shields.io/badge/bootstrap-Python%203.12%2B-3776AB) ![Extension](https://img.shields.io/badge/source-.vrb-14b8a6) ![AI](https://img.shields.io/badge/AI%20dependency-none-16a34a)

[Get started](#get-started) · [Verba Studio](#verba-studio) · [Architecture](#architecture) · [Development archive](archives/)

</div>

## Why Verba?

Verba explores a different approach to programming: explicit English keywords, indentation-based blocks, deterministic execution and minimal mandatory punctuation. It is a programming language, not a natural-language AI prompt engine. Programs are parsed according to a defined syntax and execute locally.

```text
let answer be 40 plus 2
say answer
```

Output: `42`.

## Get started

Install Python 3.12 or newer, with Tkinter for the desktop IDE. From the repository root:

```sh
python -m pip install .
verba --version
verba examples/bytecode.vrb
verba-studio
```

On Windows, double-click `Launch-Studio.bat` after extracting the repository, or use `python -m verba studio` after installation. On Linux, Tkinter may require a separate OS package. If a launcher fails, run it from a terminal to see the error. The Windows launcher has not been independently tested.

A prebuilt [RC1 wheel](dist/verba_bootstrap-0.1.0rc1-py3-none-any.whl) and [checksums](dist/SHA256SUMS) are included.

## Verba Studio

The initial desktop IDE provides a project explorer, editor, lexical syntax highlighting, line numbers, file operations, formatting, diagnostics and a run/stop console. It uses Tkinter and the same Verba engine as the CLI. Multiple tabs, interactive input, advanced completion and debugging are future work.

## Architecture

```mermaid
flowchart TD
    S[Verba source .vrb] --> L[Custom lexer and parser]
    L --> A[Abstract syntax tree]
    A --> I[AST interpreter]
    A --> C[Bytecode compiler]
    C --> O[Optional optimizer]
    O --> V[Bytecode verifier and VM]
    O --> N[C code generator]
    N --> E[Native executable via C compiler]
```

| Component | Current scope |
|---|---|
| Interpreter | Broadest language support, Python-hosted |
| Compiler and VM | Scalar arithmetic, variables and control flow subset |
| Native backend | Restricted signed 64-bit integer and boolean subset; compatible C compiler required |
| Tooling | Formatter, linter, basic LSP, local dependency locking and tests |

```sh
verba compile examples/bytecode.vrb --optimize
verba vm examples/bytecode.vrbc
verba native examples/bytecode.vrb -o program
verba lint examples/bytecode.vrb
verba lsp
```

## Verification and performance

The Batch 50 release report recorded 520 passing tests on Linux. Reproduce locally with `python -m unittest discover -s tests -v` after installation. Windows and macOS CI are configured but not independently verified. The intermittent OS subprocess timeout remains a known risk.

Batch 49 recorded median times of 54.965 ms (AST), 24.183 ms (VM), 25.980 ms (optimized VM), and 1.379 ms (native) for one scalar loop workload. AST includes parsing, VM excludes compilation, native includes process startup but excludes compilation. These are not general language speed claims.

## Documentation and history

- [Release contract](docs/release49.md)
- [Language specification](docs/specification.md)
- [Bytecode specification](docs/bytecode.md)
- [Development history](docs/development-history.md)
- [Examples](examples/)
- [Historical batch archives](archives/)

## Release status

**0.1.0 RC1** is a release candidate, not a stable production release. The compiler and native backend do not yet cover the full language. Historical grammar files are incomplete. Verba is not a security sandbox for arbitrary untrusted code. No license has been selected; no open-source license grant is implied. No PyPI publication is claimed.