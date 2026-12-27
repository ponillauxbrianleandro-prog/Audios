/**
 * Live engine-control tools. These talk to a running game through the godot_mcp
 * bridge (enable it with godot_run live=true): engine info, scene-tree dumps,
 * expression eval, node property mutation, hot reload, and a raw command escape
 * hatch.
 */
import { type Server } from './shared.js';
export declare function registerEngineTools(server: Server): void;
