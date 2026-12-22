/**
 * Static text templates: starter content for `create_resource`, and the source
 * of the `godot_mcp` bridge addon that, when installed as an autoload, gives the
 * server a live TCP control channel into a running game (eval, scene-tree dumps,
 * hot reload and screenshots).
 */
export type ResourceKind = 'gdscript' | 'csharp' | 'scene' | 'resource';
export interface TemplateOptions {
    /** For scripts: the base class to `extends` (e.g. "Node2D"). */
    base?: string;
    /** For scripts: optional `class_name`. */
    className?: string;
    /** For scenes: the root node type (e.g. "Node2D"). */
    rootType?: string;
    /** For scenes: the root node name. */
    rootName?: string;
}
export declare function gdScriptTemplate(options?: TemplateOptions): string;
export declare function csharpTemplate(options?: TemplateOptions): string;
export declare function sceneTemplate(options?: TemplateOptions): string;
export declare function resourceTemplate(): string;
export declare function templateFor(kind: ResourceKind, options?: TemplateOptions): string;
/** plugin.cfg for the installable bridge addon. */
export declare const BRIDGE_PLUGIN_CFG = "[plugin]\n\nname=\"Godot MCP Bridge\"\ndescription=\"Live control bridge for godot-mcp-server. Opens a localhost TCP port (set via the GODOT_MCP_BRIDGE_PORT env var or --mcp-bridge-port=PORT user arg) that the MCP server uses for eval, scene-tree inspection, hot reload and screenshots.\"\nauthor=\"godot-mcp\"\nversion=\"1.0.0\"\nscript=\"plugin.gd\"\n";
/** Minimal EditorPlugin so the addon can be toggled in the editor UI. */
export declare const BRIDGE_PLUGIN_GD = "@tool\nextends EditorPlugin\n# The bridge runs at game runtime via the MCPBridge autoload; this EditorPlugin\n# exists only so the addon shows up and can be enabled in Project Settings.\n";
/**
 * The runtime bridge autoload. It only starts listening when a port is provided
 * via the GODOT_MCP_BRIDGE_PORT env var or a --mcp-bridge-port=PORT user arg, so
 * it is inert during ordinary runs. Protocol: newline-delimited JSON requests,
 * one newline-delimited JSON reply each.
 */
export declare const BRIDGE_AUTOLOAD_GD: string;
/** Relative paths used when installing the bridge into a project. */
export declare const BRIDGE_FILES: {
    readonly pluginCfg: "addons/godot_mcp/plugin.cfg";
    readonly pluginGd: "addons/godot_mcp/plugin.gd";
    readonly autoloadGd: "addons/godot_mcp/mcp_bridge.gd";
    readonly autoloadName: "MCPBridge";
};
