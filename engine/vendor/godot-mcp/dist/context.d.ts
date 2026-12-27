/**
 * Project root resolution and `res://` <-> filesystem path conversion. Every
 * tool that touches a project funnels through `resolveProjectRoot` so that the
 * project can be supplied per-call, via env, or discovered from the cwd.
 */
export declare function expandHome(p: string): string;
export interface ResolveOptions {
    /** When false, the directory need not contain project.godot (used by `setup`). */
    requireProject?: boolean;
}
/**
 * Resolve a project root using this priority:
 *   1. explicit `input` argument
 *   2. $GODOT_PROJECT_ROOT
 *   3. upward search from the current working directory for project.godot
 */
export declare function resolveProjectRoot(input?: string, options?: ResolveOptions): Promise<string>;
/** Normalises any user path into a canonical `res://...` resource path. */
export declare function normalizeResourcePath(p: string): string;
/** Converts a `res://` path to an absolute filesystem path, guarding traversal. */
export declare function resourceToAbsolute(root: string, resourcePath: string): string;
/** Converts an absolute path back to a `res://` resource path. */
export declare function absoluteToResource(root: string, abs: string): string;
/** True when a resource path lives inside the project. */
export declare function isInsideProject(root: string, abs: string): boolean;
