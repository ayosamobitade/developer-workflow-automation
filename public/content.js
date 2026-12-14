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
    // execCommand already dispatches the input event. Do not dispatch a
    // second synthetic event: React may process the same composer mutation twice.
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
 * RESPONSE RECOVERY
 *
 * If the network stream reports an error, inspect the rendered answer
 * before resending the original prompt.
 */
// Maximum time allowed for ChatGPT to finish one response.
const RESPONSE_TIMEOUT_MS = 10 * 60 * 1000;
const RESPONSE_RECOVERY_STABILITY_MS = 4000;
const RESPONSE_RECOVERY_START_TIMEOUT_MS = 60000;
const MAX_RESPONSE_ATTEMPTS = 1;

function getExpectedOutputIds(prompt) {
    if (typeof prompt !== "string") return [];
    const matches = prompt.matchAll(/<<<PROMPTFLOW_OUTPUT_START:([^>\r\n]+)>>>/g);
    return [...new Set(Array.from(matches, (match) => match[1].trim()).filter(Boolean))];
}

function getAssistantMessages() {
    // ChatGPT's current conversation DOM uses data-chatgpt-assistant-response
    // instead of the older data-message-author-role attribute.
    const messages = Array.from(
        document.querySelectorAll(
            '[data-message-author-role="assistant"], [data-chatgpt-assistant-response][data-final-response]'
        )
    ).filter(isVisible);
    if (messages.length) return messages;

    return Array.from(document.querySelectorAll("main h4"))
        .filter((heading) => heading.innerText?.trim() === "ChatGPT said:")
        .map((heading) => heading.parentElement)
        .filter(Boolean)
        .filter(isVisible);
}

function getAssistantMessageText(element) {
    if (!element) return "";

    const clone = element.cloneNode(true);
    const surfaceSelector = '[class*="CodeSurface"], .cm-editor, pre';
    const originalSurfaces = Array.from(
        element.querySelectorAll(surfaceSelector)
    ).filter((surface) => !surface.parentElement?.closest(surfaceSelector));
    const clonedSurfaces = Array.from(
        clone.querySelectorAll(surfaceSelector)
    ).filter((surface) => !surface.parentElement?.closest(surfaceSelector));

    if (originalSurfaces.length !== clonedSurfaces.length) {
        throw new Error(
            "ChatGPT's rendered code blocks changed during capture. PromptFlow refused to copy an incomplete response."
        );
    }

    for (let index = 0; index < originalSurfaces.length; index += 1) {
        const originalSurface = originalSurfaces[index];
        const clonedSurface = clonedSurfaces[index];
        const originalContent = originalSurface.querySelector(".cm-content");

        let sourceCode;

        if (originalContent) {
            const editorView = originalContent.cmView?.view;
            if (editorView?.state?.doc) {
                // Prefer CodeMirror's authoritative document when ChatGPT exposes it.
                sourceCode = editorView.state.doc.toString();
            } else {
                // Newer ChatGPT CodeMirror builds no longer expose cmView on
                // the DOM node. Read rendered lines only when the editor has
                // no virtualized spacer and no vertically hidden content.
                const scroller = originalSurface.querySelector(".cm-scroller");
                const lineElements = Array.from(originalContent.children)
                    .filter((child) => child.matches?.(".cm-line"));
                const hasVirtualSpacer = Boolean(
                    originalContent.querySelector(".cm-spacer") ||
                    scroller?.querySelector(".cm-spacer")
                );
                const hasUnrenderedVerticalContent = Boolean(
                    !scroller ||
                    scroller.scrollHeight > scroller.clientHeight + 1
                );

                if (
                    !lineElements.length ||
                    hasVirtualSpacer ||
                    hasUnrenderedVerticalContent
                ) {
                    throw new Error(
                        "ChatGPT's code editor does not expose a complete, non-virtualized source. PromptFlow refused to copy potentially truncated code."
                    );
                }

                sourceCode = lineElements
                    .map((line) => line.textContent || "")
                    .join("\n");

                const lastCodeLine = sourceCode
                    .split(/\r?\n/)
                    .map((line) => line.trim())
                    .filter(Boolean)
                    .at(-1) || "";

                if (/(?:\(|\[|\{|=|,|\.|\\|->|=>)\s*$/.test(lastCodeLine)) {
                    throw new Error(
                        "ChatGPT's rendered code ends with an incomplete expression. PromptFlow refused to copy potentially truncated code."
                    );
                }
            }
        } else if (originalSurface.matches("pre")) {
            // A semantic <pre> is a safe fallback because its text content is
            // source, unlike the surrounding code-block toolbar and labels.
            sourceCode = originalSurface.innerText || originalSurface.textContent || "";
        } else {
            throw new Error(
                "PromptFlow detected a ChatGPT code block but could not access its complete source. The response was not copied."
            );
        }

        if (!sourceCode.trim()) {
            throw new Error(
                "PromptFlow detected an empty rendered code block and refused to copy the response."
            );
        }

        const pre = document.createElement("pre");
        pre.textContent = sourceCode;

        // ChatGPT can render a language label and Run/Copy controls beside
        // the editor. Replace the whole code surface when possible so those
        // UI labels can never become part of the saved source file.
        const clonedParent = clonedSurface.parentElement;
        if (clonedParent) {
            Array.from(clonedParent.children).forEach((sibling) => {
                if (
                    sibling !== clonedSurface &&
                    sibling.querySelector(
                        "button, [role='toolbar'], [role='button']"
                    )
                ) {
                    sibling.remove();
                }
            });
        }

        clonedSurface.replaceWith(pre);
    }

    // Remove any remaining interactive response chrome. These controls are
    // not part of the assistant's message or the requested source file.
    clone.querySelectorAll(
        "button, [role='button'], [role='toolbar'], [data-testid*='copy' i], [data-testid*='run' i]"
    ).forEach((node) => node.remove());

    return (clone.innerText || clone.textContent || "").trim();
}

function getAssistantSnapshots() {
    const messages = getAssistantMessages();

    return messages
        .map((element, index) => {
            try {
                return {
                    element,
                    index,
                    count: messages.length,
                    text: getAssistantMessageText(element),
                };
            } catch (error) {
                console.warn(
                    "[PromptFlow] Skipping an unreadable assistant response candidate.",
                    { index, error: error?.message || String(error) }
                );
                return null;
            }
        })
        .filter((snapshot) => snapshot?.text);
}

function getAssistantSnapshot(expectedOutputIds = []) {
    const snapshots = getAssistantSnapshots();
    const completeSnapshots = expectedOutputIds.length
        ? snapshots.filter((snapshot) =>
            hasCompleteWorkflowResponse(snapshot.text, expectedOutputIds)
        )
        : [];

    // ChatGPT can expose more than one response container for the same
    // rendered turn. Prefer a candidate with every required output block;
    // only fall back to DOM order when no complete candidate is available.
    const selected = (
        completeSnapshots.length ? completeSnapshots : snapshots
    ).at(-1);

    return selected
        ? {
            ...selected,
            candidates: snapshots.map(({ element, text }) => ({ element, text })),
        }
        : {
            element: null,
            index: -1,
            count: snapshots.length,
            text: "",
            candidates: [],
        };
}

function hasCompleteWorkflowOutput(responseText, expectedOutputIds) {
    if (typeof responseText !== "string" || !responseText.trim()) return false;
    // A workflow response without declared output IDs cannot be considered
    // complete. Accepting an empty list would allow arbitrary short replies
    // to pass capture and reach the workflow writer.
    if (!Array.isArray(expectedOutputIds) || expectedOutputIds.length === 0) {
        return false;
    }

    return expectedOutputIds.every((outputId) => {
        const startMarker = "<<<PROMPTFLOW_OUTPUT_START:" + outputId + ">>>";
        const endMarker = "<<<PROMPTFLOW_OUTPUT_END:" + outputId + ">>>";
        if (
            responseText.split(startMarker).length - 1 !== 1 ||
            responseText.split(endMarker).length - 1 !== 1
        ) return false;

        const startPosition = responseText.indexOf(startMarker);
        const endPosition = responseText.indexOf(endMarker);

        if (endPosition <= startPosition + startMarker.length) {
            return false;
        }

        return Boolean(
            responseText
                .slice(startPosition + startMarker.length, endPosition)
                .trim()
        );
    });
}

async function waitForRenderedOutputIntegrity({
    previousSnapshot,
    streamedResponse,
    expectedOutputIds,
    timeout = 15000,
}) {
    const integrity = globalThis.PromptFlowResponseIntegrity;

    if (!integrity?.compareWorkflowOutputs) {
        throw new Error(
            "PromptFlow's response-integrity validator did not load. No generated files were accepted."
        );
    }

    const startedAt = Date.now();
    const stableFor = 1200;
    let matchingText = "";
    let matchingElement = null;
    let matchingSince = 0;

    while (Date.now() - startedAt < timeout) {
        const now = Date.now();
        let candidates = [];

        try {
            candidates = getAssistantSnapshots();
        } catch (error) {
            console.warn(
                "[PromptFlow] Waiting for a readable rendered response.",
                error
            );
        }

        const previousCandidates = previousSnapshot?.candidates || [
            {
                element: previousSnapshot?.element || null,
                text: previousSnapshot?.text || "",
            },
        ];

        const newCandidates = candidates.filter((candidate) =>
            !previousCandidates.some((previous) =>
                previous.element === candidate.element &&
                previous.text === candidate.text
            )
        );

        const completeCandidates = newCandidates.filter((candidate) =>
            hasCompleteWorkflowOutput(candidate.text, expectedOutputIds)
        );

        const matchingCandidate = completeCandidates.find((candidate) =>
            integrity.compareWorkflowOutputs(
                streamedResponse,
                candidate.text,
                expectedOutputIds
            ).valid
        );

        if (matchingCandidate) {
            if (
                matchingCandidate.text !== matchingText ||
                matchingCandidate.element !== matchingElement
            ) {
                matchingText = matchingCandidate.text;
                matchingElement = matchingCandidate.element;
                matchingSince = now;
            }

            if (!isChatGPTGenerating() && now - matchingSince >= stableFor) {
                return {
                    verified: true,
                    renderedResponse: matchingCandidate.text,
                    duration: now - startedAt,
                };
            }
        } else {
            matchingText = "";
            matchingElement = null;
            matchingSince = 0;
        }

        await delay(250);
    }

    const candidates = getAssistantSnapshots();
    const previousCandidates = previousSnapshot?.candidates || [];
    const completeCandidates = candidates.filter((candidate) =>
        !previousCandidates.some((previous) => previous.text === candidate.text) &&
        hasCompleteWorkflowOutput(candidate.text, expectedOutputIds)
    );

    if (completeCandidates.length) {
        const mismatch = integrity.compareWorkflowOutputs(
            streamedResponse,
            completeCandidates.at(-1).text,
            expectedOutputIds
        );

        throw new Error(
            "Response integrity check failed. The code captured from ChatGPT's response stream does not match the independently rendered source. PromptFlow refused to write the generated files. " +
            (mismatch.reason || "")
        );
    }

    throw new Error(
        "PromptFlow could not independently verify the generated source against ChatGPT's rendered response within 15 seconds. No generated files were written."
    );
}

function hasCompleteDependencyRequest(responseText) {
    if (typeof responseText !== "string" || !responseText.trim()) return false;

    const startMarker = "<<<PROMPTFLOW_DEPENDENCY_REQUEST_START>>>";
    const endMarker = "<<<PROMPTFLOW_DEPENDENCY_REQUEST_END>>>";

    if (
        responseText.split(startMarker).length - 1 !== 1 ||
        responseText.split(endMarker).length - 1 !== 1
    ) {
        return false;
    }

    const start = responseText.indexOf(startMarker) + startMarker.length;
    const end = responseText.indexOf(endMarker, start);
    if (end <= start) return false;

    let request;
    try {
        request = JSON.parse(responseText.slice(start, end).trim());
    } catch {
        return false;
    }

    if (typeof request?.path !== "string" || !request.path.trim()) {
        return false;
    }

    const path = request.path.trim().replace(/\\/g, "/");
    const segments = path.split("/");

    return Boolean(
        !path.startsWith("/") &&
        !/^[A-Za-z]:/.test(path) &&
        segments.every((segment) => segment && segment !== "." && segment !== "..") &&
        segments.at(-1) !== "__init__.py"
    );
}

function hasCompleteDependencyContextAcknowledgement(responseText, prompt) {
    if (
        typeof responseText !== "string" ||
        typeof prompt !== "string" ||
        !prompt.includes("PROMPTFLOW ADDITIONAL SOURCE FILE") ||
        !prompt.includes("<<<PROMPTFLOW_DEPENDENCY_SOURCE_START:") ||
        !prompt.includes("<<<PROMPTFLOW_DEPENDENCY_SOURCE_END:")
    ) {
        return false;
    }

    const acknowledgement = "<<<PROMPTFLOW_DEPENDENCY_CONTEXT_ACK>>>";
    return (
        responseText.split(acknowledgement).length - 1 === 1 &&
        responseText.trim().endsWith(acknowledgement)
    );
}

function hasCompleteWorkflowResponse(responseText, expectedOutputIds, prompt = "") {
    // Dependency requests and explicit source-context acknowledgements are
    // control-flow responses. Neither is treated as generated file content.
    return (
        hasCompleteDependencyRequest(responseText) ||
        hasCompleteDependencyContextAcknowledgement(responseText, prompt) ||
        hasCompleteWorkflowOutput(responseText, expectedOutputIds)
    );
}

function delay(milliseconds) {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function createResponseCapture({ responseTimeout = RESPONSE_TIMEOUT_MS } = {}) {
    const captureId = crypto.randomUUID();
    let settled = false;
    let resolveResponse;
    let rejectResponse;
    let resolveReady;
    let rejectReady;

    const promise = new Promise((resolve, reject) => {
        resolveResponse = resolve;
        rejectResponse = reject;
    });
    const ready = new Promise((resolve, reject) => {
        resolveReady = resolve;
        rejectReady = reject;
    });

    let responseTimer = null;
    let readyTimer = null;

    function cleanup() {
        window.removeEventListener("message", handleBridgeMessage);
        if (responseTimer) clearTimeout(responseTimer);
        if (readyTimer) clearTimeout(readyTimer);
    }

    function finish(error, response) {
        if (settled) return;
        settled = true;
        cleanup();
        if (error) rejectResponse(error);
        else resolveResponse(response);
    }

    function handleBridgeMessage(event) {
        if (event.source !== window || event.origin !== location.origin) return;
        const message = event.data;

        if (
            message?.source !== "PROMPTFLOW_MAIN_WORLD" ||
            message.captureId !== captureId
        ) return;

        if (message.type === "ARMED") {
            if (readyTimer) clearTimeout(readyTimer);
            resolveReady(true);
            return;
        }

        if (message.type === "COMPLETE") {
            if (!message.response || typeof message.response.text !== "string") {
                finish(new Error("ChatGPT's response stream returned an invalid capture."));
                return;
            }
            finish(null, message.response);
            return;
        }

        if (message.type === "ERROR") {
            finish(new Error(message.error || "ChatGPT response stream capture failed."));
        }
    }

    window.addEventListener("message", handleBridgeMessage);
    readyTimer = setTimeout(() => {
        const error = new Error(
            "PromptFlow could not arm ChatGPT's response-stream observer. Reload the ChatGPT tab and try again."
        );
        rejectReady(error);
        finish(error);
    }, 5000);

    window.postMessage({
        source: "PROMPTFLOW_CONTENT",
        type: "ARM",
        captureId,
    }, location.origin);

    responseTimer = setTimeout(() => {
        finish(new Error("Timed out while capturing ChatGPT's response stream."));
    }, responseTimeout);

    return {
        captureId,
        ready,
        promise,
        cancel(reason = "Response capture cancelled.") {
            window.postMessage({
                source: "PROMPTFLOW_CONTENT",
                type: "CANCEL",
                captureId,
            }, location.origin);
            finish(new Error(reason));
        },
    };
}

async function waitForAssistantResponseRecovery({
    previousSnapshot,
    expectedOutputIds,
    prompt,
    timeout = RESPONSE_TIMEOUT_MS,
}) {
    const startedAt = Date.now();
    let responseStarted = false;
    let lastResponseText = "";
    let lastResponseElement = null;
    let lastChangeAt = 0;

    while (Date.now() - startedAt < timeout) {
        const now = Date.now();
        const generating = isChatGPTGenerating();
        let candidates = [];

        try {
            candidates = getAssistantSnapshots();
        } catch (error) {
            console.warn("[PromptFlow] Waiting for rendered response to become readable.", error);
        }

        // Ignore old conversation messages. Evaluate every newly-created or
        // changed candidate instead of assuming the last DOM node is the
        // authoritative response container.
        const previousCandidates = previousSnapshot?.candidates || [
            {
                element: previousSnapshot?.element || null,
                text: previousSnapshot?.text || "",
            },
        ];

        const newCandidates = candidates.filter((candidate) =>
            !previousCandidates.some((previous) =>
                previous.text === candidate.text ||
                (
                    previous.element === candidate.element &&
                    previous.text === candidate.text
                )
            )
        );

        const completeCandidates = newCandidates.filter((candidate) =>
            hasCompleteWorkflowResponse(candidate.text, expectedOutputIds, prompt)
        );

        // A complete candidate wins even if another response wrapper appears
        // later in the DOM with only a partial rendering of the same answer.
        const selected = (
            completeCandidates.length ? completeCandidates : newCandidates
        ).at(-1);

        if (selected?.text) {
            const changed =
                !responseStarted ||
                selected.text !== lastResponseText ||
                selected.element !== lastResponseElement;

            if (changed) {
                responseStarted = true;
                lastResponseText = selected.text;
                lastResponseElement = selected.element;
                lastChangeAt = now;
            }

            if (generating) {
                lastChangeAt = now;
            } else if (now - lastChangeAt >= RESPONSE_RECOVERY_STABILITY_MS) {
                const complete = hasCompleteWorkflowResponse(
                    selected.text,
                    expectedOutputIds,
                    prompt
                );

                console.info(
                    "[PromptFlow] Selected rendered assistant response candidate.",
                    {
                        candidateCount: candidates.length,
                        newCandidateCount: newCandidates.length,
                        completeCandidateCount: completeCandidates.length,
                        selectedCandidateIndex: selected.index,
                        selectedLength: selected.text.length,
                        complete,
                    }
                );

                return {
                    text: selected.text,
                    completedAt: now,
                    duration: now - startedAt,
                    source: "chatgpt_dom_recovery",
                    complete,
                };
            }
        }

        if (
            !responseStarted &&
            !generating &&
            now - startedAt >= RESPONSE_RECOVERY_START_TIMEOUT_MS
        ) return null;

        await delay(250);
    }

    return null;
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

    if (actual !== expected) {
        throw new Error(
            "Prompt insertion failed integrity verification. The composer contains missing, extra, or altered text; PromptFlow did not submit it."
        );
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
        // Do not reject a prompt solely because it has no file-output IDs.
        // A dependency-resolution turn is a valid control-flow response and
        // is validated independently by hasCompleteDependencyRequest().
        // Ordinary file output still fails closed in
        // hasCompleteWorkflowOutput() when no expected IDs are available.
        let lastError = null;

        for (let attempt = 1; attempt <= MAX_RESPONSE_ATTEMPTS; attempt += 1) {
            if (isChatGPTGenerating()) {
                throw new Error("ChatGPT is already generating a response. PromptFlow will not submit a duplicate prompt.");
            }

            let previousSnapshot;
            try {
                previousSnapshot = getAssistantSnapshot();
            } catch {
                previousSnapshot = { element: null, count: 0, text: "" };
            }

            let responseCapture = null;
            let promptWasSent = false;
            let integrityCheckFailed = false;

            try {
                const sent = await insertAndSendPrompt(prompt, true);
                responseCapture = sent.responseCapture;
                promptWasSent = sent.sent;

                const streamedResponse = await responseCapture.promise;
                if (hasCompleteWorkflowResponse(streamedResponse.text, expectedOutputIds, prompt)) {
                    if (expectedOutputIds.length > 0 && hasCompleteWorkflowOutput(streamedResponse.text, expectedOutputIds)) {
                        try {
                            const integrityResult = await waitForRenderedOutputIntegrity({
                                previousSnapshot,
                                streamedResponse: streamedResponse.text,
                                expectedOutputIds,
                            });

                            streamedResponse.integrityVerified = true;
                            streamedResponse.integrityVerifiedAt = new Date().toISOString();

                            console.info("[PromptFlow] Streamed source matched ChatGPT's independently rendered source.", {
                                attempt,
                                outputIds: expectedOutputIds,
                                verificationDuration: integrityResult.duration,
                            });
                        } catch (integrityError) {
                            integrityCheckFailed = true;
                            throw integrityError;
                        }
                    }

                    console.info("[PromptFlow] Captured complete source directly from ChatGPT's response stream.", {
                        attempt,
                        length: streamedResponse.text.length,
                        duration: streamedResponse.duration,
                    });
                    return {
                        success: true,
                        message: "ChatGPT completed its response.",
                        response: streamedResponse,
                    };
                }

                lastError = new Error("ChatGPT's completed response stream was missing one or more required output blocks.");
            } catch (error) {
                lastError = error;
            } finally {
                if (responseCapture) {
                    responseCapture.cancel("PromptFlow finished response capture.");
                }
            }

            if (integrityCheckFailed) {
                throw lastError || new Error("Response integrity verification failed.");
            }

            if (!promptWasSent) {
                throw lastError || new Error("PromptFlow could not send the prompt.");
            }

            console.warn("[PromptFlow] Stream capture was incomplete. Checking the rendered response before retrying.", {
                attempt,
                error: lastError?.message || "Unknown response capture error.",
            });

            const recoveredResponse = await waitForAssistantResponseRecovery({
                previousSnapshot,
                expectedOutputIds,
                prompt,
                timeout: RESPONSE_TIMEOUT_MS,
            });

            if (recoveredResponse?.complete) {
                console.info("[PromptFlow] Recovered a complete response from ChatGPT's rendered conversation.", {
                    attempt,
                    length: recoveredResponse.text.length,
                });
                return {
                    success: true,
                    message: "ChatGPT response recovered from the conversation.",
                    response: recoveredResponse,
                };
            }

            if (isChatGPTGenerating()) {
                throw new Error("ChatGPT is still generating. PromptFlow stopped rather than resubmitting the instruction.");
            }

            if (recoveredResponse) {
                lastError = new Error("ChatGPT finished responding, but the rendered answer is missing required output markers.");
            }

            if (attempt < MAX_RESPONSE_ATTEMPTS) {
                console.warn(
                    "[PromptFlow] The response was incomplete. PromptFlow will not resubmit the instruction automatically because that could create duplicate assistant messages."
                );
            }
        }

        throw new Error(
            "PromptFlow could not capture a complete ChatGPT response after " +
            MAX_RESPONSE_ATTEMPTS + " attempts. " +
            (lastError?.message || "")
        );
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