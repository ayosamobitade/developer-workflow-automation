import test from "node:test";
import assert from "node:assert/strict";

import { createChatGPTResponseParser } from "../../../../background/services/chatgptResponseStreamParser.js";

function event(data, name = "delta") {
    return "event: " + name + "\ndata: " + JSON.stringify(data) + "\n\n";
}

test("reconstructs replace and append patches without changing whitespace", () => {
    const parser = createChatGPTResponseParser();
    const source = "\nclass Example:\n    def run(self):\n        return 1\n";
    const first = source.slice(0, 18);
    const second = source.slice(18);

    parser.push(event({ v: [{ p: "/message/content/parts/0", o: "replace", v: first }] }));
    parser.push(event({ v: [{ p: "/message/content/parts/0", o: "append", v: second }] }));
    parser.push(event({ v: [{ p: "/message/status", o: "replace", v: "finished_successfully" }] }));
    parser.push(event({ v: [{ p: "/message/end_turn", o: "replace", v: true }] }));
    parser.push(event({ v: [{ p: "/message/metadata", o: "replace", v: { is_complete: true } }] }));
    parser.push(event({ type: "message_stream_complete" }, "message_stream_complete"));

    assert.equal(parser.getResult().text, source);
});

test("supports arbitrary chunk boundaries, CRLF, and multiline SSE data", () => {
    const parser = createChatGPTResponseParser();
    const wire = [
        "event: delta\r\n",
        "data: {\"v\":[{\"p\":\"/message/content/parts/0\",\"o\":\"replace\",\r\n",
        "data: \"v\":\"alpha\\nbeta\"}]}\r\n\r\n",
    ].join("");

    for (let index = 0; index < wire.length; index += 3) {
        parser.push(wire.slice(index, index + 3));
    }

    parser.flush();
    assert.equal(parser.diagnostics().textLength, "alpha\nbeta".length);
});

test("does not accept a stream without the terminal completion event", () => {
    const parser = createChatGPTResponseParser();
    parser.push(event({ v: [{ p: "/message/content/parts/0", o: "replace", v: "partial" }] }));
    assert.throws(() => parser.getResult(), /message_stream_complete/);
});

test("records parser diagnostics without exposing response text", () => {
    const parser = createChatGPTResponseParser();
    parser.push(event({ v: [{ p: "/message/content/parts/0", o: "replace", v: "private source" }] }));
    const diagnostics = parser.diagnostics();
    assert.equal(diagnostics.textLength, 13);
    assert.equal(JSON.stringify(diagnostics).includes("private source"), false);
});
