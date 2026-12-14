import test from "node:test";
import assert from "node:assert/strict";

import {
  stripOuterCodeFence,
  extractWorkflowOutput,
} from "../src/features/workflows/services/workflowOutputService.js";

const definition = {
  tasks: [
    {
      id: "create_selector",
      outputs: [{ id: "selector" }],
    },
  ],
};

test("removes a Python label placed on its own line inside an outer fence", () => {
  const response = [
    "```",
    "Python",
    "from datetime import date",
    "class ExampleSelector:",
    "    pass",
    "```",
  ].join("\n");

  assert.equal(
    stripOuterCodeFence(response),
    "from datetime import date\nclass ExampleSelector:\n    pass"
  );
});
test("removes a Python label when it appears in the extracted marker block", () => {
  const response = [
    "<<<PROMPTFLOW_OUTPUT_START:selector>>>",
    "```",
    "Python",
    "from datetime import date",
    "class ExampleSelector:",
    "    pass",
    "```",
    "<<<PROMPTFLOW_OUTPUT_END:selector>>>",
  ].join("\n");

  const output = extractWorkflowOutput({
    response,
    taskId: "create_selector",
    outputId: "selector",
    definition,
  });

  assert.equal(
    output.content,
    "from datetime import date\nclass ExampleSelector:\n    pass"
  );
});

test("continues to remove a language label attached to the opening fence", () => {
  assert.equal(
    stripOuterCodeFence("```Python\nfrom datetime import date\n```"),
    "from datetime import date"
  );
});

test("removes a standalone Python label when the response has no outer fence", () => {
  assert.equal(
    stripOuterCodeFence("Python\nfrom datetime import date"),
    "from datetime import date"
  );
});

test("does not remove a legitimate first-line Python identifier", () => {
  const source = "Python\nvalue = 1";
  assert.equal(stripOuterCodeFence(source), source);
});

test("preserves internal code fences when they do not wrap the whole output", () => {
  const source = '"""Example"""\n\n```text\nexample\n```';
  assert.equal(stripOuterCodeFence(source), source);
});
