# Batch 48 verification

Five integration test groups: 300 arithmetic programs, 100 loop programs, 300 invalid opcode mutations, all proper prefixes of a stripped bytecode document, and 100 native arithmetic expressions compiled both with and without optimization. Each valid source is compared against interpreter and both VM modes. Trailing JSON whitespace is deliberately excluded from truncation tests because its removal does not invalidate JSON.

Local platform: Linux x86-64, Python 3.13.5. CI matrix is configured but not run remotely. No claim of Windows or macOS compatibility. Native compiler tests can skip when cc is absent. No coverage-guided fuzzing or sanitizer validation yet.
