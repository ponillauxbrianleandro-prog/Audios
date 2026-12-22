/**
 * Parser/serializer for Godot's `ConfigFile` text format, used by
 * `project.godot`, `export_presets.cfg`, `.godot-mcp` and `.import` files.
 *
 * The format is INI-like but the *values* are Godot variant literals:
 *   config/name="My Game"
 *   run/max_fps=60
 *   config/features=PackedStringArray("4.7", "Forward Plus")
 *   [application]
 *
 * Keys frequently contain slashes (they are flat strings, not nested objects).
 * We keep an order-preserving line model so `set_setting` can rewrite a single
 * value without reflowing comments, blank lines or untouched entries.
 */
export interface ConfigEntry {
    key: string;
    /** Raw value text exactly as it appears after the `=`. */
    raw: string;
}
export interface ConfigSection {
    /** Section name without brackets, e.g. "application". "" for the pre-section preamble. */
    name: string;
    /** Raw attribute text for headers like `[node name="x" type="y"]` (scene files). */
    header: string;
    entries: ConfigEntry[];
}
export interface ParsedConfig {
    sections: ConfigSection[];
}
export declare function parseConfig(text: string): ParsedConfig;
export declare function serializeConfig(config: ParsedConfig): string;
export declare function getSection(config: ParsedConfig, name: string): ConfigSection | undefined;
/** Reads a raw value by section + key, returning undefined when absent. */
export declare function getRaw(config: ParsedConfig, section: string, key: string): string | undefined;
/**
 * Sets a raw value, creating the section and/or entry if needed. The section is
 * appended at the end when new, matching how the Godot editor grows the file.
 */
export declare function setRaw(config: ParsedConfig, section: string, key: string, raw: string): void;
/** Removes a key. Returns true if something was removed. */
export declare function removeRaw(config: ParsedConfig, section: string, key: string): boolean;
/**
 * Best-effort decode of a Godot variant literal into a plain JS value. Strings,
 * numbers, booleans and simple `PackedStringArray(...)` / `Array(...)` lists are
 * decoded; anything else (Vector2(...), Resource(...), dictionaries) is returned
 * as the trimmed raw string so callers always get *something* meaningful.
 */
export declare function decodeValue(raw: string): unknown;
/** Splits a comma-separated argument list while respecting quotes and nesting. */
export declare function splitArgs(input: string): string[];
/** Encodes a JS value into a Godot variant literal for writing back. */
export declare function encodeValue(value: unknown): string;
