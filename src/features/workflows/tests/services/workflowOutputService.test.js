import test from "node:test";
import assert from "node:assert/strict";

import { stripOuterCodeFence, extractWorkflowOutputs } from "../../services/workflowOutputService.js";

test("removes only the outer Markdown fence and preserves Python indentation and blank lines", () => {
    const source = [
        "class Example:",
        "    def run(self):",
        "        first = 1",
        "",
        "        if first:",
        "            return first",
        "",
    ].join("\n");

    const wrapped = "\n\x60\x60\x60python\n" + source + "\n\x60\x60\x60\n";
    assert.equal(stripOuterCodeFence(wrapped), source);
});

test("does not trim unfenced content", () => {
    const source = "\n  leading indentation\n\ntrailing spaces  \n";
    assert.equal(stripOuterCodeFence(source), source);
});

test("extracts fenced output without changing its source bytes", () => {
    const source = "class Example:\n    value = 1\n\n";
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        "\x60\x60\x60python",
        source,
        "\x60\x60\x60",
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition: {
            tasks: [{ id: "create_model", outputs: [{ id: "model" }] }],
        },
    });

    assert.equal(result.outputs[0].content, source);
});

test("extracts unfenced output while excluding only marker separator newlines", () => {
    const source = "\\nclass Example:\\n    value = 1\\n\\n";
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        source,
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition: {
            tasks: [{ id: "create_model", outputs: [{ id: "model" }] }],
        },
    });

    assert.equal(result.outputs[0].content, source);
});
