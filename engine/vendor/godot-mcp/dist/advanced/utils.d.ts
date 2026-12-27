/**
 * Shared utilities for the Godot MCP server.
 * Pure functions extracted for testability.
 */
export interface OperationParams {
    [key: string]: any;
}
export declare const PARAMETER_MAPPINGS: Record<string, string>;
export declare const REVERSE_PARAMETER_MAPPINGS: Record<string, string>;
export declare function normalizeParameters(params: OperationParams): OperationParams;
export declare function convertCamelToSnakeCase(params: OperationParams): OperationParams;
export declare function validatePath(path: string): boolean;
export declare function createErrorResponse(message: string): any;
export declare function isGodot44OrLater(version: string): boolean;
