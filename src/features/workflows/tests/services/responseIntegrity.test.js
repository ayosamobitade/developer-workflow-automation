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
const fence = String.fromCharCode(96).repeat(3);

function responseFor(content, outputId = "model") {
    return [
        "<<<PROMPTFLOW_OUTPUT_START:" + outputId + ">>>",
        content,
        "<<<PROMPTFLOW_OUTPUT_END:" + outputId + ">>>",
    ].join("\n");
}

test("accepts matching stream and rendered source when the stream contains a code fence", () => {
    const source = "class Example:\n    value = 1\n";
    const streamed = responseFor("\n" + fence + "python\n" + source + fence + "\n");
    const rendered = responseFor("\n" + source + "\n");
    const result = integrity.compareWorkflowOutputs(streamed, rendered, ["model"]);
    assert.equal(result.valid, true);
    assert.deepEqual(Array.from(result.verifiedOutputIds), ["model"]);
});

test("rejects a rendered response that truncates otherwise complete streamed source", () => {
    const streamed = responseFor(fence + "python\nclass Example:\n    value = 1\n" + fence);
    const rendered = responseFor("class Example:\n    value =");
    const result = integrity.compareWorkflowOutputs(streamed, rendered, ["model"]);
    assert.equal(result.valid, false);
    assert.equal(result.mismatches[0].outputId, "model");
});

test("rejects a rendered response with missing output markers", () => {
    const result = integrity.compareWorkflowOutputs(
        responseFor(fence + "python\npass\n" + fence),
        "The response was rendered without its output markers.",
        ["model"]
    );
    assert.equal(result.valid, false);
    assert.equal(result.source, "rendered");
});

test("compares every requested output independently", () => {
    const streamed = responseFor(fence + "python\npass\n" + fence, "model") +
        "\n" + responseFor(fence + "python\nclass Factory: pass\n" + fence, "factory");
    const rendered = responseFor("pass\n", "model") +
        "\n" + responseFor("class Factory: pass\n", "factory");
    const result = integrity.compareWorkflowOutputs(streamed, rendered, ["model", "factory"]);
    assert.equal(result.valid, true);
    assert.deepEqual(Array.from(result.verifiedOutputIds), ["model", "factory"]);
});

test("preserves meaningful indentation and internal blank lines", () => {
    const source = "class Example:\n    first = 1\n\n    second = 2\n";
    const result = integrity.compareWorkflowOutputs(
        responseFor("\n" + fence + "python\n" + source + fence + "\n"),
        responseFor("\n" + source + "\n"),
        ["model"]
    );
    assert.equal(result.valid, true);
});
