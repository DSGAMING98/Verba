# Cumulative maintenance audit

Scope: historical README limitations and current interpreter, binary and ownership implementation. This is not an exhaustive security or language conformance audit.

Closed or superseded: CLI, constructors, access modifiers, inheritance, static methods, generic functions/methods/classes, typed lists/maps, generic parent specialization, interface constraints for generic functions, explicit cleanup, deep copy, logical allocation tracking. Packed binary layouts added in 26.5; additional operator tests added.

Open: multiple inheritance, automatic delegation, parameterized interfaces and nested generic types, explicit generic function type arguments, optional/variadic generic parameters, full generic lexical substitution, interface inheritance, trait state/conflict resolution, parent constructor forwarding and explicit parent calls, inherited static access, automatic properties, generator finally/cleanup, complete generator traces, automatic destructors, reference-type ownership, lexical owned slots, static lifetime analysis, native allocation and independent garbage collection, native ABI layouts/raw pointers, cross-platform validation. These are not represented as complete. Raw arbitrary host access is deliberately excluded from the bounded interpreter; native ABI work belongs with FFI and native backend. Historical limitations in README are release snapshots.

Verification: 379 unittest methods on the current Python host, including 373 baseline methods and six new methods with subcases. No native or cross-platform verification.
