/**
 * Filesystem walking utilities used to enumerate Godot project resources.
 * Honours `.gdignore` directories and skips Godot's `.godot/` metadata folder.
 */
export interface WalkOptions {
    /** Extensions (with leading dot) to include. When omitted, every file is returned. */
    extensions?: string[];
    /** Hard cap on the number of files returned (defence against huge trees). */
    limit?: number;
    /** When true, follow into directories that contain a `.gdignore` file. */
    includeIgnored?: boolean;
}
export declare function exists(p: string): Promise<boolean>;
export declare function isDirectory(p: string): Promise<boolean>;
/**
 * Recursively collect absolute file paths under `root`. Directories containing a
 * `.gdignore` file are skipped (Godot's convention for excluding a folder from
 * the resource system) unless `includeIgnored` is set.
 */
export declare function walkFiles(root: string, options?: WalkOptions): Promise<string[]>;
