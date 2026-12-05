import assert from "node:assert/strict";
import test from "node:test";
import { diffLines } from "../src/line-diff.mjs";

test("diffLines marks only the changed line", () => {
  const ops = diffLines("a\nb\nc", "a\nB\nc").filter((d) => d.op !== " ");
  assert.deepEqual(ops, [
    { op: "-", text: "b" },
    { op: "+", text: "B" },
  ]);
});

test("diffLines handles pure insertions at the end", () => {
  const ops = diffLines("a", "a\nb").filter((d) => d.op !== " ");
  assert.deepEqual(ops, [{ op: "+", text: "b" }]);
});
