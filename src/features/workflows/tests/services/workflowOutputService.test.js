import test from "node:test";
import assert from "node:assert/strict";

import {
    stripOuterCodeFence,
    extractWorkflowOutputs,
} from "../../services/workflowOutputService.js";

const definition = {
    tasks: [{
        id: "create_model",
        outputs: [{ id: "model" }],
    }],
};

test("unwraps a complete fenced source file without trimming source whitespace", () => {
    const source = "\nclass Example:\n    value = 1\n\n";
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        "```python",
        source.replace(/^\n/, "").replace(/\n$/, ""),
        "```",
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition,
    });

    assert.equal(result.outputs[0].content, "class Example:\n    value = 1\n");
});

test("preserves meaningful leading and trailing whitespace when no outer fence exists", () => {
    const source = "\nclass Example:\n\n    value = 1\n\n";
    assert.equal(stripOuterCodeFence(source), "class Example:\n\n    value = 1\n");
});

test("does not strip internal code fences", () => {
    const source = "def example():\n    return ```text```\n";
    assert.equal(stripOuterCodeFence(`\n${source}\n`), source);
});
