# Verba 0.1.0-dev53

Current release contract: [docs/release49.md](docs/release49.md). The remaining sections are chronological development notes; older status statements may be superseded.
A deterministic English-syntax language, implemented with a custom scanner, Pratt parser, AST interpreter, dynamic array, stack and hash table. Python 3.12+ required; tested on 3.13.5. No external runtime dependencies.

## Run locally
PowerShell: `$env:PYTHONPATH = 'src'` (Unix: `export PYTHONPATH=src`).

```
python -m unittest discover -s tests -v
python -c "from pathlib import Path; from verba.interpreter import run; run(Path('examples/collections.vrb').read_text())"
```
Expected example output: `[1, 2, 3, 4, 5]` then `3`.

Batch 06 adds mutable lists and text-keyed maps, indexing, length, append, put, snapshot for-each, and runtime try/catch/raise. Includes bubble sort and linear search written in Verba. 115 tests passed, including 91 existing tests (one obsolete unsupported-list assertion removed). See docs/specification.md and grammar.ebnf. Batch 07 CLI and REPL pending. No sandbox or execution quotas; Python allocation and primitive operations remain dependencies. Branding and license provisional.

## Batch 07: CLI and interactive shell

Requires Python 3.12+ (tested on 3.13.5). From this directory:

    python -m pip install .
    verba --version
    verba examples/collections.vrb
    verba --check examples/collections.vrb
    verba --max-steps 10000 examples/control.vrb
    verba

Without installation, set PYTHONPATH=src (PowerShell: `$env:PYTHONPATH = 'src'`) and use `python -m verba` instead. Use `exit` to leave the shell; enter a blank line to execute a multiline block. Variables persist between submissions. EOF discards an unfinished block. Syntax checking does not perform semantic validation. The default CLI budget is 100000 AST node visits per submission, not a time or memory sandbox. The library API remains unlimited unless max_steps is provided. Errors do not roll back prior mutations. Standard input source mode consumes stdin before execution, so ask cannot read further input in that mode. Packaging metadata is configured; installation has not been verified. No runtime dependencies.

Regression: 128 tests passed on Python 3.13.5.


## Batch 07.5 syntax additions (0.1.0.dev8)

Ordinary text ends at the newline: `say text Hello World`. Legacy `end text` remains recognized, including inside expressions; consequently that exact standalone phrase is reserved in text. `say join text Hello with name` splits at the first standalone ` with ` when no legacy delimiter occurs; use a separate text variable to include `with` in the prefix. Join inserts one space and uses normal display formatting. `square of 5 plus 1` means `(square of 5) plus 1`; use `square of group 5 plus 1 end group` for a compound argument. Multiargument calls retain explicit delimiters. Lists may omit `end list` at the newline; use explicit delimiters for nested or embedded lists to avoid ambiguity. `empty map`, `empty list`, `increase x by 1`, and `decrease x by 1` are supported. Numeric updates require an existing numeric variable. Existing syntax is retained; this is not a full punctuation-free grammar redesign. See examples/short.vrb.

## Batch 08 (0.1.0.dev9)
Runtime type inspection, optional checked local declarations, constants and explicit casts. Run `python -m verba examples/types.vrb` with `PYTHONPATH=src`. See specification for limitations. Expanded roadmap: advanced operators next; release postponed until broader language capabilities are implemented and verified.

## Batch 09 (0.1.0.dev10)
Advanced operators, value matching and lazy conditional expressions. Run `PYTHONPATH=src python -m verba examples/operators.vrb` on POSIX, or set `$env:PYTHONPATH = 'src'` first in PowerShell. All 176 unittest cases passed (161 previous plus 15 new). See specification for precedence, limits and matching semantics. Full structural pattern matching is deferred.

## Batch 10 (0.1.0.dev11): Advanced functions
Typed parameters and returns, named arguments, call-time defaults, rest arguments, explicit overload declarations and newline-terminated calls. See examples/advanced_functions.vrb.
Defaults execute in the callee lexical scope in parameter order, only for omitted arguments. Rest collects positional values in a fresh custom Array; its annotation constrains each element, not subsequent mutations. Named arguments follow positional arguments and cannot name rest. Argument expressions evaluate once in caller order before binding. Overload selection ranks exact matches, then number matches, then nonvariadic signatures, then fewer defaults; ties fail. Duplicate type/rest signatures fail. Ordinary define still replaces a local binding; overload explicitly extends a local function. Return types are checked even on implicit return. Types are runtime checked. Default expressions containing and/or need explicit group delimiters. Nested calls still require end call to disambiguate. New keywords default, returns, rest, overload are reserved. No compile-time dispatch or static type checking.
Verification: 189 unittest cases passed (176 prior, 13 new including negative subcases); version assertion updated.

## Batch 11 (0.1.0.dev12): Functional programming
Run `python -m verba examples/functional.vrb` with `PYTHONPATH=src`. Supports lambdas, function types, lexical closures, transform/select/fold, composition and first-argument partial application. See specification for semantics and limitations.

## Batch 12: advanced collections

See `examples/advanced_collections.vrb`. Tuples and records are shallow immutable; sets are insertion-ordered, scalar/enum-only and use linear membership. Ranges are inclusive, default step 1, explicit negative step for descending sequences, and capped at 100000 elements. Enum declarations bind a constant namespace; members are nominal values accessed using `item`. Unpack assigns list/tuple elements atomically after validating local types and constants. `equals` now compares list/map/tuple/record contents with cycle-safe pair traversal; `same as` retains identity. Map/record equality ignores key order. Set equality ignores insertion order. Functional operators still accept lists only. New reserved words may require renaming old identifiers. Nested literals may require explicit end delimiters. Collection operations are not fully metered by the execution budget.

## Batch 13: iterators and generators

Run `python -m verba examples/iterators.vrb` with `src` on PYTHONPATH.
Generators use `generate` and `yield`; iterator expressions include `iterate`,
`advance`, `exhausted`, `collect`, `take N of`, `skip N of`, `chain A with B`,
`zip A with B`, `enumerate`, and `comprehend expression for name in source where condition`.
See the specification for semantics and limitations.

## Batch 14: Advanced exceptions
`throw Category with expression` raises a named category with a text message. `raise` and ordinary runtime faults use RuntimeError. `assert` requires a boolean and raises AssertionError when false. `catch as Category message` matches an exact category; legacy `catch message` catches all and binds message text. Catch-all must be last. At least one catch or finally is required. `trace` inside a handler prints the fault location and recorded ordinary function call sites, innermost first. `finally` executes on ordinary completion, runtime faults, return, break and continue; cleanup can override a pending outcome. Execution limits remain uncatchable and may prevent cleanup. Finally in generators is deliberately rejected pending safe generator lifecycle support. No exception objects, inheritance, explicit resource handles or complete generator traces yet. New keywords are reserved.

## Batch 15: objects
Classes declare fields (`let`, typed `let`, `constant`) and ordinary `define` methods. `new ClassName` evaluates field initializers in declaration order for each instance, with `self` bound. Read `objectName field`, assign `let objectName field be expression`, call `call objectName method with argument`, or store a bound method as a function. Fields must already exist; typed and constant restrictions apply. Class names are constant bindings. Object equality is identity-based. `object` and `class` are generic runtime types. See `examples/objects.vrb`.

Limitations: no constructors, inheritance, access modifiers, static members, method overload declarations, generator methods, class-specific type annotations or chained member paths yet. Mutable values explicitly shared via outer bindings remain shared. New reserved words: class, object, new, self.

## Batch 16: constructors and static members

Constructors use `constructor with age as integer default 19` and may be overloaded by parameter type/arity. `new Person with 20` accepts positional or named arguments; nested argument-bearing creation requires `end new`. Constructors return nothing. Static fields and methods use `static let`, `static constant`, or `static define` and are accessed through the class name. Static fields initialize once, before the class binding is published. Instance fields initialize before constructor execution. Failed construction does not assign the target binding; external side effects are not rolled back. Explicit disposal, finalizers and inheritance are deferred. Static members are not accessible through instances.

## Batch 17: Encapsulation
Public (default), private and protected modifiers on fields and methods, including static members. Private and protected access is checked against the lexical declaring class, not the caller. Protected subclass access awaits inheritance. Explicit getter/setter methods and constant fields provide controlled access; automatic properties and constructor visibility are not implemented. Access control is not a security sandbox; returned mutable values and bound methods can be shared. New modifiers are reserved words. Verified 293 unittest methods on the local Python runtime.

## Batch 18: single inheritance

Use `class Dog extends Animal` and `override speak` for dynamic dispatch. Inherited instance fields are initialized separately per object. Protected members are accessible from descendants; private members retain declaring-class access. Overrides require matching parameter names, types, optionality, rest flags, return type and visibility. Ancestor constructors are invoked without arguments, oldest first, after field initialization. Required ancestor constructor arguments, explicit parent calls, inherited static access, multiple inheritance and field shadowing are not supported. See examples/inheritance.vrb and tests/test_inheritance.py.

## Batch 19: Abstraction

`abstract class`, `abstract methodName returns string`, `interface`, `trait`, `implements` and `uses` introduce declaration-time contract checks. Multiple interfaces or traits use `next`. See `examples/abstraction.vrb`. Abstract classes, interfaces and traits cannot be instantiated. Trait methods are public instance methods; conflicting names are rejected. Contracts require matching parameter names, types, optionality, rest markers and return types. Abstract signatures cannot specify defaults. Interface inheritance, nominal interface type annotations, trait state and explicit conflict resolution are not implemented. Traits use the consuming class lexical environment. 311 unittest methods passed on the current host.

## Batch 20 (partial): generic functions

`define identity of type T with value as T returns T` infers T from arguments at runtime. `of type T as number` constrains T; `next U` adds another parameter. Repeated occurrences require identical runtime type categories. Return types are checked. Generic classes, typed collections, generic methods, local generic annotations and explicit type arguments are not implemented. Generic parameters cannot be optional or variadic. Object types are not distinguished by class in inference. `type` is newly reserved.

### Batch 20.5 (partial): generic methods
Instance and static methods support inferred generic parameters using the same syntax as generic functions. Generic class specialization, typed collections and generic contract methods remain pending.

### Batch 20.6: Generic classes

Declare `class Echo of type T` and instantiate with `new Echo of type integer`. Multiple parameters use `next`; built-in constraints use `as number` or another built-in type. Specializations are cached per template and type argument tuple. Field initializers must satisfy the specialized field type before constructors execute. Generic class inheritance, abstract classes and contracts are rejected. Typed collections and nominal constraints remain pending. Specialization is runtime AST substitution, not static compilation; nested declaration and exception-handler specialization is not fully supported. Static state is initialized lazily per specialization; direct template static access is unsupported.

## Batch 21
Typed lists (`list of type integer with 1 next 2`) and string-keyed maps (`map of type integer with text x end text holds 1 end map`) validate creation and mutation. Generic subclasses may extend specialized parents (`class Child of type U extends Base of type U`). Generic function constraints may name a class (`of type T as Base`); inference preserves concrete object class identity. Arithmetic methods named operatorPlus, operatorMinus, operatorTimes and operatorDivide dispatch on the left operand. `classof` reports class names; composition and explicit delegation use ordinary fields and methods. No automatic forwarding, generic interface constraints, nested parameterized types or full reflection. Parent constructors still take no explicit forwarded arguments.

### Batch 22: object semantics and OOP extensions
`copyof object` creates a shallow copy preserving field types and constants; nested objects remain shared. Ordinary assignment aliases objects. `dispose object` invokes an accessible `cleanup` method if present and invalidates subsequent member access; repeat disposal is a no-op. Cleanup is explicit, not GC-driven. `membersof object` lists public member names; `parents object` lists ancestor names. Generic classes can implement non-generic interfaces after specialization; generic functions can constrain arguments to explicitly implemented interfaces. Expanded left-hand operator methods include Minus, Times, Divide, FloorDivide, Mod, Power, Equals, Differs, Above, Below, AtLeast, AtMost, BitAnd, BitOr, BitXor, ShiftLeft, ShiftRight, Contains and Negative (prefix `operator`). Multiple inheritance, automatic delegation, parameterized interfaces, deep copying and manual memory allocation remain unsupported.

## Batch 23: reference and value semantics

`deepcopyof expression` copies objects, lists, maps, records, sets and tuples, preserving shared references and mutable cycles. Object field types and constants and collection element types are retained. Class and enum definitions retain identity; constructors and cleanup methods are not invoked. Disposed objects and executable values cannot be copied. Direct recursive tuples and tuple nesting beyond 64 levels are rejected. Copy traversal consumes execution steps.

`storageof expression` reports `value` for immutable scalars, `immutable reference` for tuples, ranges and enum members, and `reference` otherwise. This is a logical classification, not a physical memory layout or byte size. Tuples may contain mutable references. The runtime still uses Python-managed memory. Existing assignment and shallow `copyof` behavior is unchanged.

### Batch 24: allocation tracking
`memorylive` counts currently live weak-referenceable values observed by expression evaluation. `memorytotal` counts first observations of such values, not all physical allocations. `reclaim` invokes Python's process-wide cyclic garbage collector and reports the decrease in this interpreter's tracked live values. The ledger does not retain values strongly. Host allocation, automatic GC and finalization remain Python-managed; internal allocations not observed by expression evaluation are not counted.

### Batch 25: explicit scalar ownership

`own a be 5` creates an interpreter-local owned slot. `move a to b` invalidates the source. `borrow a` opens a shared loan for an indented block; `borrow mutable a` opens an exclusive loan. `readloan a` reads the scalar during a loan and `writeloan a be 7` requires an exclusive loan. Loans unwind on exceptions and control flow. This is dynamic checking, not static lifetime analysis. Owned names are separate from ordinary bindings and interpreter-global; reference values are deliberately rejected to avoid aliasing loopholes. No Rust-equivalent guarantees for ordinary values.

### Batch 26: bounded binary memory
`buffer N` allocates zeroed bytes (maximum 1 MiB per buffer). Within an `unsafe` block, `pointer b at offset` creates a bounded capability, `writebinary p with value at width` writes an unsigned little-endian integer, `readbinary p at width` reads it, and `freebuffer b` invalidates all its pointers. Widths are 1, 2, 4, or 8 bytes. `binarylength b` returns length. Existing records provide logical structures; native packed layouts and raw addresses are not implemented. Unsafe authorization is dynamically scoped; bounds and lifetime checks remain mandatory. Host allocation remains Python-managed.

### Batch 26.5: maintenance audit
`packbinary values with widths` and `unpackbinary buffer with widths` implement packed unsigned little-endian layouts without padding. Widths are 1, 2, 4 or 8 bytes. Both operations are bounds checked and do not require unsafe authorization. Additional operator dispatch regression coverage includes comparisons, membership, shifts and unary negation. 379 unittest methods passed on the current host. See docs/audit-26.5.md for outstanding work; historical batch notes above describe their original release state, not necessarily the current state.

## Batch 27: Native interoperability
Run `PYTHONPATH=src python -m verba --allow-native examples/native.vrb`.
Native calls use ctypes and fixed C ABI signatures for abs, sqrt, cos and pow.
Host opt-in and an unsafe block are both required. Arbitrary library loading,
callbacks, pointer arguments, custom ABI declarations and native structures are
not supported. Library discovery is platform-dependent; verified on Linux only.

### Batch 28: concurrency
`atomic 0` creates a shared integer; `atomicadd a with 1` updates it under a reentrant lock; `atomicread a` reads it. `synchronized a` guards an indented block. `spawn text say atomicadd shared with 7 end text with a` starts an isolated interpreter on a host thread with the atomic bound as `shared`. `awaitworker w` joins and returns captured output. Workers cannot spawn workers or use native calls or input. Maximum 16 worker starts per interpreter, 100000 steps per worker, five-second join timeout (not cancellation). No general shared objects, lock-free atomics, or guaranteed CPU parallelism. Join explicitly; workers are daemon threads.

### Batch 29: asynchronous workers and channels
`async SOURCE with SHARED` starts an isolated thread; `await WORKER` joins it and returns captured output. `channel CAPACITY` creates a bounded FIFO; `send CHANNEL with VALUE` and `receive CHANNEL` transfer scalar messages with one-second timeouts. `parallel SOURCES with SHARED` launches a list of source strings and joins in submission order. Shared capabilities are atomics or channels. No coroutine scheduler, cancellation or guaranteed CPU parallelism; worker limits from Batch 28 remain. Example: `examples/async.vrb`.

### Batch 30: numerical computing
`calculate text sqrt end text with list 81` returns 9.0. Supported operations: sqrt, sin, cos, tan, log, log10, exp, floor, ceil, abs, sum, mean, median, variance, stdev, min, max, populationvariance, pow, gcd, factorial (0–1000), dot, vectoradd, seed, random, randint, pi, e. Use an empty list for zero-argument operations. Trigonometry uses radians. Randomness is interpreter-local, seeded with zero initially, and not cryptographically secure. Uses Python standard-library math/statistics/random, not native numerical kernels. Matrices, complex numbers and arbitrary-precision floating-point are not implemented.

### Batch 31: Unicode and string operations
`stringop text upper end text with list text hello end text` returns HELLO.
Operations: upper, lower, casefold, trim, reverse, utf8length, codepoints, normalize (form then string), character, split, replace, startswith, endswith, find, regexmatch, regexsearch, regexfind, regexreplace (pattern, subject, literal replacement). Regex patterns are restricted to flat patterns with at most one quantifier, no groups, alternation, escapes or braces; pattern length 256 and subject length 4096. Unicode reversal is by code point, not grapheme. Uses Python standard libraries.

### Batch 32: workspace files and JSON
Use `--file-root PATH` to authorize an existing workspace. `fileop text OP end text with list ...` supports read, write, append, exists, mkdir, listdir, readlines, jsonencode and jsondecode. JSON does not require file permission. UTF-8 files and JSON are limited to 1 MiB; JSON nesting is limited to 64. Path checks reject traversal and resolved external symlinks, but are not an OS sandbox against concurrent filesystem changes or hard links. Persistent streams and binary file I/O are not implemented.

### Batch 33: dates and time
`timeop OP with ARGS` accepts an operation string and a list. Operations: now, today, elapsed (no arguments); sleep (0–1 seconds); leap (year); monthdays (year, month); weekday (ISO date, Monday=1); adddays (ISO date, integer days); daysbetween (two ISO dates); timestamp and utc (ISO datetime with offset); addseconds (offset datetime, integer seconds, UTC result). Wall clock operations are nondeterministic. Sleep is synchronous, not a recurring scheduler. See examples/time.vrb.

### Batch 34: Networking
Opt-in `--allow-network` enables loopback-only TCP request/reply and HTTP GET/POST via `netop`. Arguments are a list containing literal loopback address, port, and payload or HTTP path (plus POST body). HTTP returns a list of status and UTF-8 body. TCP reads one chunk, not a complete framed message. Socket timeouts are one second per blocking operation, not a total deadline. WebSockets, TLS, listening sockets and external networking are not implemented.

### Batch 35: cryptography
`cryptoop` supports SHA-256, SHA-512, SHA3-256, BLAKE2b, HMAC-SHA256, HMAC verification, OS-backed random hex and bounded integers, PBKDF2-HMAC-SHA256 and optional AES-256-GCM. Install `cryptography` to enable AES-GCM. Keys, salts and ciphertext use hex; plaintext is UTF-8. Encryption returns nonce (12 bytes) followed by ciphertext and authentication tag. No key storage or secret erasure is provided. PBKDF2 iteration range is 100000–1000000; choose a suitable policy for deployment. Random operations are nondeterministic. Do not treat this runtime as a security-audited system.

### Batch 36: SQLite
`dbop` accepts an operation name and argument list. `open`, `close`, `begin`, `commit`, `rollback`, `active` take empty lists. `execute` and `query` take SQL text and a list of bound scalar parameters. Execute returns rowcount (including -1 for DDL); query returns nested lists. One in-memory connection per interpreter; autocommit outside explicit transactions. ATTACH, DETACH and PRAGMA denied. SQL length, result rows and VM instruction budgets are bounded; these are not a complete resource sandbox. Explicit close recommended. Persistent databases, external drivers and connection pools are not implemented. SQL is embedded text and retains SQL punctuation.

### Batch 37: OS operations
`osop operation with arguments` supports system, architecture, pid, cpus, getenv, setenv, unsetenv and run. Enable with `--allow-os`. Environment starts empty and is interpreter-local. Run requires `--allow-executable PATH`, takes an absolute approved executable path and a list of string arguments, returns the exit code, discards output, and times out after two seconds. No shell is used. Approved executables are trusted host programs, not sandboxed; they can access host resources and spawn descendants. Do not approve general-purpose interpreters for untrusted source. No process handles, output capture, host environment import or descendant cleanup guarantees. Windows/macOS unverified.

### Batch 38: modules
Run `python -m verba --module-root examples/modules examples/modules/main.vrb`.
`import text math.vrb end text as math` binds a constant namespace; `export add` at module top level exposes a name. Read `math answer` or invoke `call math add with 35`. Modules execute once per interpreter, use isolated lexical environments, and share interpreter capabilities and execution budget. Imports are opt-in, root-relative, UTF-8 `.vrb` files; cycles, missing exports and duplicate aliases are rejected. Exported mutable values are shared, not immutable; no package resolution or sandbox guarantee. Limits: 128 modules, 32 active imports, 256 KiB per source.

## Batch 39: offline packages
Use `python -m verba package lock --project examples/packages --registry examples/packages/registry` and replace `lock` with `verify` to check the lock. Each project and registry package has a `verba.json` with name, exact three-component version and dependencies map. Registry layout is name/version. Resolution is dependency-first, rejects cycles and conflicting versions, and hashes manifests and Verba source files. No installation, remote registry, version ranges, signature verification or automatic import integration yet. Lock verification detects changes relative to a trusted lock, not publisher authenticity.

### Batch 40: source test runner
Run `python -m verba test examples/testing` (with `PYTHONPATH=src` if not installed). Recursively discovers `test_*.vrb` in sorted order. Each file gets a fresh interpreter, module imports rooted at the test directory, and a configurable `--max-steps` budget. Optional sibling `.input` files supply one mocked input per line; `.expected` files compare captured output exactly except for one final newline. Uncaught faults fail the case. No tests found or any failure returns exit status 1. Function replacement, coverage, fixtures with setup/teardown, and OS-level sandboxing are not implemented. Only input/output doubles are supported.

### Batch 41 diagnostics

Use `--profile --stack-trace --log-level info`. `log info with text Starting end text` writes to stderr. Profiling counts AST steps, not CPU time. No interactive debugger or module-aware traces. Avoid logging secrets.

### Batch 42: source tooling

`python -m verba format file.vrb` normalizes line endings, blank-line whitespace and final newline after parsing. `format file.vrb --check` checks without writing. Nonblank lines are preserved, including literal whitespace. `python -m verba lint file.vrb` reports syntax errors, long lines and unreachable statements following direct control transfers in ordinary blocks. `python -m verba lsp` starts a minimal JSON-RPC stdio language server supporting full document synchronization, diagnostics, keyword completion and formatting. No semantic completion, type checking, references, rename or editor extension yet. Analysis is not exhaustive (including exception handler bodies stored outside ordinary AST children). LSP interoperability with real editors remains unverified.

### Batch 43: bytecode compiler
`python -m verba compile examples/bytecode.vrb` writes a version 1 JSON-encoded `.vrbc` instruction stream. Add `--disassemble` for readable instructions. The stack instruction set includes CONST, LOAD, STORE, BINARY, UNARY, PRINT, JUMP, JUMP_FALSE, ASSERT and HALT. Jump operands are absolute instruction indices; conditional jumps consume a condition. Constants are indexed and type-sensitive. Source locations accompany instructions. The compiler supports scalar expressions, untyped assignments, assertions, output, if/else and while with break/continue. Unsupported constructs fail explicitly, including functions, typed declarations and short-circuit logic. No VM, bytecode loader, verifier or execution equivalence guarantee yet; existing AST interpreter remains the execution backend. JSON is an inspectable transport, not packed binary.

### Batch 44: Virtual machine

Compile with `python -m verba compile examples/bytecode.vrb`, verify with `python -m verba vm examples/bytecode.vrbc --verify`, and execute with `python -m verba vm examples/bytecode.vrbc`. The VM dispatches all ten version-1 opcodes directly, reusing scalar runtime operations but not AST execution. Verification checks operand types, jump targets, constant indices and reachable stack depths. Default budget: 100,000 instructions; maximum stack depth: 4,096; file limit: 4 MiB. The VM is not a security sandbox: scalar operations can still consume substantial resources. Functions, collections, classes and other unsupported compiler constructs remain interpreter-only. Python remains the host runtime.

### Batch 45: optional bytecode optimization
`python -m verba compile examples/bytecode.vrb --optimize` folds bounded integer addition, subtraction and multiplication, relocates jumps and removes unused constants. Both input and output bytecode are verified. One pass only; no floating point folding, dead-code elimination, JIT or native optimization. Instruction budgets count optimized instructions, so budget exhaustion can differ. Benchmark with `PYTHONPATH=src python benchmarks/optimizer.py`.

### Batch 46: experimental native compilation

`python -m verba native examples/bytecode.vrb -o program` generates C and invokes `cc` (GCC/Clang-compatible). Run `./program` without Python or Verba installed. `--emit-c` writes C instead; `--optimize` enables bytecode optimization. Supports bounded signed 64-bit integers, booleans, variables, arithmetic plus/minus/times, comparisons, negation, branching, loops, assertions and printing. Overflow fails instead of using arbitrary precision. Unsupported instructions/constants fail compilation. Default 100000 instruction budget. Native output is host-specific and may depend on system libc; no Windows/macOS validation. Full language support remains interpreter-only. This is not a security sandbox.

### Batch 47: resource hardening
Scalar arithmetic limits integers to one million bits for multiplication, shifts and ordinary arithmetic results; concatenation is limited to 1,048,576 characters. VM constants have matching individual limits. CLI source input is capped at 1 MiB, directory listings at 4096 entries, and native variable slots at 4096. These are partial resource controls, not a security sandbox. Existing permission checks remain in place. Approved executables are trusted; filesystem race protection, total heap quotas, descendant cleanup and Windows/macOS verification remain outstanding. The OS timeout is unchanged.

### Batch 48: integration verification
Run `python -m unittest discover -s tests -p test_integration48.py -v` after installing the package. Fixed seeds 4801–4804 cover arithmetic, loops, malformed opcodes, truncated JSON and native parity. The GitHub Actions matrix configures Linux, Windows and macOS with Python 3.12 and 3.13; it has not been executed remotely. Native tests require a compatible `cc` on PATH and may skip without it. This is bounded randomized testing, not exhaustive fuzzing or a security audit.

## 0.1.0rc1 / Verba Studio
Run `verba studio` or `verba-studio` after installation. Requires Tk 8.6 and a desktop display (on some Linux distributions install python3-tk). Open a project folder, edit .vrb files, check, format and run the current buffer. F5 runs, Ctrl+S saves. Runs use a separate interpreter process with host permissions disabled, no interactive input, and a ten-second timeout. Not a security sandbox. Single editor buffer, lexical highlighting, no debugger or full LSP integration yet. Windows/macOS remain unverified. Release candidate only; stable release requires cross-platform verification and resolution of outstanding issues. No license selected.
