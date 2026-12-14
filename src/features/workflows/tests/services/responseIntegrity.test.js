import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const helperSource = await readFile(
    new URL("../../../../../public/response-integrity.js", import.meta.url),
    "utf8"
);
const browserContext = {};
vm.runInNewContext(helperSource, browserContext);
const integrity = browserContext.PromptFlowResponseIntegrity;

function responseFor(content, outputId = "model") {
    return [
        `<<<PROMPTFLOW_OUTPUT_START:${outputId}>>>`,
        content,
        `<<<PROMPTFLOW_OUTPUT_END:${outputId}>>>`,
    ].join("\\n");
}

test("accepts matching stream and rendered source when the stream contains a code fence", () => {
    const source = "class Example:\\n    value = 1\\n";
    const streamed = responseFor(`\\n\\x60\\x60\\x60python\\n${source}\\x60\\x60\\x60\\n`);
    const rendered = responseFor(`\\n${source}\\n`);

    const result = integrity.compareWorkflowOutputs(
        streamed,
        rendered,
        ["model"]
    );

    assert.equal(result.valid, true);
    assert.deepEqual(Array.from(result.verifiedOutputIds), ["model"]);
});

test("rejects a rendered response that truncates otherwise complete streamed source", () => {
    const streamed = responseFor("```python\\nclass Example:\\n    value = 1\\n```");
    const rendered = responseFor("class Example:\\n    value =");

    const result = integrity.compareWorkflowOutputs(
        streamed,
        rendered,
        ["model"]
    );

    assert.equal(result.valid, false);
    assert.equal(result.mismatches[0].outputId, "model");
});

test("rejects a rendered response with missing output markers", () => {
    const result = integrity.compareWorkflowOutputs(
        responseFor("```python\\npass\\n```"),
        "The response was rendered without its output markers.",
        ["model"]
    );

    assert.equal(result.valid, false);
    assert.equal(result.source, "rendered");
});

test("compares every requested output independently", () => {
    const streamed = responseFor("```python\\npass\\n```", "model") +
        "\\n" + responseFor("```python\\nclass Factory: pass\\n```", "factory");
    const rendered = responseFor("pass\\n", "model") +
        "\\n" + responseFor("class Factory: pass\\n", "factory");

    const result = integrity.compareWorkflowOutputs(
        streamed,
        rendered,
        ["model", "factory"]
    );

    assert.equal(result.valid, true);
    assert.deepEqual(Array.from(result.verifiedOutputIds), ["model", "factory"]);
});

test("preserves meaningful indentation and internal blank lines", () => {
    const source = "class Example:\\n    first = 1\\n\\n    second = 2\\n";
    const result = integrity.compareWorkflowOutputs(
        responseFor(`\\n```python\\n${source}```\\n`),
        responseFor(`\\n${source}\\n`),
        ["model"]
    );

    assert.equal(result.valid, true);
});
