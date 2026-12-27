/**
 * HTTP (Streamable HTTP) transport. Runs the MCP server over HTTP so multiple
 * agents can share one process. Sessions are stateless per request: a fresh
 * McpServer/transport pair handles each call, while all engine/runtime state
 * lives in the shared `runtime` singleton, so launched games persist across
 * requests and clients.
 */
import http from 'node:http';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
export interface HttpOptions {
    host: string;
    port: number;
    /** Factory that builds a fully-registered server instance. */
    createServer: () => McpServer;
}
export declare function startHttpServer(options: HttpOptions): Promise<http.Server>;
