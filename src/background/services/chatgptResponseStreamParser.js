/**
 * Parses ChatGPT's server-sent event stream without changing the response
 * delivered to the ChatGPT page.
 *
 * This module deliberately keeps diagnostics free of generated source text.
 */

function parseSSEBlock(block) {
    let eventName = "";
    const dataLines = [];

    for (const line of block.split(/\r\n|\n|\r/)) {
        if (!line || line.startsWith(":")) continue;

        const separator = line.indexOf(":");
        const field = separator === -1 ? line : line.slice(0, separator);
        let value = separator === -1 ? "" : line.slice(separator + 1);
        if (value.startsWith(" ")) value = value.slice(1);

        if (field === "event") eventName = value;
        if (field === "data") dataLines.push(value);
    }

    if (!dataLines.length) return null;

    const rawData = dataLines.join("\n");
    if (rawData === "[DONE]") {
        return { eventName, data: { type: "stream_done" } };
    }

    try {
        return { eventName, data: JSON.parse(rawData) };
    } catch {
        return { eventName, data: null, parseError: true };
    }
}

export function createChatGPTResponseParser() {
    const state = {
        text: "",
        sawContent: false,
        status: null,
        endTurn: false,
        isComplete: false,
        terminalSeen: false,
        chunks: 0,
        bytes: 0,
        events: 0,
        parseErrors: 0,
        ignoredEvents: 0,
        eventNames: {},
        dataTypes: {},
        patchPaths: {},
        lastEventName: null,
        lastDataType: null,
        startedAt: Date.now(),
    };

    let buffer = "";

    function count(target, key) {
        if (!key) key = "(empty)";
        target[key] = (target[key] || 0) + 1;
    }

    function applyMessageSnapshot(message) {
        if (!message || typeof message !== "object") return;
        const role = message.author?.role;
        if (role && role !== "assistant") return;

        const parts = message.content?.parts;
        if (Array.isArray(parts)) {
            const textParts = parts.filter((part) => typeof part === "string");
            if (textParts.length) {
                state.text = textParts.join("");
                state.sawContent = true;
            }
        }

        if (typeof message.status === "string") {
            state.status = message.status;
        }
        if (message.end_turn === true) state.endTurn = true;
        if (message.metadata?.is_complete === true) state.isComplete = true;
    }

    function applyPatch(patch) {
        if (!patch || typeof patch !== "object" || typeof patch.p !== "string") {
            return false;
        }

        count(state.patchPaths, patch.p);

        if (patch.p === "/message/content/parts/0" && typeof patch.v === "string") {
            if (patch.o === "replace" || patch.o === "add") {
                state.text = patch.v;
            } else if (patch.o === "append") {
                state.text += patch.v;
            } else if (patch.o === "remove") {
                state.text = "";
            } else {
                return false;
            }
            state.sawContent = true;
            return true;
        }

        if (patch.p === "/message/status") {
            if (patch.o === "replace" || patch.o === "add") {
                state.status = patch.v;
                return true;
            }
            return false;
        }

        if (patch.p === "/message/end_turn") {
            state.endTurn = patch.v === true;
            return true;
        }

        if (patch.p === "/message/metadata" && patch.v && typeof patch.v === "object") {
            state.isComplete = patch.v.is_complete === true || state.isComplete;
            return true;
        }

        return false;
    }

    function processBlock(block) {
        if (!block.trim()) return;
        const parsed = parseSSEBlock(block);
        if (!parsed) return;

        state.events += 1;
        count(state.eventNames, parsed.eventName);
        state.lastEventName = parsed.eventName || null;

        if (parsed.parseError) {
            state.parseErrors += 1;
            return;
        }

        const item = parsed.data;
        if (!item || typeof item !== "object") {
            state.ignoredEvents += 1;
            return;
        }

        const dataType = typeof item.type === "string" ? item.type : "(none)";
        count(state.dataTypes, dataType);
        state.lastDataType = dataType;

        if (item.type === "message_stream_complete") {
            state.terminalSeen = true;
            return;
        }

        if (item.type === "stream_done") {
            // [DONE] is recorded, but does not replace the stronger
            // message_stream_complete + message-state validation.
            return;
        }

        let applied = false;

        if (Array.isArray(item.v)) {
            for (const patch of item.v) {
                applied = applyPatch(patch) || applied;
            }
        } else if (typeof item.p === "string") {
            applied = applyPatch(item);
        } else if (
            (parsed.eventName === "delta" || item.type === "delta") &&
            typeof item.v === "string"
        ) {
            state.text += item.v;
            state.sawContent = true;
            applied = true;
        }

        if (item.message && typeof item.message === "object") {
            applyMessageSnapshot(item.message);
            applied = true;
        }

        if (item.type === "message" && item.content?.parts) {
            applyMessageSnapshot(item);
            applied = true;
        }

        if (item.type === "error" || item.error) {
            state.serverError = String(item.error?.message || item.error || "ChatGPT returned a stream error.");
        }

        if (!applied) state.ignoredEvents += 1;
    }

    function processAvailableBlocks() {
        const blocks = buffer.split(/\r\n\r\n|\n\n|\r\r/);
        buffer = blocks.pop() || "";
        for (const block of blocks) {
            processBlock(block);
            if (state.terminalSeen) break;
        }
    }

    function push(text, byteLength = 0) {
        if (typeof text !== "string") throw new TypeError("Stream chunk must be text.");
        state.chunks += 1;
        state.bytes += byteLength;
        buffer += text;
        processAvailableBlocks();
    }

    function flush() {
        if (buffer) processBlock(buffer);
        buffer = "";
    }

    function diagnostics() {
        return {
            chunks: state.chunks,
            bytes: state.bytes,
            events: state.events,
            parseErrors: state.parseErrors,
            ignoredEvents: state.ignoredEvents,
            eventNames: { ...state.eventNames },
            dataTypes: { ...state.dataTypes },
            patchPaths: { ...state.patchPaths },
            lastEventName: state.lastEventName,
            lastDataType: state.lastDataType,
            textLength: state.text.length,
            status: state.status,
            endTurn: state.endTurn,
            isComplete: state.isComplete,
            terminalSeen: state.terminalSeen,
            serverError: state.serverError || null,
            duration: Date.now() - state.startedAt,
        };
    }

    function getResult() {
        const details = diagnostics();

        if (state.serverError) {
            throw new Error("ChatGPT reported a stream error: " + state.serverError);
        }
        if (!state.terminalSeen) {
            throw new Error("The network response ended before ChatGPT's message_stream_complete event. " + JSON.stringify(details));
        }
        if (state.status !== "finished_successfully") {
            throw new Error("ChatGPT did not confirm successful message completion. " + JSON.stringify(details));
        }
        if (!state.endTurn) {
            throw new Error("ChatGPT did not confirm that the assistant turn ended. " + JSON.stringify(details));
        }
        if (!state.isComplete) {
            throw new Error("ChatGPT did not confirm that the message is complete. " + JSON.stringify(details));
        }
        if (!state.sawContent || !state.text.trim()) {
            throw new Error("ChatGPT completed the stream without response text. " + JSON.stringify(details));
        }

        return {
            text: state.text,
            completedAt: Date.now(),
            duration: details.duration,
            source: "firefox_webrequest_stream",
            diagnostics: details,
        };
    }

    return { push, flush, diagnostics, getResult };
}
