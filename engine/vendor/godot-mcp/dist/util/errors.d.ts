/**
 * Error helpers shared across the server. Tool handlers throw `ToolError` to
 * surface a clean, user-facing message; everything else is wrapped into one by
 * `toToolError` so an agent never sees a raw stack trace.
 */
export declare class ToolError extends Error {
    /** Optional remediation hint shown to the agent under the message. */
    readonly hint?: string;
    /** Optional machine-readable code (e.g. "ENOENT", "no_project"). */
    readonly code?: string;
    constructor(message: string, options?: {
        hint?: string;
        code?: string;
    });
}
/** Convenience constructor used throughout the tool/service code. */
export declare function fail(message: string, options?: {
    hint?: string;
    code?: string;
}): never;
/** Normalises any thrown value into a `ToolError` with a readable message. */
export declare function toToolError(err: unknown): ToolError;
/** Renders a ToolError into the text body returned to the model. */
export declare function renderError(err: ToolError): string;
