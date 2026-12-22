#!/usr/bin/env node
/**
 * godot-mcp-server entry point.
 *
 * Builds an MCP server exposing the Godot tool surface and serves it over stdio
 * (default) or HTTP. Handles argument parsing, graceful shutdown, and — when
 * launched as a child of a supervising process — exiting when the parent dies.
 */
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
/** Construct a fully-registered server instance. */
export declare function createServer(): McpServer;
