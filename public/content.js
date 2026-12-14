// const RESPONSE_TIMEOUT_MS = 10 * 60 * 1000;
// const RESPONSE_START_TIMEOUT_MS = 2 * 60 * 1000;
// const RESPONSE_STABLE_MS = 6000;
// const RESPONSE_CHECK_INTERVAL_MS = 250;


// const RESPONSE_TIMEOUT_MS = 10 * 60 * 1000;

// function isVisible(element) {
//     if (!element) return false;

//     const style = window.getComputedStyle(element);
//     const rect = element.getBoundingClientRect();

//     return (
//         style.display !== "none" &&
//         style.visibility !== "hidden" &&
//         rect.width > 0 &&
//         rect.height > 0
//     );
// }


// function findChatGPTComposer() {
//     const selectors = [
//         "#prompt-textarea",
//         '[data-testid="prompt-textarea"]',
//         '[contenteditable="true"][role="textbox"][aria-label="Ask ChatGPT"]',
//         '[contenteditable="true"][role="textbox"][aria-label="Ask anything"]',
//         '[contenteditable="true"][role="textbox"]',
//         "form textarea",
//     ];

//     const candidates = new Set();

//     for (const selector of selectors) {
//         document.querySelectorAll(selector).forEach((element) => {
//             candidates.add(element);
//         });
//     }

//     const validCandidates = [...candidates].filter((element) => {
//         const rect = element.getBoundingClientRect();

//         if (
//             !isVisible(element) ||
//             rect.bottom <= 0 ||
//             rect.top >= window.innerHeight ||
//             rect.right <= 0 ||
//             rect.left >= window.innerWidth
//         ) {
//             return false;
//         }

//         // Never select assistant writing blocks or code editors.
//         if (
//             element.closest(
//                 ".writing-block-editor, [data-markdown-copy-content='true'], .cm-content"
//             )
//         ) {
//             return false;
//         }

//         if (
//             element.matches("textarea") &&
//             (element.disabled || element.readOnly)
//         ) {
//             return false;
//         }

//         return (
//             element.isContentEditable ||
//             element.matches("textarea")
//         );
//     });

//     validCandidates.sort((a, b) => {
//         const aIsComposer =
//             a.getAttribute("aria-label") === "Ask ChatGPT";

//         const bIsComposer =
//             b.getAttribute("aria-label") === "Ask ChatGPT";

//         if (aIsComposer !== bIsComposer) {
//             return aIsComposer ? -1 : 1;
//         }

//         return (
//             b.getBoundingClientRect().bottom -
//             a.getBoundingClientRect().bottom
//         );
//     });

//     return validCandidates[0] || null;
// }


// function insertIntoComposer(editor, prompt) {
//     editor.focus();

//     if (editor instanceof HTMLTextAreaElement) {
//         const setter = Object.getOwnPropertyDescriptor(
//             HTMLTextAreaElement.prototype,
//             "value"
//         ).set;

//         setter.call(editor, prompt);

//         editor.dispatchEvent(
//             new InputEvent("input", {
//                 bubbles: true,
//                 inputType: "insertText",
//                 data: prompt,
//             })
//         );

//         editor.dispatchEvent(
//             new Event("change", { bubbles: true })
//         );

//         return;
//     }

//     const selection = window.getSelection();
//     const range = document.createRange();

//     range.selectNodeContents(editor);

//     selection.removeAllRanges();
//     selection.addRange(range);

//     const inserted = document.execCommand(
//         "insertText",
//         false,
//         prompt
//     );

//     if (!inserted) {
//         editor.replaceChildren(
//             document.createTextNode(prompt)
//         );

//         editor.dispatchEvent(
//             new InputEvent("input", {
//                 bubbles: true,
//                 inputType: "insertText",
//                 data: prompt,
//             })
//         );
//     }

//     editor.focus();
// }



// function findSendButton(editor) {
//     const selectors = [
//         'button[data-testid="send-button"]',
//         '[data-testid="send-button"]',
//         'button[aria-label="Send prompt"]',
//         'button[aria-label="Send message"]',
//         'button[aria-label="Send"]',
//         'button[type="submit"]',
//     ];

//     let current = editor;

//     // Search the composer and its surrounding containers.
//     for (let depth = 0; current && depth < 10; depth++) {
//         for (const selector of selectors) {
//             const buttons = current.querySelectorAll(selector);

//             for (const button of buttons) {
//                 const rect = button.getBoundingClientRect();

//                 if (
//                     isVisible(button) &&
//                     rect.bottom > 0 &&
//                     rect.top < window.innerHeight &&
//                     !button.disabled &&
//                     button.getAttribute("aria-disabled") !== "true"
//                 ) {
//                     return button;
//                 }
//             }
//         }

//         current = current.parentElement;
//     }

//     return null;
// }


// async function waitForSendButton(editor, timeout = 3000) {
//     const startedAt = Date.now();

//     while (
//         Date.now() - startedAt < timeout &&
//         editor.isConnected
//     ) {
//         const button = findSendButton(editor);

//         if (button) {
//             return button;
//         }

//         await new Promise((resolve) =>
//             setTimeout(resolve, 100)
//         );
//     }

//     return null;
// }


// /*
//  * CHATGPT RESPONSE DETECTION
//  */


// function getAssistantMessages() {
//     return Array.from(
//         document.querySelectorAll("main h4")
//     )
//         .filter(
//             (heading) =>
//                 heading.innerText?.trim() === "ChatGPT said:"
//         )
//         .map((heading) => heading.parentElement)
//         .filter(Boolean)
//         .filter(isVisible);
// }


// function getLatestAssistantMessage() {
//     const messages = getAssistantMessages();

//     return messages.length
//         ? messages[messages.length - 1]
//         : null;
// }


// // function getAssistantMessageText(element) {
// //     if (!element) return "";

// //     const contentElements = Array.from(element.children)
// //         .filter(
// //             (child) =>
// //                 !(
// //                     child.tagName === "H4" &&
// //                     child.innerText?.trim() === "ChatGPT said:"
// //                 )
// //         );

// //     return contentElements
// //         .map((child) => child.innerText || child.textContent || "")
// //         .join("\n")
// //         .trim();
// // }


// function getAssistantMessageText(element) {
//     if (!element) return "";

//     // Clone the message for safe DOM manipulation.
//     const clone = element.cloneNode(true);

//     // Get code surfaces from both the original and cloned messages.
//     const originalSurfaces = Array.from(
//         element.querySelectorAll('[class*="CodeSurface"]')
//     );

//     const clonedSurfaces = Array.from(
//         clone.querySelectorAll('[class*="CodeSurface"]')
//     );

//     // Retrieve the complete source from the ORIGINAL CodeMirror instances.
//     for (let index = 0; index < clonedSurfaces.length; index++) {
//         const originalSurface = originalSurfaces[index];
//         const clonedSurface = clonedSurfaces[index];

//         if (!originalSurface || !clonedSurface) continue;

//         const originalContent =
//             originalSurface.querySelector(".cm-content");

//         if (!originalContent) continue;

//         // Access CodeMirror on the original DOM, not the clone.
//         const editorView = originalContent.cmView?.view;

//         if (!editorView?.state?.doc) {
//             console.error(
//                 "[PromptFlow] Could not access the original CodeMirror editor."
//             );

//             throw new Error(
//                 "Could not retrieve the complete code block from ChatGPT. CodeMirror's editor instance was unavailable. The response was not captured."
//             );
//         }

//         // Read the entire document, including virtualized lines.
//         const sourceCode = editorView.state.doc.toString();

//         const pre = document.createElement("pre");
//         pre.textContent = sourceCode;

//         // Replace the cloned code surface with its complete source.
//         clonedSurface.replaceWith(pre);
//     }

//     // Exclude the assistant heading.
//     const contentElements = Array.from(clone.children).filter(
//         (child) =>
//             !(
//                 child.tagName === "H4" &&
//                 child.innerText?.trim() === "ChatGPT said:"
//             )
//     );

//     return contentElements
//         .map((child) => child.innerText || child.textContent || "")
//         .join("\n")
//         .trim();
// }

// // function findStopGeneratingButton() {
// //     const selectors = [
// //         'button[data-testid*="stop" i]',
// //         'button[aria-label*="stop" i]',
// //         'button[title*="stop" i]',
// //     ];

// //     for (const selector of selectors) {
// //         const buttons = document.querySelectorAll(selector);

// //         for (const button of buttons) {
// //             if (isVisible(button) && !button.disabled) {
// //                 return button;
// //             }
// //         }
// //     }

// //     return null;
// // }


// function findStopGeneratingButton() {
//     const selectors = [
//         'button[aria-label="Stop"]',
//         'button[data-testid*="stop" i]',
//         'button[aria-label*="stop" i]',
//         'button[title*="stop" i]',
//     ];

//     for (const selector of selectors) {
//         const buttons = document.querySelectorAll(selector);

//         for (const button of buttons) {
//             if (isVisible(button) && !button.disabled) {
//                 return button;
//             }
//         }
//     }

//     return null;
// }


// function isChatGPTGenerating() {
//     return Boolean(findStopGeneratingButton());
// }




// function getExpectedOutputIds(prompt) {
//     if (typeof prompt !== "string") return [];

//     const matches = prompt.matchAll(
//         /<<<PROMPTFLOW_OUTPUT_START:([^>\r\n]+)>>>/g
//     );

//     return [
//         ...new Set(
//             Array.from(matches, (match) => match[1].trim())
//                 .filter(Boolean)
//         ),
//     ];
// }


// /*
//  * WAIT FOR A NEW ASSISTANT RESPONSE
//  *
//  * Completion requires:
//  *
//  * 1. A new assistant message appears.
//  * 2. The response contains text.
//  * 3. ChatGPT's generation control disappears.
//  * 4. The response remains unchanged for a stability period.
//  *
//  * MutationObserver detects DOM changes.
//  * A short interval provides a fallback check.
//  */

// // function waitForAssistantResponse({
// //     previousSnapshot,
// //     timeout = RESPONSE_TIMEOUT_MS,
// // }) {
// //     return new Promise((resolve, reject) => {
// //         let observer = null;
// //         let interval = null;
// //         let timeoutTimer = null;

// //         let responseStarted = false;
// //         let responseStartedAt = null;
// //         let lastResponseText = "";
// //         let lastChangeAt = null;

// //         let settled = false;

// //         const startedAt = Date.now();

// //         function cleanup() {
// //             observer?.disconnect();

// //             if (interval) {
// //                 clearInterval(interval);
// //             }

// //             if (timeoutTimer) {
// //                 clearTimeout(timeoutTimer);
// //             }
// //         }

// //         function finish(error, result) {
// //             if (settled) return;

// //             settled = true;
// //             cleanup();

// //             if (error) {
// //                 reject(error);
// //             } else {
// //                 resolve(result);
// //             }
// //         }

// //         function checkResponse() {
// //             if (settled) return;

// //             const messages = getAssistantMessages();

// //             const latestMessage = messages.length
// //                 ? messages[messages.length - 1]
// //                 : null;

// //             if (!latestMessage) {
// //                 if (
// //                     Date.now() - startedAt >=
// //                     RESPONSE_START_TIMEOUT_MS
// //                 ) {
// //                     finish(
// //                         new Error(
// //                             "ChatGPT did not start a new assistant response within the allowed time."
// //                         )
// //                     );
// //                 }

// //                 return;
// //             }

// //             const responseText =
// //                 getAssistantMessageText(latestMessage);

// //             const isNewResponse =
// //                 latestMessage !== previousSnapshot?.element ||
// //                 messages.length > (previousSnapshot?.count || 0) ||
// //                 (
// //                     latestMessage === previousSnapshot?.element &&
// //                     responseText !== previousSnapshot?.text
// //                 );

// //             if (!isNewResponse || !responseText) {
// //                 if (
// //                     Date.now() - startedAt >=
// //                     RESPONSE_START_TIMEOUT_MS
// //                 ) {
// //                     finish(
// //                         new Error(
// //                             "ChatGPT did not start a new assistant response within the allowed time."
// //                         )
// //                     );
// //                 }

// //                 return;
// //             }

// //             const now = Date.now();

// //             if (!responseStarted) {
// //                 responseStarted = true;
// //                 responseStartedAt = now;
// //                 lastResponseText = responseText;
// //                 lastChangeAt = now;
// //             } else if (responseText !== lastResponseText) {
// //                 lastResponseText = responseText;
// //                 lastChangeAt = now;
// //             }

// //             if (isChatGPTGenerating()) {
// //                 lastChangeAt = now;
// //                 return;
// //             }

// //             if (
// //                 now - lastChangeAt >= RESPONSE_STABLE_MS
// //             ) {
// //                 finish(null, {
// //                     text: responseText,
// //                     completedAt: now,
// //                     duration: now - responseStartedAt,
// //                 });
// //             }
// //         }

// //         observer = new MutationObserver(checkResponse);

// //         observer.observe(document.body, {
// //             childList: true,
// //             subtree: true,
// //             characterData: true,
// //             attributes: true,
// //         });

// //         interval = setInterval(
// //             checkResponse,
// //             RESPONSE_CHECK_INTERVAL_MS
// //         );

// //         timeoutTimer = setTimeout(() => {
// //             finish(
// //                 new Error(
// //                     "Timed out while waiting for ChatGPT to complete its response."
// //                 )
// //             );
// //         }, timeout);

// //         checkResponse();
// //     });
// // }




// function waitForAssistantResponse({
//     previousSnapshot,
//     expectedOutputIds = [],
//     timeout = RESPONSE_TIMEOUT_MS,
// }) {
//     return new Promise((resolve, reject) => {
//         let observer = null;
//         let interval = null;
//         let timeoutTimer = null;

//         let responseStarted = false;
//         let responseStartedAt = null;

//         let generationObserved = false;

//         let lastResponseText = "";
//         let lastChangeAt = null;

//         let settled = false;

//         const startedAt = Date.now();

//         function cleanup() {
//             observer?.disconnect();

//             if (interval) {
//                 clearInterval(interval);
//             }

//             if (timeoutTimer) {
//                 clearTimeout(timeoutTimer);
//             }
//         }

//         function finish(error, result) {
//             if (settled) return;

//             settled = true;
//             cleanup();

//             if (error) {
//                 reject(error);
//             } else {
//                 resolve(result);
//             }
//         }

//         function hasAllExpectedEndMarkers(responseText) {
//             if (!expectedOutputIds.length) {
//                 return true;
//             }

//             return expectedOutputIds.every((id) =>
//                 responseText.includes(
//                     `<<<PROMPTFLOW_OUTPUT_END:${id}>>>`
//                 )
//             );
//         }

//         function checkResponse() {
//             if (settled) return;

//             const now = Date.now();
//             const isGenerating = isChatGPTGenerating();

//             // Record that ChatGPT genuinely entered generation.
//             if (isGenerating) {
//                 generationObserved = true;
//             }

//             const messages = getAssistantMessages();

//             const latestMessage = messages.length
//                 ? messages[messages.length - 1]
//                 : null;

//             if (!latestMessage) {
//                 if (
//                     now - startedAt >= RESPONSE_START_TIMEOUT_MS
//                 ) {
//                     finish(
//                         new Error(
//                             "ChatGPT did not start a new assistant response within the allowed time."
//                         )
//                     );
//                 }

//                 return;
//             }

//             const responseText =
//                 getAssistantMessageText(latestMessage);

//             const isNewResponse =
//                 latestMessage !== previousSnapshot?.element ||
//                 messages.length > (previousSnapshot?.count || 0) ||
//                 (
//                     latestMessage === previousSnapshot?.element &&
//                     responseText !== previousSnapshot?.text
//                 );

//             if (!isNewResponse || !responseText) {
//                 if (
//                     now - startedAt >= RESPONSE_START_TIMEOUT_MS
//                 ) {
//                     finish(
//                         new Error(
//                             "ChatGPT did not start a new assistant response within the allowed time."
//                         )
//                     );
//                 }

//                 return;
//             }

//             if (!responseStarted) {
//                 responseStarted = true;
//                 responseStartedAt = now;
//                 lastResponseText = responseText;
//                 lastChangeAt = now;
//             } else if (responseText !== lastResponseText) {
//                 lastResponseText = responseText;
//                 lastChangeAt = now;
//             }

//             // Never complete while ChatGPT is generating.
//             if (isGenerating) {
//                 lastChangeAt = now;
//                 return;
//             }

//             // Do not accept a response until generation was observed.
//             if (!generationObserved) {
//                 return;
//             }

//             // Workflow responses must contain all expected end markers.
//             // This prevents a partial response from being accepted.
//             if (!hasAllExpectedEndMarkers(responseText)) {
//                 return;
//             }

//             // Require the completed response to remain unchanged.
//             if (
//                 now - lastChangeAt >= RESPONSE_STABLE_MS
//             ) {
//                 finish(null, {
//                     text: responseText,
//                     completedAt: now,
//                     duration: now - responseStartedAt,
//                 });
//             }
//         }

//         observer = new MutationObserver(checkResponse);

//         observer.observe(document.body, {
//             childList: true,
//             subtree: true,
//             characterData: true,
//             attributes: true,
//         });

//         interval = setInterval(
//             checkResponse,
//             RESPONSE_CHECK_INTERVAL_MS
//         );

//         timeoutTimer = setTimeout(() => {
//             finish(
//                 new Error(
//                     "Timed out while waiting for ChatGPT to complete its response. The response may be incomplete or missing one or more expected output end markers."
//                 )
//             );
//         }, timeout);

//         checkResponse();
//     });
// }





// /*
//  * PROMPT HANDLER
//  */


// const RESPONSE_TIMEOUT_MS = 10 * 60 * 1000;

function isVisible(element) {
    if (!element) return false;
    const style = window.getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    return style.display !== "none" &&
        style.visibility !== "hidden" &&
        rect.width > 0 &&
        rect.height > 0;
}

function findChatGPTComposer() {
    const selectors = [
        "#prompt-textarea",
        '[data-testid="prompt-textarea"]',
        '[contenteditable="true"][role="textbox"]',
        "form textarea",
    ];
    const candidates = [...new Set(
        selectors.flatMap((selector) => [...document.querySelectorAll(selector)])
    )];

    return candidates
        .filter((element) => {
            if (!isVisible(element) || !element.isConnected) return false;
            if (element.matches("textarea") && (element.disabled || element.readOnly)) return false;
            if (element.closest(".cm-content, [data-markdown-copy-content='true']")) return false;
            return element.isContentEditable || element instanceof HTMLTextAreaElement;
        })
        .sort((a, b) => {
            const aPreferred = a.id === "prompt-textarea" ||
                a.getAttribute("data-testid") === "prompt-textarea";
            const bPreferred = b.id === "prompt-textarea" ||
                b.getAttribute("data-testid") === "prompt-textarea";
            if (aPreferred !== bPreferred) return aPreferred ? -1 : 1;
            return b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom;
        })[0] || null;
}

function insertIntoComposer(editor, prompt) {
    editor.focus();

    if (editor instanceof HTMLTextAreaElement) {
        const setter = Object.getOwnPropertyDescriptor(
            HTMLTextAreaElement.prototype,
            "value"
        )?.set;
        if (!setter) throw new Error("ChatGPT's text composer cannot be updated.");
        setter.call(editor, prompt);
        editor.dispatchEvent(new InputEvent("input", {
            bubbles: true,
            inputType: "insertText",
            data: prompt,
        }));
        editor.dispatchEvent(new Event("change", { bubbles: true }));
        return;
    }

    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(editor);
    selection.removeAllRanges();
    selection.addRange(range);

    const inserted = document.execCommand("insertText", false, prompt);
    if (!inserted) {
        editor.replaceChildren(document.createTextNode(prompt));
        editor.dispatchEvent(new InputEvent("input", {
            bubbles: true,
            inputType: "insertText",
            data: prompt,
        }));
    }
    editor.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: prompt }));
}

function findSendButton(editor) {
    const selectors = [
        'button[data-testid="send-button"]',
        '[data-testid="send-button"]',
        'button[aria-label="Send prompt"]',
        'button[aria-label="Send message"]',
        'button[aria-label="Send"]',
    ];
    let current = editor;
    for (let depth = 0; current && depth < 10; depth += 1, current = current.parentElement) {
        for (const selector of selectors) {
            const button = [...current.querySelectorAll(selector)].find((candidate) =>
                isVisible(candidate) &&
                !candidate.disabled &&
                candidate.getAttribute("aria-disabled") !== "true"
            );
            if (button) return button;
        }
    }
    return null;
}

async function waitForSendButton(editor, timeout = 5000) {
    const startedAt = Date.now();
    while (Date.now() - startedAt < timeout && editor.isConnected) {
        const button = findSendButton(editor);
        if (button) return button;
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return null;
}

function findStopGeneratingButton() {
    const selectors = [
        'button[data-testid*="stop" i]',
        'button[aria-label*="stop" i]',
        'button[title*="stop" i]',
    ];
    for (const selector of selectors) {
        const button = [...document.querySelectorAll(selector)].find(
            (candidate) => isVisible(candidate) && !candidate.disabled
        );
        if (button) return button;
    }
    return null;
}

function isChatGPTGenerating() {
    return Boolean(findStopGeneratingButton());
}

/*
 * AUTHORITATIVE NETWORK RESPONSE CAPTURE
 *
 * Generated source is accepted only from Firefox's network-level response
 * capture. The rendered DOM is never used as a source or recovery mechanism.
 */
const RESPONSE_TIMEOUT_MS = 10 * 60 * 1000;

function getExpectedOutputIds(prompt) {
    if (typeof prompt !== "string") return [];
    const matches = prompt.matchAll(/<<<PROMPTFLOW_OUTPUT_START:([^>\r\n]+)>>>/g);
    return [...new Set(Array.from(matches, (match) => match[1].trim()).filter(Boolean))];
}

function hasCompleteWorkflowOutput(responseText, expectedOutputIds) {
    if (typeof responseText !== "string" || !responseText.trim()) return false;
    if (!expectedOutputIds.length) return true;

    return expectedOutputIds.every((outputId) => {
        const startMarker = "<<<PROMPTFLOW_OUTPUT_START:" + outputId + ">>>";
        const endMarker = "<<<PROMPTFLOW_OUTPUT_END:" + outputId + ">>>";
        if (
            responseText.split(startMarker).length - 1 !== 1 ||
            responseText.split(endMarker).length - 1 !== 1
        ) return false;

        const startPosition = responseText.indexOf(startMarker);
        const endPosition = responseText.indexOf(endMarker);
        return endPosition > startPosition + startMarker.length &&
            Boolean(responseText.slice(startPosition + startMarker.length, endPosition).trim());
    });
}

function hasCompleteDependencyRequest(responseText) {
    if (typeof responseText !== "string" || !responseText.trim()) return false;

    const startMarker = "<<<PROMPTFLOW_DEPENDENCY_REQUEST_START>>>";
    const endMarker = "<<<PROMPTFLOW_DEPENDENCY_REQUEST_END>>>";
    if (
        responseText.split(startMarker).length - 1 !== 1 ||
        responseText.split(endMarker).length - 1 !== 1
    ) return false;

    const start = responseText.indexOf(startMarker) + startMarker.length;
    const end = responseText.indexOf(endMarker, start);
    if (end <= start) return false;

    let request;
    try {
        request = JSON.parse(responseText.slice(start, end).trim());
    } catch {
        return false;
    }

    if (typeof request?.path !== "string" || !request.path.trim()) return false;

    const path = request.path.trim().replace(/\\/g, "/");
    const segments = path.split("/");
    return Boolean(
        !path.startsWith("/") &&
        !/^[A-Za-z]:/.test(path) &&
        segments.every((segment) => segment && segment !== "." && segment !== "..") &&
        segments.at(-1) !== "__init__.py"
    );
}

function hasCompleteWorkflowResponse(responseText, expectedOutputIds) {
    return (
        hasCompleteDependencyRequest(responseText) ||
        hasCompleteWorkflowOutput(responseText, expectedOutputIds)
    );
}

function createResponseCapture({ responseTimeout = RESPONSE_TIMEOUT_MS } = {}) {
    const captureId = crypto.randomUUID();
    let settled = false;
    let resolveResponse;
    let rejectResponse;
    let responseTimer = null;

    const promise = new Promise((resolve, reject) => {
        resolveResponse = resolve;
        rejectResponse = reject;
    });

    function cleanup() {
        browser.runtime.onMessage.removeListener(handleRuntimeMessage);
        if (responseTimer) clearTimeout(responseTimer);
    }

    function finish(error, response) {
        if (settled) return;
        settled = true;
        cleanup();
        if (error) rejectResponse(error);
        else resolveResponse(response);
    }

    function handleRuntimeMessage(message, sender) {
        if (sender?.id !== browser.runtime.id || message?.captureId !== captureId) {
            return undefined;
        }

        if (message.type === "PROMPTFLOW_STREAM_CAPTURE_COMPLETE") {
            if (!message.response || typeof message.response.text !== "string") {
                finish(new Error("Firefox returned an invalid ChatGPT network capture."));
                return undefined;
            }
            finish(null, message.response);
        } else if (message.type === "PROMPTFLOW_STREAM_CAPTURE_ERROR") {
            const detail = message.diagnostics
                ? " Diagnostics: " + JSON.stringify(message.diagnostics)
                : "";
            finish(new Error((message.error || "ChatGPT network response capture failed.") + detail));
        }

        return undefined;
    }

    browser.runtime.onMessage.addListener(handleRuntimeMessage);

    responseTimer = setTimeout(() => {
        finish(new Error("Timed out waiting for ChatGPT's network response stream to complete."));
    }, responseTimeout);

    const ready = browser.runtime.sendMessage({
        type: "PROMPTFLOW_STREAM_CAPTURE_ARM",
        captureId,
    }).then((result) => {
        if (!result?.success) {
            throw new Error(result?.error || "Firefox could not arm network response capture.");
        }
        return true;
    }).catch((error) => {
        finish(error);
        throw error;
    });

    return {
        captureId,
        ready,
        promise,
        cancel(reason = "Response capture cancelled.") {
            void browser.runtime.sendMessage({
                type: "PROMPTFLOW_STREAM_CAPTURE_CANCEL",
                captureId,
            }).catch(() => {});
            finish(new Error(reason));
        },
    };
}

async function insertAndSendPrompt(prompt, shouldCapture = false) {
    const editor = findChatGPTComposer();
    if (!editor) {
        throw new Error("Could not find ChatGPT's message composer. Open a ChatGPT conversation and wait for it to finish loading.");
    }

    insertIntoComposer(editor, prompt);
    await delay(300);

    const composerText = editor instanceof HTMLTextAreaElement
        ? editor.value
        : editor.innerText || editor.textContent || "";
    const normalize = (value) => value.replace(/\s+/g, " ").trim();
    const expected = normalize(prompt);
    const actual = normalize(composerText);

    if (!actual.includes(expected.slice(0, Math.min(80, expected.length)))) {
        throw new Error("Prompt insertion could not be verified in ChatGPT's composer.");
    }
    if (!editor.isConnected) {
        throw new Error("ChatGPT's composer changed before the prompt could be sent.");
    }

    const sendButton = await waitForSendButton(editor);
    if (!sendButton) {
        throw new Error("The prompt is in ChatGPT's composer, but its Send button could not be found.");
    }

    let responseCapture = null;
    if (shouldCapture) {
        responseCapture = createResponseCapture({
            responseTimeout: RESPONSE_TIMEOUT_MS,
        });
        try {
            await responseCapture.ready;
        } catch (error) {
            responseCapture.cancel(error.message);
            throw error;
        }
    }

    sendButton.click();
    return { responseCapture, sent: true };
}

async function handlePromptMessage(message) {
    const shouldInsertOnly = message.type === "PROMPTFLOW_INSERT_PROMPT";
    const shouldSend = [
        "PROMPTFLOW_INSERT_AND_SEND",
        "PROMPTFLOW_INSERT_AND_WAIT",
    ].includes(message.type);
    const shouldWait = message.type === "PROMPTFLOW_INSERT_AND_WAIT";
    const prompt = message.prompt;

    if (typeof prompt !== "string" || !prompt.trim()) {
        return { success: false, error: "The prompt is empty." };
    }

    try {
        if (shouldSend && isChatGPTGenerating()) {
            throw new Error("ChatGPT is already generating a response. Wait for it to finish before starting another workflow task.");
        }

        if (shouldInsertOnly) {
            const editor = findChatGPTComposer();
            if (!editor) throw new Error("Could not find ChatGPT's message composer.");
            insertIntoComposer(editor, prompt);
            return { success: true, message: "Prompt inserted into ChatGPT." };
        }

        if (!shouldWait) {
            await insertAndSendPrompt(prompt, false);
            return { success: true, message: "Prompt inserted and sent to ChatGPT." };
        }

        const expectedOutputIds = getExpectedOutputIds(prompt);
        const sent = await insertAndSendPrompt(prompt, true);
        const responseCapture = sent.responseCapture;

        let streamedResponse;
        try {
            streamedResponse = await responseCapture.promise;
        } catch (error) {
            throw new Error(
                "PromptFlow stopped because it could not capture the authoritative ChatGPT network response. " +
                "No DOM fallback was used and the prompt was not automatically resubmitted. " +
                (error?.message || String(error))
            );
        }

        if (!hasCompleteWorkflowResponse(streamedResponse.text, expectedOutputIds)) {
            throw new Error(
                "ChatGPT's network stream completed, but the response did not contain every required output block. " +
                "PromptFlow did not use rendered-page content or write any generated file."
            );
        }

        console.info("[PromptFlow] Accepted complete response from Firefox's network stream.", {
            captureId: responseCapture.captureId,
            length: streamedResponse.text.length,
            duration: streamedResponse.duration,
            diagnostics: streamedResponse.diagnostics,
        });

        return {
            success: true,
            message: "ChatGPT completed its response.",
            response: streamedResponse,
        };
    } catch (error) {
        console.error("[PromptFlow] Prompt processing error:", error);
        return {
            success: false,
            error: error?.message || "An error occurred while processing the prompt.",
        };
    }
}

/*
 * EXTENSION MESSAGE LISTENER
 */


browser.runtime.onMessage.addListener((message) => {
    if (message?.type === "PROMPTFLOW_CONTENT_SCRIPT_PING") {
        return Promise.resolve({ success: true });
    }

    const supportedTypes = [
        "PROMPTFLOW_INSERT_PROMPT",
        "PROMPTFLOW_INSERT_AND_SEND",
        "PROMPTFLOW_INSERT_AND_WAIT",
    ];

    if (!supportedTypes.includes(message?.type)) {
        return undefined;
    }

    return handlePromptMessage(message);
});


console.log(
    "[PromptFlow] Content script loaded."
);