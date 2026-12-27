/**
 * Minimal stderr logger. Stdout is reserved for the MCP stdio transport, so all
 * diagnostics must go to stderr to avoid corrupting the protocol stream.
 */
export type LogLevel = 'debug' | 'info' | 'warn' | 'error';
export declare function setLogLevel(level: LogLevel): void;
export declare const log: {
    debug: (m: string, meta?: unknown) => void;
    info: (m: string, meta?: unknown) => void;
    warn: (m: string, meta?: unknown) => void;
    error: (m: string, meta?: unknown) => void;
};
