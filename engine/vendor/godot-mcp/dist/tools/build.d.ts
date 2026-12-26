/**
 * Build pipeline tools: provisioning the toolchain (setup), importing resources
 * (build), exporting bundles (export), cleaning derived files, and diagnostics.
 */
import { type Server } from './shared.js';
/** True when the godot_mcp bridge addon is installed in a project. */
export declare function isBridgeInstalled(root: string): Promise<boolean>;
/** Install the godot_mcp bridge addon and register its autoload. */
export declare function installBridge(root: string): Promise<void>;
export declare function registerBuildTools(server: Server): void;
