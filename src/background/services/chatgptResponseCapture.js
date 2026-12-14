import { createChatGPTResponseParser } from "./chatgptResponseStreamParser.js";

const CHATGPT_CONVERSATION_URLS = [
    "https://chatgpt.com/backend-api/f/conversation*",
    "https://chat.openai.com/backend-api/f/conversation*",
];

const CAPTURE_TIMEOUT_MS = 10 * 60 * 1000;
const armedCaptures = new Map();
const activeCaptures = new Map();

function isChatGPTContentScript(sender) {
    try {
        const origin = new URL(sender?.url || "").origin;
        return origin === "https://chatgpt.com" ||
            origin === "https://chat.openai.com";
    } catch {
        return false;
    }
}

async function notifyTab(tabId, message) {
    try {
        await browser.tabs.sendMessage(tabId, message);
    } catch (error) {
        console.warn(
            "[PromptFlow] Could not deliver response-capture result to the ChatGPT tab.",
            error?.message || String(error)
        );
    }
}

function sendCaptureError(capture, message, diagnostics = {}) {
    if (capture.settled || capture.cancelled) return;
    capture.settled = true;

    console.error("[PromptFlow] Network response capture failed.", {
        captureId: capture.captureId,
        requestId: capture.requestId,
        message,
        ...diagnostics,
    });

    void notifyTab(capture.tabId, {
        type: "PROMPTFLOW_STREAM_CAPTURE_ERROR",
        captureId: capture.captureId,
        error: message,
        diagnostics,
    });
}

function installChatGPTResponseCapture() {
    if (
        !browser.webRequest?.onBeforeRequest ||
        typeof browser.webRequest.filterResponseData !== "function"
    ) {
        console.error(
            "[PromptFlow] Firefox webRequest.filterResponseData is unavailable. " +
            "Check the webRequest and webRequestBlocking permissions."
        );
        return;
    }

    browser.runtime.onMessage.addListener((message, sender) => {
        if (message?.type === "PROMPTFLOW_STREAM_CAPTURE_ARM") {
            if (!isChatGPTContentScript(sender) || !Number.isInteger(sender.tab?.id)) {
                return Promise.resolve({
                    success: false,
                    error: "Only the ChatGPT tab can arm response capture.",
                });
            }

            const tabId = sender.tab.id;
            const captureId = message.captureId;

            if (typeof captureId !== "string" || !captureId) {
                return Promise.resolve({
                    success: false,
                    error: "A valid response capture ID is required.",
                });
            }

            const previous = armedCaptures.get(tabId);
            if (previous) clearTimeout(previous.timer);

            const record = {
                captureId,
                tabId,
                timer: null,
            };

            record.timer = setTimeout(() => {
                if (armedCaptures.get(tabId) === record) {
                    armedCaptures.delete(tabId);
                }
            }, CAPTURE_TIMEOUT_MS);

            armedCaptures.set(tabId, record);

            console.info("[PromptFlow] Network response capture armed.", {
                captureId,
                tabId,
            });

            return Promise.resolve({ success: true });
        }

        if (message?.type === "PROMPTFLOW_STREAM_CAPTURE_CANCEL") {
            if (!isChatGPTContentScript(sender) || !Number.isInteger(sender.tab?.id)) {
                return Promise.resolve({ success: false });
            }

            const tabId = sender.tab.id;
            const armed = armedCaptures.get(tabId);

            if (!message.captureId || armed?.captureId === message.captureId) {
                if (armed) clearTimeout(armed.timer);
                armedCaptures.delete(tabId);
            }

            for (const capture of activeCaptures.values()) {
                if (
                    capture.tabId === tabId &&
                    (!message.captureId || capture.captureId === message.captureId)
                ) {
                    capture.cancelled = true;
                }
            }

            return Promise.resolve({ success: true });
        }

        return undefined;
    });

    browser.webRequest.onBeforeRequest.addListener(
        (details) => {
            if (
                details.tabId < 0 ||
                details.method !== "POST" ||
                details.type !== "xmlhttprequest"
            ) {
                return {};
            }

            const armed = armedCaptures.get(details.tabId);
            if (!armed) return {};

            clearTimeout(armed.timer);
            armedCaptures.delete(details.tabId);

            const capture = {
                ...armed,
                requestId: details.requestId,
                parser: createChatGPTResponseParser(),
                decoder: new TextDecoder("utf-8"),
                responseStatus: null,
                contentType: null,
                settled: false,
                cancelled: false,
                filter: null,
                streamError: null,
            };

            activeCaptures.set(details.requestId, capture);

            try {
                const filter = browser.webRequest.filterResponseData(details.requestId);
                capture.filter = filter;

                filter.onstart = () => {
                    console.info("[PromptFlow] Network response stream started.", {
                        captureId: capture.captureId,
                        requestId: capture.requestId,
                    });
                };

                filter.ondata = (event) => {
                    // Always forward the exact original bytes to ChatGPT.
                    try {
                        filter.write(event.data);
                    } catch (error) {
                        capture.streamError = "Could not forward the original ChatGPT response bytes: " +
                            (error?.message || String(error));
                        try {
                            filter.disconnect();
                        } catch {
                            // The filter may already be disconnected.
                        }
                        return;
                    }

                    if (capture.cancelled || capture.streamError) return;

                    try {
                        const bytes = new Uint8Array(event.data);
                        const decoded = capture.decoder.decode(bytes, { stream: true });
                        capture.parser.push(decoded, bytes.byteLength);
                    } catch (error) {
                        capture.streamError = "Could not parse the ChatGPT response stream: " +
                            (error?.message || String(error));
                    }
                };

                filter.onerror = () => {
                    capture.streamError = filter.error || "Firefox reported an error while reading the network response.";
                    sendCaptureError(capture, capture.streamError, {
                        responseStatus: capture.responseStatus,
                        contentType: capture.contentType,
                        ...capture.parser.diagnostics(),
                    });

                    try {
                        filter.disconnect();
                    } catch {
                        // The stream may already have stopped.
                    }
                };

                filter.onstop = () => {
                    activeCaptures.delete(details.requestId);

                    if (capture.cancelled) {
                        try { filter.close(); } catch { /* already closed */ }
                        return;
                    }

                    if (capture.settled) {
                        try { filter.close(); } catch { /* already closed */ }
                        return;
                    }

                    try {
                        const trailingText = capture.decoder.decode();
                        if (trailingText) capture.parser.push(trailingText, 0);
                        capture.parser.flush();

                        if (capture.streamError) {
                            throw new Error(capture.streamError);
                        }

                        if (
                            capture.contentType &&
                            !capture.contentType.toLowerCase().includes("text/event-stream")
                        ) {
                            throw new Error(
                                "The ChatGPT conversation response was not an SSE stream. " +
                                JSON.stringify({
                                    responseStatus: capture.responseStatus,
                                    contentType: capture.contentType,
                                })
                            );
                        }

                        const response = capture.parser.getResult();
                        capture.settled = true;

                        console.info("[PromptFlow] Network response stream captured completely.", {
                            captureId: capture.captureId,
                            requestId: capture.requestId,
                            responseStatus: capture.responseStatus,
                            contentType: capture.contentType,
                            ...response.diagnostics,
                        });

                        void notifyTab(capture.tabId, {
                            type: "PROMPTFLOW_STREAM_CAPTURE_COMPLETE",
                            captureId: capture.captureId,
                            response,
                        });
                    } catch (error) {
                        sendCaptureError(capture, error?.message || String(error), {
                            responseStatus: capture.responseStatus,
                            contentType: capture.contentType,
                            ...capture.parser.diagnostics(),
                        });
                    } finally {
                        try { filter.close(); } catch { /* already closed */ }
                    }
                };

                console.info("[PromptFlow] Capturing ChatGPT conversation response at the network layer.", {
                    captureId: capture.captureId,
                    requestId: capture.requestId,
                    tabId: capture.tabId,
                    method: details.method,
                });
            } catch (error) {
                activeCaptures.delete(details.requestId);
                sendCaptureError(capture, "Firefox could not attach to the ChatGPT response stream: " +
                    (error?.message || String(error)));
            }

            return {};
        },
        {
            urls: CHATGPT_CONVERSATION_URLS,
            types: ["xmlhttprequest"],
        },
        ["blocking"]
    );

    browser.webRequest.onHeadersReceived.addListener(
        (details) => {
            const capture = activeCaptures.get(details.requestId);
            if (!capture) return;

            capture.responseStatus = details.statusCode;
            const contentTypeHeader = details.responseHeaders?.find(
                (header) => header.name?.toLowerCase() === "content-type"
            );
            capture.contentType = contentTypeHeader?.value || null;
        },
        {
            urls: CHATGPT_CONVERSATION_URLS,
            types: ["xmlhttprequest"],
        },
        ["responseHeaders"]
    );

    console.info("[PromptFlow] Firefox network-level ChatGPT response capture installed.");
}

export { installChatGPTResponseCapture };
