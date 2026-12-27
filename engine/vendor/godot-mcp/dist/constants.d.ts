/**
 * Static configuration: server identity, environment variable names, cache
 * locations, and the rules for mapping a Godot version + platform to the
 * official GitHub release asset names.
 */
export declare const SERVER_NAME = "godot-mcp-server";
export declare const SERVER_VERSION = "2.0.2";
/** Environment variables understood by the server. */
export declare const ENV: {
    readonly projectRoot: "GODOT_PROJECT_ROOT";
    readonly cacheDir: "GODOT_MCP_CACHE_DIR";
    /** Absolute path to a pre-installed Godot editor binary; bypasses downloads. */
    readonly binary: "GODOT_BIN";
    /** Force the .NET/Mono build when downloading ("1"/"true"). */
    readonly mono: "GODOT_MCP_MONO";
    readonly logLevel: "GODOT_MCP_LOG_LEVEL";
};
/** The Godot resource scheme prefix. */
export declare const RES_PREFIX = "res://";
/** Files that mark a directory as a Godot project root. */
export declare const PROJECT_MARKER = "project.godot";
/** Resolve the cache directory used for downloaded engines, templates and docs. */
export declare function cacheDir(): string;
export type GodotPlatform = 'linux' | 'windows' | 'macos';
export type GodotArch = 'x86_64' | 'x86_32' | 'arm64' | 'arm32';
/** Maps Node's process info to Godot's platform/arch identifiers. */
export declare function detectPlatform(): {
    platform: GodotPlatform;
    arch: GodotArch;
};
export interface VersionSpec {
    /** Numeric version, e.g. "4.7". */
    number: string;
    /** Release channel suffix, e.g. "stable", "rc1", "beta3". */
    channel: string;
}
/** "4.7-stable" → { number: "4.7", channel: "stable" }. */
export declare function parseVersionTag(tag: string): VersionSpec;
export declare function versionTag(spec: VersionSpec): string;
/** Base download URL for a release tag's assets. */
export declare function releaseBaseUrl(spec: VersionSpec): string;
/**
 * Editor archive name, e.g. `Godot_v4.7-stable_linux.x86_64.zip` or
 * `Godot_v4.7-stable_mono_macos.universal.zip`.
 */
export declare function editorAssetName(spec: VersionSpec, platform: GodotPlatform, arch: GodotArch, mono: boolean): string;
/** Export templates archive name (`.tpz`). */
export declare function templatesAssetName(spec: VersionSpec, mono: boolean): string;
/**
 * The directory name Godot uses for installed export templates, e.g.
 * `4.7.stable` or `4.7.stable.mono`.
 */
export declare function templatesDirName(spec: VersionSpec, mono: boolean): string;
/** GitHub API endpoint listing Godot releases (used to resolve "stable"/"latest"). */
export declare const RELEASES_API = "https://api.github.com/repos/godotengine/godot/releases";
