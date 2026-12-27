/**
 * Runtime tools: launch a game, stop it, stream its logs, and list running
 * games. Live control (the godot_mcp bridge) is opt-in via `live=true`.
 */
import { type Server } from './shared.js';
export declare function registerRunTools(server: Server): void;
