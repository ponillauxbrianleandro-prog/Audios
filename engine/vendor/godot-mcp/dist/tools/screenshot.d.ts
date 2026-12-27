/**
 * Screenshot tool. Captures the viewport of a running, windowed game through the
 * godot_mcp bridge and returns it both as an inline image and as a saved file.
 */
import { type Server } from './shared.js';
export declare function registerScreenshotTools(server: Server): void;
