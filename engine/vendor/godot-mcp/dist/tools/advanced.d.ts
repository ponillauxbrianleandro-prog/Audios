/**
 * Integration of the vendored "full control" tool suite (149+ tools) from
 * tugcantopaloglu/godot-mcp (MIT), which itself extends Coding-Solo/godot-mcp.
 * See src/advanced/ and the NOTICE file for attribution.
 *
 * The vendored `GodotServer` class exposes the tools as data
 * (`getToolDefinitions()`) plus a dispatcher (`callTool(name, args)`). Here we
 * bridge that to this server's registration layer: each tool's JSON-Schema
 * input is converted to a Zod shape and registered via `register`, with a
 * handler that delegates to the shared, persistent `GodotServer` singleton.
 *
 * The singleton matters for the runtime `game_*` tools: they hold the launched
 * game process and its TCP connection, which must persist across MCP requests
 * (including the stateless HTTP transport, where a fresh server is built per
 * request but shares this module-level instance).
 */
import { z } from 'zod';
import { type Server } from './shared.js';
interface JsonSchema {
    type?: string;
    description?: string;
    properties?: Record<string, JsonSchema>;
    items?: JsonSchema;
    enum?: unknown[];
    required?: string[];
    default?: unknown;
}
/** Convert a tool's top-level inputSchema into a Zod raw shape for registration. */
export declare function jsonSchemaToShape(inputSchema: JsonSchema | undefined): z.ZodRawShape;
/**
 * Register every vendored tool on the given server. Returns the number
 * registered. Disabled by setting GODOT_MCP_ADVANCED=0 (the lean, native tool
 * set is then used on its own).
 */
export declare function registerAdvancedTools(server: Server): number;
/** Best-effort teardown of the running game/connection on server shutdown. */
export declare function shutdownAdvanced(): Promise<void>;
export {};
