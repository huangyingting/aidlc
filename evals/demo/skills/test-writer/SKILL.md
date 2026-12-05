---
name: test-writer
description: Writes runnable unit tests for JavaScript functions listed in an input.yaml manifest. Use when asked to generate or add unit tests.
---

# Test Writer

1. Read `input.yaml` to find each file and function to test.
2. Read the source file and note the expected behavior, including edge cases
   (negative numbers, zero, decimals, non-number input).
3. Write one test file next to the source, named `<source>.test.js`, using only
   the built-in `node:test` and `node:assert/strict` modules. Do not add
   dependencies.
4. Run `node --test` and fix the tests until they pass. Never change the source
   file under test.
5. Finish with a short summary that lists the test file and the cases covered.
