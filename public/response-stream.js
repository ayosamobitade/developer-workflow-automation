(() => {
    "use strict";

    const BRIDGE_SOURCE = "PROMPTFLOW_MAIN_WORLD";
    const CONTENT_SOURCE = "PROMPTFLOW_CONTENT";

    // ChatGPT's internal conversation endpoint changes over time. Do not
    // bind capture to one guessed pathname: while armed, identify the actual
    // response by its SSE content type and let the stream parser validate it.

    if (window.__PROMPTFLOW_STREAM_OBSERVER__) {
        return;
    }

    window.__PROMPTFLOW_STREAM_OBSERVER__ = true;

    let armedCaptureId = null;
    let armedTimer = null;
    const SSE_DISCOVERY_TIMEOUT_MS = 45000;

    function clearArmedTimer() {
        if (armedTimer) {
            clearTimeout(armedTimer);
            armedTimer = null;
        }
    }

    function sendToContent(type, captureId, payload = {}) {
        window.postMessage(
            {
                source: BRIDGE_SOURCE,
                type,
                captureId,
                ...payload,
            },
            location.origin
        );
    }

    function getRequestDetails(input) {
        try {
            if (typeof input === "string" || input instanceof URL) {
                const url = new URL(String(input), location.href);
                return {
                    url: url.href,
                    sameOrigin: url.origin === location.origin,
                    method: "GET",
                };
            }

            if (input instanceof Request) {
                const url = new URL(input.url, location.href);
                return {
                    url: url.href,
                    sameOrigin: url.origin === location.origin,
                    method: input.method || "GET",
                };
            }

            if (input && typeof input === "object") {
                const rawUrl = input.url || input.href;
                if (!rawUrl) return null;
                const url = new URL(rawUrl, location.href);
                return {
                    url: url.href,
                    sameOrigin: url.origin === location.origin,
                    method: input.method || "GET",
                };
            }

            return null;
        } catch (error) {
            console.warn("[PromptFlow] Could not inspect fetch request.", error);
            return null;
        }
    }

    function parseSSEBlock(block) {
        let eventName = "";

        const dataLines = [];

        for (const line of block.split(/\r?\n/)) {
            if (line.startsWith("event:")) {
                eventName = line.slice(6).trim();
            }

            if (line.startsWith("data:")) {
                dataLines.push(
                    line.slice(5).replace(/^ /, "")
                );
            }
        }

        if (!dataLines.length) {
            return null;
        }

        let data;

        try {
            data = JSON.parse(dataLines.join("\n"));
        } catch {
            return null;
        }

        return { eventName, data };
    }

    function createCaptureState(captureId) {
        return {
            captureId,
            text: "",
            sawContent: false,
            status: null,
            endTurn: false,
            isComplete: false,
            terminalSeen: false,
            startedAt: Date.now(),
            diagnostics: {
                eventNames: {},
                dataTypes: {},
                patchPaths: {},
                patchOperations: {},
                patchValueTypes: {},
                messageRoles: {},
                messageTypes: {},
                eventCount: 0,
                patchCount: 0,
            },
        };
    }

    function recordEventDiagnostics(state, eventName, data) {
        const diagnostics = state.diagnostics;
        const type = typeof data?.type === "string" ? data.type : "(no data.type)";
        diagnostics.eventCount += 1;
        diagnostics.eventNames[eventName || "(no event)"] =
            (diagnostics.eventNames[eventName || "(no event)"] || 0) + 1;
        diagnostics.dataTypes[type] = (diagnostics.dataTypes[type] || 0) + 1;

        const inspectMessage = (message) => {
            if (!message || typeof message !== "object") return;
            if (typeof message.author?.role === "string") {
                const role = message.author.role;
                diagnostics.messageRoles[role] = (diagnostics.messageRoles[role] || 0) + 1;
            }
            if (typeof message.message_type === "string") {
                const messageType = message.message_type;
                diagnostics.messageTypes[messageType] =
                    (diagnostics.messageTypes[messageType] || 0) + 1;
            }
        };

        inspectMessage(data.message);
        inspectMessage(data);

        const recordPatch = (patch) => {
            if (!patch || typeof patch !== "object") return;
            diagnostics.patchCount += 1;
            const path = typeof patch.p === "string" ? patch.p : "(no path)";
            const operation = typeof patch.o === "string" ? patch.o : "(no operation)";
            const valueType = Array.isArray(patch.v) ? "array" : typeof patch.v;
            diagnostics.patchPaths[path] = (diagnostics.patchPaths[path] || 0) + 1;
            diagnostics.patchOperations[operation] =
                (diagnostics.patchOperations[operation] || 0) + 1;
            diagnostics.patchValueTypes[valueType] =
                (diagnostics.patchValueTypes[valueType] || 0) + 1;
            inspectMessage(patch.v);
        };

        if (Array.isArray(data?.v)) {
            for (const patch of data.v) recordPatch(patch);
        } else {
            recordPatch(data);
        }
    }

    /*
     * APPLY ONE JSON PATCH OPERATION
     */

    function applyPatch(state, patch) {
        if (!patch || typeof patch !== "object") {
            return;
        }

        if (
            patch.p === "/message/content/parts/0" &&
            typeof patch.v === "string"
        ) {
            if (
                patch.o === "replace" ||
                patch.o === "add"
            ) {
                state.text = patch.v;
            } else if (patch.o === "append") {
                state.text += patch.v;
            } else {
                return;
            }

            state.sawContent = true;
            return;
        }

        if (patch.p === "/message/status") {
            if (
                patch.o === "replace" ||
                patch.o === "add"
            ) {
                state.status = patch.v;
            }

            return;
        }

        if (patch.p === "/message/end_turn") {
            state.endTurn = patch.v === true;
            return;
        }

        if (
            patch.p === "/message/metadata" &&
            patch.v &&
            typeof patch.v === "object"
        ) {
            state.isComplete =
                patch.v.is_complete === true ||
                state.isComplete;
        }
    }

    /*
     * APPLY CHATGPT DELTA
     */

    function applyDelta(state, eventName, item) {
        if (eventName !== "delta") {
            return;
        }

        if (!item || typeof item !== "object") {
            return;
        }

        // Current ChatGPT format: batched JSON Patch operations.
        if (Array.isArray(item.v)) {
            for (const patch of item.v) {
                applyPatch(state, patch);
            }

            return;
        }

        // Individual JSON Patch operation.
        if (typeof item.p === "string") {
            applyPatch(state, item);
            return;
        }

        // Compact ChatGPT text delta.
        if (
            typeof item.v === "string" &&
            !Object.prototype.hasOwnProperty.call(item, "p")
        ) {
            state.text += item.v;
            state.sawContent = true;
        }
    }

    /*
     * FINAL RESPONSE VALIDATION
     */

    function validateCompletedCapture(state) {
        if (!state.terminalSeen) {
            throw new Error(
                "ChatGPT did not send its message_stream_complete event."
            );
        }

        if (state.status !== "finished_successfully") {
            throw new Error(
                "ChatGPT did not confirm successful message completion."
            );
        }

        if (!state.endTurn) {
            throw new Error(
                "ChatGPT did not confirm that the assistant turn ended."
            );
        }

        if (!state.isComplete) {
            throw new Error(
                "ChatGPT did not confirm that the message is complete."
            );
        }

        if (!state.sawContent || !state.text.trim()) {
            throw new Error(
                "ChatGPT completed the stream without providing response text."
            );
        }

        return {
            text: state.text,
            completedAt: Date.now(),
            duration: Date.now() - state.startedAt,
            source: "chatgpt_stream",
            diagnostics: state.diagnostics,
        };
    }

    /*
     * STREAM CAPTURE
     */

    async function captureResponse(response, captureId) {
        if (!response.ok) {
            sendToContent("ERROR", captureId, {
                error: `ChatGPT returned HTTP ${response.status}.`,
            });

            return;
        }

        const contentType =
            response.headers.get("content-type") || "";

        if (
            !contentType.toLowerCase().includes(
                "text/event-stream"
            )
        ) {
            sendToContent("ERROR", captureId, {
                error:
                    "ChatGPT's response was not an SSE stream.",
            });

            return;
        }

        if (!response.body) {
            sendToContent("ERROR", captureId, {
                error:
                    "ChatGPT returned an empty response stream.",
            });

            return;
        }

        sendToContent("STARTED", captureId);

        const state = createCaptureState(captureId);

        const reader = response.clone().body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";

        function processBlock(block) {
            const parsed = parseSSEBlock(block);

            if (!parsed) {
                return;
            }

            const { eventName, data } = parsed;
            recordEventDiagnostics(state, eventName, data);

            if (
                data.type === "message_stream_complete"
            ) {
                console.info(
                    "[PromptFlow] Terminal stream event:",
                    data
                );

                console.info(
                    "[PromptFlow] Capture state at completion:",
                    {
                        status: state.status,
                        endTurn: state.endTurn,
                        isComplete: state.isComplete,
                        sawContent: state.sawContent,
                        textLength: state.text.length,
                        diagnostics: state.diagnostics,
                    }
                );

                state.terminalSeen = true;

                // ChatGPT can emit message_stream_complete without a separate
                // /message/metadata is_complete patch. Treat the terminal event
                // as completion confirmation only when the assistant message
                // also reports a successful status and a completed turn.
                if (
                    state.status === "finished_successfully" &&
                    state.endTurn === true
                ) {
                    state.isComplete = true;
                }

                return;
            }

            applyDelta(state, eventName, data);
        }

        function processBuffer() {
            const blocks = buffer.split(/\r?\n\r?\n/);

            buffer = blocks.pop() || "";

            for (const block of blocks) {
                if (!block.trim()) {
                    continue;
                }

                processBlock(block);

                if (state.terminalSeen) {
                    break;
                }
            }
        }

        try {
            while (!state.terminalSeen) {
                const { value, done } = await reader.read();

                if (done) {
                    buffer += decoder.decode();
                    processBuffer();

                    if (
                        buffer.trim() &&
                        !state.terminalSeen
                    ) {
                        processBlock(buffer);
                    }

                    buffer = "";
                    break;
                }

                buffer += decoder.decode(value, {
                    stream: true,
                });

                processBuffer();
            }

            if (!state.terminalSeen) {
                throw new Error(
                    "ChatGPT's response stream ended before its completion event."
                );
            }

            const result = validateCompletedCapture(state);

            sendToContent("COMPLETE", captureId, {
                response: result,
            });
        } catch (error) {
            if (state.terminalSeen) {
                try {
                    const result = validateCompletedCapture(state);

                    sendToContent("COMPLETE", captureId, {
                        response: result,
                    });

                    return;
                } catch (validationError) {
                    error = validationError;
                }
            }

            sendToContent("ERROR", captureId, {
                error:
                    error.message ||
                    "ChatGPT response capture failed.",
            });
        } finally {
            try {
                await reader.cancel();
            } catch {
                // ChatGPT may already have aborted the cloned stream.
            }
        }
    }

    /*
     * CONTENT SCRIPT BRIDGE
     */

    window.addEventListener("message", (event) => {
        if (
            event.source !== window ||
            event.origin !== location.origin
        ) {
            return;
        }

        const message = event.data;

        if (message?.source !== CONTENT_SOURCE) {
            return;
        }

        if (message.type === "PING") {
            sendToContent("READY", null);
            return;
        }

        if (
            message.type === "ARM" &&
            typeof message.captureId === "string"
        ) {
            clearArmedTimer();
            armedCaptureId = message.captureId;

            armedTimer = setTimeout(() => {
                if (armedCaptureId !== message.captureId) return;
                armedCaptureId = null;
                armedTimer = null;
                sendToContent("ERROR", message.captureId, {
                    error: "No same-origin SSE response was detected after sending the prompt. PromptFlow will use rendered-response recovery.",
                });
            }, SSE_DISCOVERY_TIMEOUT_MS);

            console.info("[PromptFlow] MAIN received ARM.", {
                captureId: armedCaptureId,
            });

            sendToContent("ARMED", armedCaptureId);
            return;
        }

        if (
            message.type === "CANCEL" &&
            message.captureId === armedCaptureId
        ) {
            console.info("[PromptFlow] MAIN received CANCEL.");
            clearArmedTimer();
            armedCaptureId = null;
        }
    });

    /*
     * FETCH INTERCEPTION
     */

    const originalFetch = window.fetch;

    window.fetch = async function (...args) {
        const request = getRequestDetails(args[0]);
        const effectiveMethod = String(args[1]?.method || request?.method || "GET").toUpperCase();
        const captureId = request?.sameOrigin ? armedCaptureId : null;

        let response;

        try {
            response = await Reflect.apply(originalFetch, this, args);
        } catch (error) {
            // An unrelated request can fail while PromptFlow is armed. Do not
            // fail the capture until a candidate response has been identified.
            if (captureId) {
                console.debug("[PromptFlow] Fetch failed while observing response.", {
                    url: request.url,
                    method: request.method,
                    error: error?.message || String(error),
                });
            }
            throw error;
        }

        if (captureId) {
            const contentType = response.headers.get("content-type") || "";
            console.debug("[PromptFlow] Observed same-origin fetch while armed.", {
                url: request.url,
                method: effectiveMethod,
                status: response.status,
                contentType,
            });

            if (
                effectiveMethod === "POST" &&
                contentType.toLowerCase().includes("text/event-stream")
            ) {
                // Claim the first same-origin SSE response after the prompt is
                // sent. The SSE parser below verifies that it is an assistant
                // response before returning it to the extension.
                clearArmedTimer();
                armedCaptureId = null;

                console.info("[PromptFlow] SSE response detected; capturing.", {
                    url: request.url,
                    captureId,
                });

                captureResponse(response, captureId).catch((error) => {
                    sendToContent("ERROR", captureId, {
                        error: error.message || "Unexpected response capture failure.",
                    });
                });
            }
        }

        return response;
    };

    /*
     * XHR DIAGNOSTICS
     *
     * ChatGPT may move a request from fetch to XMLHttpRequest. We do not
     * consume or modify XHR responses here; we only log matching activity
     * while a capture is armed so the transport can be identified safely.
     */

    const originalXHROpen = XMLHttpRequest.prototype.open;
    const originalXHRSend = XMLHttpRequest.prototype.send;

    XMLHttpRequest.prototype.open = function (method, url, ...rest) {
        try {
            const parsedUrl = new URL(String(url), location.href);
            this.__promptFlowRequestDetails = {
                method: String(method || "GET").toUpperCase(),
                url: parsedUrl.href,
                sameOrigin: parsedUrl.origin === location.origin,
            };
        } catch {
            this.__promptFlowRequestDetails = null;
        }

        return Reflect.apply(originalXHROpen, this, [method, url, ...rest]);
    };

    XMLHttpRequest.prototype.send = function (...args) {
        const request = this.__promptFlowRequestDetails;

        if (armedCaptureId && request?.sameOrigin) {
            const captureId = armedCaptureId;
            this.addEventListener("loadend", () => {
                let contentType = "";
                try {
                    contentType = this.getResponseHeader("content-type") || "";
                } catch {
                    // The request may have been blocked or aborted.
                }

                console.debug("[PromptFlow] Observed same-origin XHR while armed.", {
                    url: request.url,
                    method: request.method,
                    status: this.status,
                    contentType,
                    captureId,
                });
            }, { once: true });
        }

        return Reflect.apply(originalXHRSend, this, args);
    };

    console.log(
        "[PromptFlow] MAIN-world response observer installed."
    );
})();