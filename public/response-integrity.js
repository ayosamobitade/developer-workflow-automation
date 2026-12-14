(function attachPromptFlowResponseIntegrity(root, factory) {
    const api = factory();

    if (typeof module === "object" && module.exports) {
        module.exports = api;
    } else {
        root.PromptFlowResponseIntegrity = api;
    }
})(globalThis, function createPromptFlowResponseIntegrity() {
    "use strict";

    function normalizeOutputBlock(content) {
        const framed = content
            .replace(/^\\r?\\n/, "")
            .replace(/\\r?\\n$/, "");

        const fence = framed.match(
            /^\\x60\\x60\\x60(?:[a-zA-Z0-9_+.-]+)?[ \\t]*\\r?\\n([\\s\\S]*?)\\r?\\n\\x60\\x60\\x60[ \\t]*$/
        );

        return fence ? fence[1] : framed;
    }

    function extractOutputBlocks(response, outputIds) {
        if (typeof response !== "string" || !response.trim()) {
            return { valid: false, reason: "Response text is empty." };
        }

        if (!Array.isArray(outputIds) || outputIds.length === 0) {
            return { valid: false, reason: "No expected output IDs were supplied." };
        }

        const blocks = new Map();

        for (const outputId of outputIds) {
            if (typeof outputId !== "string" || !outputId.trim()) {
                return { valid: false, reason: "An expected output ID is invalid." };
            }

            const startMarker = `<<<PROMPTFLOW_OUTPUT_START:${outputId}>>>`;
            const endMarker = `<<<PROMPTFLOW_OUTPUT_END:${outputId}>>>`;

            if (
                response.split(startMarker).length - 1 !== 1 ||
                response.split(endMarker).length - 1 !== 1
            ) {
                return {
                    valid: false,
                    reason: `Output "${outputId}" does not have exactly one start and end marker.`,
                };
            }

            const start = response.indexOf(startMarker) + startMarker.length;
            const end = response.indexOf(endMarker, start);

            if (end <= start) {
                return {
                    valid: false,
                    reason: `Output "${outputId}" has invalid marker ordering or empty content.`,
                };
            }

            const content = normalizeOutputBlock(response.slice(start, end));

            if (!content.trim()) {
                return {
                    valid: false,
                    reason: `Output "${outputId}" contains no source content.`,
                };
            }

            blocks.set(outputId, content);
        }

        return { valid: true, blocks };
    }

    function compareWorkflowOutputs(streamedResponse, renderedResponse, outputIds) {
        const streamed = extractOutputBlocks(streamedResponse, outputIds);
        if (!streamed.valid) {
            return {
                valid: false,
                source: "stream",
                reason: streamed.reason,
            };
        }

        const rendered = extractOutputBlocks(renderedResponse, outputIds);
        if (!rendered.valid) {
            return {
                valid: false,
                source: "rendered",
                reason: rendered.reason,
            };
        }

        const mismatches = [];

        for (const outputId of outputIds) {
            const streamedContent = streamed.blocks.get(outputId);
            const renderedContent = rendered.blocks.get(outputId);

            if (streamedContent !== renderedContent) {
                mismatches.push({
                    outputId,
                    streamedLength: streamedContent.length,
                    renderedLength: renderedContent.length,
                });
            }
        }

        return mismatches.length
            ? {
                valid: false,
                reason: "The streamed source differs from ChatGPT's rendered source.",
                mismatches,
            }
            : { valid: true, verifiedOutputIds: [...outputIds] };
    }

    return {
        compareWorkflowOutputs,
        extractOutputBlocks,
        normalizeOutputBlock,
    };
});
