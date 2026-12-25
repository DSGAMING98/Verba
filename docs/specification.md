# Language specification 0.1 draft
Historical design record: see release49.md for the current release contract. Earlier pending-feature statements are not current status.
Source is UTF-8, with ASCII English identifiers (letters followed by letters or digits), case-sensitive identifiers and lowercase reserved words. Four spaces per indentation level; tabs rejected. Blank lines ignored. No mandatory punctuation. One statement per line. Comments start with `note` at statement start. Numbers use digits; decimal values use `point` followed by digits. Negative values use `negative`. Text literals use `text` and terminate with `end text`; the delimiter cannot appear unescaped inside a literal in this draft. Whitespace inside text is preserved. Keywords are reserved and cannot be identifiers.

## Semantics
`let` creates or updates a binding in the current scope. Lookup searches enclosing lexical scopes. Functions capture lexical environments; arguments are evaluated left to right. Return exits the current function; absent return yields nothing. Arity must match. `call NAME with ... end call` explicitly delimits arguments; zero arguments use `call NAME end call`. `group ... end group` overrides precedence. Arithmetic precedence: unary, times/divided by/mod, plus/minus, comparisons, not, and, or. Binary operators associate left; comparisons cannot chain. Boolean operations short-circuit and require booleans. Conditions require booleans. Integer arithmetic is arbitrary precision initially; decimal arithmetic uses binary floating point. Division returns a float; division by zero is an error. No implicit text/number coercion. Equality compares same-type values, with numeric int/float comparison allowed; collections compare structurally. Ordering is numeric or text only. `ask` reads text; `number of` converts numeric text or raises an error. `say` prints a value followed by newline.

Lists are mutable, zero-indexed; negative indices rejected. Maps have text keys, unique keys, insertion order. List iteration is in index order; map iteration yields keys in insertion order. Mutation during iteration is an error. `repeat` requires a nonnegative integer evaluated once. `while` reevaluates its condition. `break` and `continue` require a loop in the current function. `try` catches language runtime errors, not host failures; `catch` optionally binds the diagnostic text. `raise` requires text. No implicit filesystem/network access. Runtime limits and sandboxing are future work.

## Implementation plan
Batch 01: grammar and custom containers. Batch 02: scanner, indentation tokens, parser and AST. Batch 03: values, expression evaluation, bindings. Batch 04: control flow. Batch 05: functions and recursion. Batch 06: collections and errors. Batch 07: CLI and REPL. Batch 08: integration and regression testing. Python allocation, strings, integers and primitive operations are bootstrap dependencies. Custom containers use Python lists as backing storage, not as substitutes for their own algorithms. No eval/exec or parser generators.

## Open decisions
Name, extension and license are not final. Text delimiter escaping, Unicode identifiers, numeric precision, module system and resource limits need further design. Grammar is a draft, not parser-verified yet.

## Batch 02 implementation notes
The scanner discards whole-line notes before indentation processing; notes are not AST statements. A suite must contain an actual statement. The final `times` on a repeat header is a delimiter, not multiplication. In `put`, bare `at` separates expressions, whereas `at least` and `at most` are comparisons. Empty text is `text end text`. AST construction is implemented; semantic checks and execution remain pending.

## Batch 03 implementation notes
Scalar execution is implemented. Text plus text concatenates without inserting spaces. Numeric conversion accepts ASCII signed integer or decimal text (surrounding whitespace permitted), or an existing numeric value. Nonfinite floating results are rejected. The interpreter retains bindings across run calls; syntax is parsed completely before execution, but runtime failures do not roll back earlier statements. Unsupported AST nodes raise a positioned runtime fault if reached. Host integer conversion limits, recursion limits and memory management still apply. No sandbox or resource quotas yet.

## Batch 04 implementation notes
Conditional branches are evaluated in order and only the first matching suite executes. Conditions must be boolean. Repeat counts are evaluated once and must be nonnegative integers (booleans and floats excluded). While conditions are reevaluated before each iteration. Blocks do not create lexical scopes. Break and continue use internal control-transfer signals caught by the nearest loop; loop depth is restored even on runtime faults. Invalid transfers are checked when reached, not statically. Function-local loop boundaries will be implemented with functions in Batch 05. For-each remains pending until collections. No execution budget is enforced.

## Batch 05 implementation notes
Functions capture their defining environment by reference. Calls evaluate arguments left to right in the caller scope after validating the target and arity. Parameters and assignments bind in the local scope. Functions may be returned and assigned to names, including closures. Duplicate parameters and invalid returns are rejected when executed. The custom Stack holds caller environments and loop depth; a finally block restores them even on failure. Function calls reset loop depth, so break and continue cannot escape into a caller. Default maximum active call depth is 64; Python recursion may impose a lower effective limit for deeply nested expressions. Host recursion errors during function bodies become positioned runtime faults. This is not a general execution budget or sandbox. Function equality currently uses identity. Collections and language-level exception handling remain pending.

## Batch 06 execution semantics
Lists use the custom Array; maps use the custom HashTable with text keys and insertion order. Indexing is zero-based, nonnegative and integer-only; text indexing is read-only. Map duplicate keys overwrite earlier values. Assignment aliases mutable collections; equality of collections is identity-based. `length of` accepts an atom (use group for compound expressions). `append` mutates lists; `put` updates an existing list index or inserts/updates a map key. For-each iterates a shallow snapshot of list elements, map keys or text characters; the loop variable is bound in the current scope. `try` catches RuntimeFault only, optionally binding its message as text; syntax faults and internal return/break/continue signals are not caught. `raise` requires text. Cyclic display uses a cycle marker. No deletion, slicing, structural equality, integer division, resource quotas or independent memory manager yet.

## Batch 07 execution interface

The CLI accepts a UTF-8 file or standard input (`-`), syntax-only checking, version display and a positive AST step budget. The default CLI budget is 100000 node visits; the embedding API defaults to unlimited. Exhaustion is a host-side exception, not catchable by Verba try/catch. Each run resets the counter. This is not a memory, time, or I/O sandbox. The REPL preserves bindings across submissions and uses a blank line to submit compound statements. Syntax checks do not validate runtime names or types.


## Batch 07.5 syntax additions (0.1.0.dev8)

Ordinary text ends at the newline: `say text Hello World`. Legacy `end text` remains recognized, including inside expressions; consequently that exact standalone phrase is reserved in text. `say join text Hello with name` splits at the first standalone ` with ` when no legacy delimiter occurs; use a separate text variable to include `with` in the prefix. Join inserts one space and uses normal display formatting. `square of 5 plus 1` means `(square of 5) plus 1`; use `square of group 5 plus 1 end group` for a compound argument. Multiargument calls retain explicit delimiters. Lists may omit `end list` at the newline; use explicit delimiters for nested or embedded lists to avoid ambiguity. `empty map`, `empty list`, `increase x by 1`, and `decrease x by 1` are supported. Numeric updates require an existing numeric variable. Existing syntax is retained; this is not a full punctuation-free grammar redesign. See examples/short.vrb.

## Batch 08: runtime type contracts
Untyped let remains dynamically typed; typeof reports the current runtime type. Explicit let NAME as TYPE be EXPR declares a new local binding and enforces its type on subsequent writes. Constant declares a new local binding that cannot be rebound, but referenced collections remain mutable. Both declarations reject duplicate local names. Nested scopes may shadow outer names. Type names: integer, decimal (binary floating point), boolean, string, number (integer or decimal), list, map, nothing, any. Cast TYPE of EXPR uses explicit conversion; fractional integer casts fail, boolean text must be exactly true or false, and decimal conversion can round. Other casts require an already matching type. Cast and typeof bind tightly; use group/end group for compound operands. No compile-time inference, typed parameters, generic element contracts, fixed-width integers or exact decimal arithmetic yet. New keywords are reserved. Existing host numeric limits remain.

## Batch 09: operators and value matching
Power is right associative (precedence 80), above unary numeric negation (70). Whole division has multiplicative precedence (60), floors toward negative infinity and requires integers. All binary bitwise operators share precedence 45, between addition and comparisons; bit complement and shift counts bind at 70. Shift counts must be 0 through 100000. Power exponent magnitude is capped at 10000 and positive integer powers have a conservative million-bit estimate cap; complex results are rejected. These are not general resource limits.
Contains tests list elements using existing equality, map text keys, or text substrings. Same as compares collection/function identity and scalar type plus value (not host object identity). Both are non-chainable comparisons. Choose evaluates a strict boolean condition and only the selected expression. Match evaluates its subject once, evaluates case expressions in order using existing equality, executes the first matching suite or optional otherwise suite, and shares the enclosing scope. At least one case or otherwise is required. No destructuring, guards, bindings or exhaustiveness analysis yet. Existing text delimiter rules apply to embedded expressions. New operator and matching words are reserved.

## Batch 10 (0.1.0.dev11): Advanced functions
Typed parameters and returns, named arguments, call-time defaults, rest arguments, explicit overload declarations and newline-terminated calls. See examples/advanced_functions.vrb.
Defaults execute in the callee lexical scope in parameter order, only for omitted arguments. Rest collects positional values in a fresh custom Array; its annotation constrains each element, not subsequent mutations. Named arguments follow positional arguments and cannot name rest. Argument expressions evaluate once in caller order before binding. Overload selection ranks exact matches, then number matches, then nonvariadic signatures, then fewer defaults; ties fail. Duplicate type/rest signatures fail. Ordinary define still replaces a local binding; overload explicitly extends a local function. Return types are checked even on implicit return. Types are runtime checked. Default expressions containing and/or need explicit group delimiters. Nested calls still require end call to disambiguate. New keywords default, returns, rest, overload are reserved. No compile-time dispatch or static type checking.
Verification: 189 unittest cases passed (176 prior, 13 new including negative subcases); version assertion updated.

## Batch 11 (0.1.0.dev12): Functional programming
Lambda expressions capture the current lexical environment by reference and return their expression result. Parameters may be typed; duplicate names are syntax errors. `function` is a declarable runtime type. Existing named functions and overloads remain first-class values.
`transform xs using f` and `select xs using f` traverse a shallow snapshot of a list, returning a fresh custom array. Select requires a boolean result. `fold xs using f with initial` folds left, passing accumulator then element; empty lists return the initial value. Callbacks run through the ordinary argument binder and call stack. `compose f using g` forwards arguments to g then passes its result to f. `partial f using value` binds the first positional argument by reference to its evaluated value. Derived functions count toward call depth. Collection traversal counts toward execution budget. No purity guarantee, lazy evaluation, placeholder partials, lambda defaults or lambda return annotations yet. New keywords are reserved. Nested expressions may require explicit group delimiters.

### Batch 12

`tuple` and `set` literals use `next` separators and optional line-final closing delimiters; `record` uses text keys and `holds`, with duplicate fields rejected. Empty tuple/set/record use `empty`. `range A through B step S` includes the endpoint when reachable; step defaults to 1. `enum Name with A next B` declares a constant namespace with unique nominal members. `unpack A and B in expression` requires a list or tuple of matching length and distinct names. `union`, `intersection`, `difference` require sets; intersection binds more tightly than the other two. See README for equality, mutability and resource semantics.

## Batch 13

`generate` uses the ordinary function parameter grammar. Calling it binds arguments
immediately but defers the body until consumption. `yield` suspends execution;
return terminates the sequence (its value is discarded). Generator return annotations
other than `any` are unsupported. Iterators are single-pass; `exhausted` becomes true
after an attempted read reaches the end or fails, not by looking ahead. `advance`
raises a runtime fault at exhaustion. Mutable collection inputs are shallow snapshots;
ranges are traversed without copying. `take` and `skip` accept counts 0 through 100000.
Zip stops at the shorter input and can consume one extra item from its left input.
Comprehensions are eager lists with a separate lexical scope. Enumerate starts at zero
and returns index-value tuples. Chain, zip, take, skip and enumerate are lazy.
Generator suspension uses host generator machinery, not a custom VM. No explicit
close/send protocol or generator overloads are specified. Existing range limits remain.
The execution budget is not a complete memory or CPU sandbox.

## Batch 14: Advanced exceptions
`throw Category with expression` raises a named category with a text message. `raise` and ordinary runtime faults use RuntimeError. `assert` requires a boolean and raises AssertionError when false. `catch as Category message` matches an exact category; legacy `catch message` catches all and binds message text. Catch-all must be last. At least one catch or finally is required. `trace` inside a handler prints the fault location and recorded ordinary function call sites, innermost first. `finally` executes on ordinary completion, runtime faults, return, break and continue; cleanup can override a pending outcome. Execution limits remain uncatchable and may prevent cleanup. Finally in generators is deliberately rejected pending safe generator lifecycle support. No exception objects, inheritance, explicit resource handles or complete generator traces yet. New keywords are reserved.

## Batch 15 object semantics
A class body contains unique named field declarations or ordinary method definitions. The class captures its lexical environment. Instantiation evaluates initializers in order in a fresh scope with constant `self`, storing fields in a separate environment. Methods bind `self` in a fresh closure scope over the class lexical environment and use ordinary function argument and return checking. Bound method values retain their receiver. Objects compare by identity; class bindings are constant. Unknown fields cannot be created by assignment. Fields are public; constructors and inheritance are deferred. Generic `object` and `class` annotations are supported. Member access is limited to one named receiver and one member.

### Batch 16
Constructor signatures follow ordinary function parameter binding and overload resolution. A class with no declared constructors accepts no arguments. Constructors execute with a constant self binding and must return nothing. Static declarations are class-only; static methods have no implicit self. Static field initialization precedes publication of the class name, so self-reference through the new class name is unavailable during initialization. Failed initialization unwinds execution frames but does not roll back external effects or prevent deliberate escape of self. No deterministic destruction is provided.

### Batch 17 visibility
Class fields and methods accept one optional `public`, `private` or `protected` modifier, before or after `static`. Default is public. Nonpublic access requires the lexical declaring class; protected subclass semantics are deferred. Constructors cannot carry visibility modifiers yet. Explicit getter and setter methods use ordinary method syntax; constants prevent rebinding, not mutation of contained values.

### Batch 18 inheritance
Single inheritance resolves an already declared parent class. Instance methods dispatch by actual object class; access checks use the declaring class. Explicit override is required and signatures and visibility must match. Inherited member names cannot be shadowed. Ancestor constructors receive no arguments and run root-first after all instance fields initialize. Static inheritance and explicit parent calls are deferred.

### Batch 19
Abstract classes may defer required methods; concrete classes must satisfy all inherited and declared contracts at declaration time. Interfaces contain abstract public methods only. Traits contain public instance methods or abstract requirements. Trait collisions are rejected. Interfaces and traits are non-instantiable. Contract signatures are invariant and interface implementations must be public. No nominal interface annotations or interface inheritance yet.

Batch 20 partial: generic function declarations accept `of type T` after the function name, optionally `as` a built-in constraint, and additional parameters separated by `next`. Type variables are valid in parameter and return annotations. Runtime inference requires each variable to occur in a required nonvariadic parameter. No generic classes or collections yet.

### Batch 20.6: Generic classes

Declare `class Echo of type T` and instantiate with `new Echo of type integer`. Multiple parameters use `next`; built-in constraints use `as number` or another built-in type. Specializations are cached per template and type argument tuple. Field initializers must satisfy the specialized field type before constructors execute. Generic class inheritance, abstract classes and contracts are rejected. Typed collections and nominal constraints remain pending. Specialization is runtime AST substitution, not static compilation; nested declaration and exception-handler specialization is not fully supported. Static state is initialized lazily per specialization; direct template static access is unsupported.

Batch 21: typed list/map literals validate values at construction, append and put; map keys remain text. Generic inheritance resolves explicit parent arguments during specialization. Nominal generic function constraints use class identity and lineage. Arithmetic dispatch uses public operatorPlus/operatorMinus/operatorTimes/operatorDivide methods (ordinary visibility applies). classof returns the class name or primitive type. Composition and explicit delegation use ordinary object fields and calls.

Batch 22: `copyof`, `membersof`, `parents` are prefix expressions on live objects. `dispose` is an explicit cleanup statement; failed cleanup leaves the object live. Copying is shallow and does not invoke constructors. Generic class contracts are checked after specialization. See README for operator dispatch and limitations.

## Batch 23: reference and value semantics

`deepcopyof expression` copies objects, lists, maps, records, sets and tuples, preserving shared references and mutable cycles. Object field types and constants and collection element types are retained. Class and enum definitions retain identity; constructors and cleanup methods are not invoked. Disposed objects and executable values cannot be copied. Direct recursive tuples and tuple nesting beyond 64 levels are rejected. Copy traversal consumes execution steps.

`storageof expression` reports `value` for immutable scalars, `immutable reference` for tuples, ranges and enum members, and `reference` otherwise. This is a logical classification, not a physical memory layout or byte size. Tuples may contain mutable references. The runtime still uses Python-managed memory. Existing assignment and shallow `copyof` behavior is unchanged.

Batch 24 memory expressions: `memorylive`, `memorytotal`, `reclaim` are integer-valued nullary expressions. Counts describe observed weak-referenceable runtime values, not bytes or all allocations. Reclaim invokes host GC and does not call Verba cleanup methods automatically.

Batch 25 introduces explicit scalar owned slots and dynamically scoped loans. Moves invalidate the source permanently; shared loans coexist, exclusive loans conflict with any existing loan. Loan access is dynamically scoped, including called functions. Slots are interpreter-global, not lexical locals. Reference ownership and static lifetime analysis remain unimplemented.

Batch 26: binary buffers and bounded pointers. See README for syntax, limits and dynamic unsafe authorization. All binary integer operations are unsigned little-endian; free invalidates aliases. No native address exposure or packed structures.

## Packed binary layouts (26.5)
`packbinary values with widths` takes two lists of equal nonzero length and returns a buffer with consecutive unsigned little-endian fields. `unpackbinary buffer with widths` returns a list of integers; exact byte length is required. Widths are 1, 2, 4 or 8. No alignment padding or native ABI guarantees. The existing 1 MiB buffer limit applies.

### Native interoperability (Batch 27)
`nativecall NAME with ARGUMENTS` invokes a fixed registry of C ABI functions.
NAME is text and ARGUMENTS is a list. The interpreter must be created with
allow_native=True (CLI --allow-native), and execution must be inside unsafe.
Integer arguments must fit signed C int, excluding its minimum for abs.
Floating arguments and results must be finite. Missing libraries, unknown
symbols and invalid signatures produce runtime faults. Native calls are not
interruptible by the AST step budget. No arbitrary symbol loading is exposed.

Batch 28: isolated worker interpreters share one synchronized integer. Atomic read/add and synchronized suites use the same reentrant lock. Waiting inside a synchronized suite is rejected. Worker errors propagate on join. Worker output is captured, not interleaved. Host threads are daemon threads; timeout does not cancel execution.

Batch 29: async and await are thread-backed worker operations. Channels accept scalar messages only, capacity 1–1024, with bounded blocking. Parallel groups return captured output in submission order. Waiting and channel operations inside synchronized blocks are rejected. No coroutine suspension or cancellation.

Batch 30: `calculate` accepts a string operation name and a list of arguments. Invalid operations, domain errors and nonfinite numerical results raise NumericError. Variance and stdev use sample statistics; populationvariance uses population statistics. Vector operations accept two equal-length lists of finite real numbers. Random state is local to each interpreter.

Batch 31: `stringop` takes an operation string and argument list separated by `with`. Invalid arguments raise StringError. See README for operations and regex restrictions.

## Batch 32
File operations require an explicitly authorized existing workspace, except JSON conversion. File writes return byte counts, directory creation returns true, and directory listings are sorted. Reads use bounded UTF-8 input; readlines returns an eager list. JSON supports scalar values, lists and string-keyed maps. File failures raise FileError. No persistent stream handles or OS-level sandbox guarantees.

## Batch 33 time operations
Time operations accept an operation name and argument list; see README for signatures. Gregorian dates use years 1–9999. Datetimes require explicit offsets for conversion. Errors are TimeError. Elapsed time uses a monotonic clock. Sleep blocks for at most one second per call, not per program. Named timezones, DST rules, recurring jobs and cancellation are not implemented.

Batch 34: `netop` accepts operation text and an argument list; host permission is required. Only literal loopback addresses are allowed. No redirect following. HTTP response bodies and outgoing payloads are bounded to 65536 bytes. TCP returns a single receive chunk. WebSockets and TLS remain unsupported.

Batch 35: `cryptoop name with arguments` accepts an operation string and list. Operations: sha256, sha512, sha3_256, blake2b (text); hmacsha256 (hex key, text); verifyhmac (hex key, text, hex tag); randomhex (byte count 1–4096); randomint (exclusive upper bound 1–2^64); pbkdf2 (password, hex salt 16–64 bytes, iterations 100000–1000000); encrypt/decrypt (32-byte hex key, UTF-8 text/hex envelope). AES-GCM requires optional cryptography. Errors are CryptoError. Text limit 1 MiB; hex decoded limit 1 MiB plus 28 bytes of envelope overhead. No asymmetric crypto or key management.

### Batch 36: SQLite
`dbop` accepts an operation name and argument list. `open`, `close`, `begin`, `commit`, `rollback`, `active` take empty lists. `execute` and `query` take SQL text and a list of bound scalar parameters. Execute returns rowcount (including -1 for DDL); query returns nested lists. One in-memory connection per interpreter; autocommit outside explicit transactions. ATTACH, DETACH and PRAGMA denied. SQL length, result rows and VM instruction budgets are bounded; these are not a complete resource sandbox. Explicit close recommended. Persistent databases, external drivers and connection pools are not implemented. SQL is embedded text and retains SQL punctuation.

### Batch 37: OS operations
`osop operation with arguments` supports system, architecture, pid, cpus, getenv, setenv, unsetenv and run. Enable with `--allow-os`. Environment starts empty and is interpreter-local. Run requires `--allow-executable PATH`, takes an absolute approved executable path and a list of string arguments, returns the exit code, discards output, and times out after two seconds. No shell is used. Approved executables are trusted host programs, not sandboxed; they can access host resources and spawn descendants. Do not approve general-purpose interpreters for untrusted source. No process handles, output capture, host environment import or descendant cleanup guarantees. Windows/macOS unverified.

## Modules (Batch 38)
Explicit top-level export declarations select local bindings visible through an imported namespace. Imports are cached by canonical path per interpreter. All other bindings are private to the module's lexical scope. Module code shares interpreter capabilities and budget; imports do not grant additional permissions. Failed imports are not cached, but side effects are not rolled back. Paths are relative to the configured module root, not the importing file. No wildcard imports or package resolution.

## Offline package resolution (Batch 39)
The package CLI resolves exact versions from a local registry, with at most 128 packages and 32 active dependency levels. Lock files record SHA-256 hashes of manifests and source files. No source executes during resolution. Package installation and module loader integration are future work.

## Batch 41 diagnostics
Log levels: debug, info, warn, error. Expressions evaluate even when logging is disabled. CLI profile counts attempted AST steps by kind. Stack traces report recorded call sites.
