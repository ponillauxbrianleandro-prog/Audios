/**
 * Editor-side operations driven through the Godot binary in headless mode:
 * importing/reimporting a project's resources, validating GDScript, and opening
 * the project once to generate the `.godot/` metadata folder.
 */
export interface EditorActionResult {
    ok: boolean;
    durationMs: number;
    stdout: string;
    stderr: string;
    /** Lines that look like errors/warnings, extracted from the output. */
    diagnostics: string[];
}
/**
 * Reimport a project's resources. `--import` opens the editor headlessly, waits
 * for the import pass, then quits — also generating `.godot/` if missing.
 */
export declare function importProject(binary: string, root: string, timeoutMs?: number): Promise<EditorActionResult>;
/**
 * Open the project once headlessly and quit. Cheaper than a full import; enough
 * to materialise `.godot/` and surface project-load errors.
 */
export declare function openProject(binary: string, root: string, timeoutMs?: number): Promise<EditorActionResult>;
/**
 * Validate a single GDScript file using `--check-only --script`. Returns parse
 * errors in `diagnostics`. The script path may be a res:// path or relative.
 */
export declare function validateScript(binary: string, root: string, scriptPath: string, timeoutMs?: number): Promise<EditorActionResult>;
/** True once a project has a generated `.godot/` metadata directory. */
export declare function hasImportedMetadata(root: string): Promise<boolean>;
/** Remove generated/derived artifacts. Returns the paths that were deleted. */
export declare function cleanProject(root: string, alsoExport?: boolean): Promise<string[]>;
