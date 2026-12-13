import test from "node:test";
import assert from "node:assert/strict";

import {
    stripOuterCodeFence,
    extractWorkflowOutputs,
} from "../../services/workflowOutputService.js";

const definition = {
    tasks: [{
        id: "create_model",
        outputs: [{ id: "model", type: "python" }],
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


test("removes a concatenated Python language badge without changing source", () => {
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        "Pythonimport uuid",
        "",
        "class Example:",
        "    value = 1",
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition,
    });

    assert.equal(
        result.outputs[0].content,
        "import uuid\\n\\nclass Example:\\n    value = 1"
    );
});

test("removes a standalone Python language badge and optional Run label", () => {
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        "Python",
        "Run",
        "from django.db import models",
        "",
        "class Example(models.Model):",
        "    pass",
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition,
    });

    assert.equal(
        result.outputs[0].content,
        "from django.db import models\\n\\nclass Example(models.Model):\\n    pass"
    );
});

test("does not strip a Python identifier when it is actual source", () => {
    const response = [
        "<<<PROMPTFLOW_OUTPUT_START:model>>>",
        "Python = object()",
        "<<<PROMPTFLOW_OUTPUT_END:model>>>",
    ].join("\\n");

    const result = extractWorkflowOutputs({
        response,
        taskId: "create_model",
        definition,
    });

    assert.equal(result.outputs[0].content, "Python = object()");
});
