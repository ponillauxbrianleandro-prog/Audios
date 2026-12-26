/**
 * Screenshot capture. Godot's headless mode uses a dummy renderer that produces
 * no image, so real screenshots come from a *running, windowed* game via the
 * godot_mcp bridge: we ask the bridge to grab the viewport, it returns PNG bytes
 * as base64, and we decode them to disk.
 */
import type { GameProcess } from '../state.js';
export interface ScreenshotResult {
    path: string;
    width: number;
    height: number;
    bytes: number;
    base64: string;
}
/**
 * Capture a screenshot from a running game through its bridge. Writes a PNG to
 * `outPath` (or a temp file) and returns the path plus dimensions and the raw
 * base64 (so a tool can also embed it as an image content block).
 */
export declare function captureGameScreenshot(game: GameProcess, outPath?: string): Promise<ScreenshotResult>;
