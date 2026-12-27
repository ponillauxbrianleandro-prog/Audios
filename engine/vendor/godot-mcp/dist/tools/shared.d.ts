/**
 * Shared infrastructure for tool modules: a thin `register` helper over the MCP
 * SDK that standardises error handling, common Zod parameter shapes, pagination,
 * and helpers for building text/JSON/image responses.
 */
import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
export type Server = McpServer;
/** Number of distinct tools the server exposes. */
export declare function toolCount(): number;
export type ToolContent = {
    type: 'text';
    text: string;
} | {
    type: 'image';
    data: string;
    mimeType: string;
};
export interface ToolResult {
    content: ToolContent[];
    isError?: boolean;
}
export interface ToolAnnotations {
    title?: string;
    readOnlyHint?: boolean;
    destructiveHint?: boolean;
    idempotentHint?: boolean;
    openWorldHint?: boolean;
}
export interface ToolDefinition<Shape extends z.ZodRawShape> {
    name: string;
    title: string;
    description: string;
    schema: Shape;
    annotations?: ToolAnnotations;
    handler: (args: z.infer<z.ZodObject<Shape>>) => Promise<ToolResult> | ToolResult;
}
/** Registers a tool, wrapping the handler so thrown errors become tool errors. */
export declare function register<Shape extends z.ZodRawShape>(server: Server, def: ToolDefinition<Shape>): void;
export declare function text(body: string): ToolResult;
export declare function json(data: unknown): ToolResult;
export declare function image(base64: string, mimeType?: string): ToolResult;
/** Returns JSON when the requested format is "json", otherwise the markdown. */
export declare function respond(format: ResponseFormat, data: unknown, markdown: () => string): ToolResult;
export declare const projectRootParam: z.ZodOptional<z.ZodString>;
export declare const versionParam: z.ZodOptional<z.ZodString>;
export declare const responseFormatParam: z.ZodDefault<z.ZodEnum<["markdown", "json"]>>;
export type ResponseFormat = 'markdown' | 'json';
export declare const resourcePathParam: z.ZodString;
export declare const gameIdParam: z.ZodOptional<z.ZodString>;
export declare const limitParam: z.ZodDefault<z.ZodNumber>;
export declare const offsetParam: z.ZodDefault<z.ZodNumber>;
export interface Page<T> {
    items: T[];
    total: number;
    offset: number;
    limit: number;
    has_more: boolean;
}
export declare function paginate<T>(all: T[], limit: number, offset: number): Page<T>;
export declare function paginationFooter<T>(page: Page<T>): string;
