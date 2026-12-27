/**
 * Locating and provisioning the Godot toolchain: resolving which engine version
 * a project targets, finding a usable editor binary (env override, PATH, cache,
 * or download), and installing matching export templates.
 */
import { type VersionSpec } from '../constants.js';
export interface ResolvedEngine {
    spec: VersionSpec;
    mono: boolean;
    binary: string;
    /** Where the binary came from, for diagnostics. */
    source: 'env' | 'path' | 'cache' | 'download';
}
/** Godot's per-user editor data directory (where export templates live). */
export declare function editorDataDir(): string;
export declare function templatesInstallDir(spec: VersionSpec, mono: boolean): string;
/** Whether the project (or env) wants the .NET/Mono build. */
export declare function isMonoProject(root?: string): Promise<boolean>;
/** Reads the engine version a project targets from project.godot's features list. */
export declare function resolveProjectVersionSpec(root: string): Promise<VersionSpec | undefined>;
/** Resolves the most recent stable release tag from GitHub. */
export declare function resolveLatestStable(): Promise<VersionSpec>;
/**
 * Resolve the target version. Concrete versions ("4.7", "4.6-rc1") are used
 * verbatim; "stable"/"latest"/unset fall back to the project's declared version,
 * then to the latest stable release.
 */
export declare function resolveVersionSpec(version?: string, root?: string): Promise<VersionSpec>;
/**
 * Ensure an editor binary is available for `spec`. Order of preference:
 * $GODOT_BIN → matching binary on PATH → cached download → fresh download.
 */
export declare function ensureEditor(spec: VersionSpec, mono: boolean, onProgress?: (msg: string) => void): Promise<ResolvedEngine>;
/** Ensure export templates for `spec` are installed in the editor data dir. */
export declare function ensureExportTemplates(spec: VersionSpec, mono: boolean, onProgress?: (msg: string) => void): Promise<string>;
/** Convenience used by tools: resolve version + mono, then ensure the editor. */
export declare function resolveEngine(options?: {
    version?: string;
    root?: string;
    mono?: boolean;
}, onProgress?: (msg: string) => void): Promise<ResolvedEngine>;
/** Reads export presets defined in a project, used by the build/export tools. */
export interface ExportPreset {
    index: number;
    name: string;
    platform: string;
    runnable: boolean;
    exportPath: string;
}
export declare function readExportPresets(root: string): Promise<ExportPreset[]>;
/** Absolute path of a preset's configured export output, if any. */
export declare function presetOutputPath(root: string, preset: ExportPreset): string | undefined;
