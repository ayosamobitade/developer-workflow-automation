import { createChatGPTResponseParser } from "./chatgptResponseStreamParser.js";

const URLS = [
    "https://chatgpt.com/backend-api/f/conversation*",
    "https://chat.openai.com/backend-api/f/conversation*",
];
const MAX_CAPTURE_MS = 10 * 60 * 1000;
const armed = new Map();
const active = new Map();

function isChatGPTSender(sender) {
    try {
        const origin = new URL(sender?.url || "").origin;
        return origin === "https://chatgpt.com" || origin === "https://chat.openai.com";
    } catch {
        return false;
    }
}

async function notify(tabId, message) {
    try {
        await browser.tabs.sendMessage(tabId, message);
    } catch (error) {
        console.warn("[PromptFlow] Could not notify the ChatGPT tab about response capture.", error?.message || String(error));
    }
}

function fail(capture, error, extra = {}) {
    if (capture.settled || capture.cancelled) return;
    capture.settled = true;
    const diagnostics = {
        responseStatus: capture.responseStatus,
        contentType: capture.contentType,
        ...(capture.parser?.diagnostics?.() || {}),
        ...extra,
    };
    console.error("[PromptFlow] Network response capture failed.", {
        captureId: capture.captureId,
        requestId: capture.requestId,
        error: error?.message || String(error),
        diagnostics,
    });
    void notify(capture.tabId, {
        type: "PROMPTFLOW_STREAM_CAPTURE_ERROR",
        captureId: capture.captureId,
        error: error?.message || String(error),
        diagnostics,
    });
}

export function installChatGPTResponseCapture() {
    if (!browser.webRequest?.onBeforeRequest ||
        typeof browser.webRequest.filterResponseData !== "function") {
        console.error("[PromptFlow] Firefox webRequest.filterResponseData is unavailable. Verify webRequest and webRequestBlocking permissions.");
        return;
    }

    browser.runtime.onMessage.addListener((message, sender) => {
        if (message?.type === "PROMPTFLOW_STREAM_CAPTURE_ARM") {
            if (!isChatGPTSender(sender) || !Number.isInteger(sender.tab?.id)) {
                return Promise.resolve({ success: false, error: "Only the ChatGPT tab can arm response capture." });
            }
            if (typeof message.captureId !== "string" || !message.captureId) {
                return Promise.resolve({ success: false, error: "A valid capture ID is required." });
            }

            const tabId = sender.tab.id;
            const previous = armed.get(tabId);
            if (previous) clearTimeout(previous.timer);

            const record = { tabId, captureId: message.captureId, timer: null };
            record.timer = setTimeout(() => {
                if (armed.get(tabId) === record) armed.delete(tabId);
            }, MAX_CAPTURE_MS);
            armed.set(tabId, record);

            console.info("[PromptFlow] Firefox network capture armed.", {
                captureId: record.captureId,
                tabId,
            });
            return Promise.resolve({ success: true });
        }

        if (message?.type === "PROMPTFLOW_STREAM_CAPTURE_CANCEL") {
            if (!isChatGPTSender(sender) || !Number.isInteger(sender.tab?.id)) {
                return Promise.resolve({ success: false });
            }
            const tabId = sender.tab.id;
            const record = armed.get(tabId);
            if (!message.captureId || record?.captureId === message.captureId) {
                if (record) clearTimeout(record.timer);
                armed.delete(tabId);
            }
            for (const capture of active.values()) {
                if (capture.tabId === tabId &&
                    (!message.captureId || capture.captureId === message.captureId)) {
                    capture.cancelled = true;
                }
            }
            return Promise.resolve({ success: true });
        }
        return undefined;
    });

    browser.webRequest.onBeforeRequest.addListener(
        (details) => {
            if (details.tabId < 0 || details.method !== "POST" ||
                details.type !== "xmlhttprequest") return {};

            const record = armed.get(details.tabId);
            if (!record) return {};

            clearTimeout(record.timer);
            armed.delete(details.tabId);

            const capture = {
                ...record,
                requestId: details.requestId,
                parser: createChatGPTResponseParser(),
                decoder: new TextDecoder("utf-8"),
                responseStatus: null,
                contentType: null,
                settled: false,
                cancelled: false,
                streamError: null,
                filter: null,
            };
            active.set(details.requestId, capture);

            try {
                const filter = browser.webRequest.filterResponseData(details.requestId);
                capture.filter = filter;

                filter.onstart = () => {
                    console.info("[PromptFlow] ChatGPT network response started.", {
                        captureId: capture.captureId,
                        requestId: capture.requestId,
                    });
                };

                filter.ondata = (event) => {
                    // Forward the exact bytes before doing any parsing.
                    try {
                        filter.write(event.data);
                    } catch (error) {
                        capture.streamError = "Failed to forward original response bytes: " +
                            (error?.message || String(error));
                        try { filter.disconnect(); } catch { /* already disconnected */ }
                        return;
                    }

                    if (capture.cancelled || capture.streamError) return;
                    try {
                        const bytes = new Uint8Array(event.data);
                        capture.parser.push(
                            capture.decoder.decode(bytes, { stream: true }),
                            bytes.byteLength
                        );
                    } catch (error) {
                        capture.streamError = "Failed to parse response bytes: " +
                            (error?.message || String(error));
                    }
                };

                filter.onerror = () => {
                    capture.streamError = filter.error ||
                        "Firefox reported a response-filter error.";
                    fail(capture, new Error(capture.streamError));
                    try { filter.disconnect(); } catch { /* already disconnected */ }
                };

                filter.onstop = () => {
                    active.delete(details.requestId);

                    if (capture.cancelled || capture.settled) {
                        try { filter.close(); } catch { /* already closed */ }
                        return;
                    }

                    try {
                        const trailing = capture.decoder.decode();
                        if (trailing) capture.parser.push(trailing, 0);
                        capture.parser.flush();

                        if (capture.streamError) throw new Error(capture.streamError);
                        if (capture.responseStatus && capture.responseStatus >= 400) {
                            throw new Error("ChatGPT returned HTTP " + capture.responseStatus + ".");
                        }
                        if (capture.contentType &&
                            !capture.contentType.toLowerCase().includes("text/event-stream")) {
                            throw new Error("ChatGPT response was not an SSE stream (content type: " +
                                capture.contentType + ").");
                        }

                        const response = capture.parser.getResult();
                        capture.settled = true;

                        console.info("[PromptFlow] ChatGPT network response captured successfully.", {
                            captureId: capture.captureId,
                            requestId: capture.requestId,
                            responseStatus: capture.responseStatus,
                            contentType: capture.contentType,
                            ...response.diagnostics,
                        });

                        void notify(capture.tabId, {
                            type: "PROMPTFLOW_STREAM_CAPTURE_COMPLETE",
                            captureId: capture.captureId,
                            response,
                        });
                    } catch (error) {
                        fail(capture, error);
                    } finally {
                        try { filter.close(); } catch { /* already closed */ }
                    }
                };

                console.info("[PromptFlow] Filtering ChatGPT conversation response.", {
                    captureId: capture.captureId,
                    requestId: capture.requestId,
                    tabId: capture.tabId,
                });
            } catch (error) {
                active.delete(details.requestId);
                fail(capture, new Error("Firefox could not attach to the ChatGPT response: " +
                    (error?.message || String(error))));
            }
            return {};
        },
        { urls: URLS, types: ["xmlhttprequest"] },
        ["blocking"]
    );

    browser.webRequest.onHeadersReceived.addListener(
        (details) => {
            const capture = active.get(details.requestId);
            if (!capture) return;
            capture.responseStatus = details.statusCode;
            const header = details.responseHeaders?.find(
                (item) => item.name?.toLowerCase() === "content-type"
            );
            capture.contentType = header?.value || null;
        },
        { urls: URLS, types: ["xmlhttprequest"] },
        ["responseHeaders"]
    );

    console.info("[PromptFlow] Firefox network-level ChatGPT response capture installed.");
}
