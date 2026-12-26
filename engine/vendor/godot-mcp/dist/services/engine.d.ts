/**
 * Client for the `godot_mcp` bridge autoload (see templates.ts). Each call opens
 * a short-lived TCP connection to the running game, sends one newline-delimited
 * JSON command and reads the newline-delimited JSON reply. The bridge serves one
 * peer at a time and re-accepts after each connection, so connect-per-command is
 * intentional and keeps no sockets around.
 */
export interface BridgeReply {
    ok: boolean;
    error?: string;
    [key: string]: unknown;
}
export interface BridgeRequest {
    cmd: string;
    [key: string]: unknown;
}
export declare function sendBridgeCommand(port: number, request: BridgeRequest, timeoutMs?: number, host?: string): Promise<BridgeReply>;
export declare function pingBridge(port: number, timeoutMs?: number): Promise<boolean>;
export declare function getEngineInfo(port: number): Promise<Record<string, unknown>>;
export declare function getSceneTree(port: number, maxDepth?: number): Promise<unknown>;
export declare function evalExpression(port: number, expression: string): Promise<string>;
export declare function setNodeProperty(port: number, node: string, property: string, value: unknown): Promise<string>;
export declare function reloadInEngine(port: number, options: {
    scripts?: string[];
    reloadScene?: boolean;
}): Promise<string[]>;
export interface BridgeScreenshot {
    pngBase64: string;
    width: number;
    height: number;
}
export declare function captureScreenshot(port: number): Promise<BridgeScreenshot>;
/** Asks the running game to quit cleanly via the bridge. */
export declare function quitViaBridge(port: number): Promise<void>;
