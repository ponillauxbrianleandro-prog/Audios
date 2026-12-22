/**
 * Spawning and supervising Godot processes: one-shot commands (build, export,
 * import, doctool) whose output we capture and return, and long-running game
 * launches that we register in the runtime state and stream logs from.
 */
import { type GameProcess } from '../state.js';
export interface RunResult {
    code: number | null;
    signal: NodeJS.Signals | null;
    stdout: string;
    stderr: string;
    timedOut: boolean;
    durationMs: number;
    command: string;
}
export interface RunOptions {
    cwd?: string;
    env?: NodeJS.ProcessEnv;
    /** Kill the process after this many ms. 0 / undefined disables the timeout. */
    timeoutMs?: number;
    /** Cap captured output to this many bytes per stream. */
    maxBuffer?: number;
    /** Data fed to the process stdin, then closed. */
    input?: string;
}
/**
 * Run a Godot command to completion, capturing stdout/stderr. Used for builds,
 * exports, imports and doctool — anything that should finish and report back.
 */
export declare function runGodot(binary: string, args: string[], options?: RunOptions): Promise<RunResult>;
export interface LaunchOptions {
    cwd?: string;
    env?: NodeJS.ProcessEnv;
    scene?: string;
    remoteDebugPort?: number;
    bridgePort?: number;
    idPrefix?: string;
}
/**
 * Launch a game as a long-running process, register it in the runtime state and
 * tee its output into a bounded log buffer. Returns the registered handle.
 */
export declare function launchGame(binary: string, args: string[], options?: LaunchOptions): GameProcess;
/** Terminate a running game, escalating to SIGKILL after a grace period. */
export declare function stopGame(game: GameProcess, graceMs?: number): Promise<void>;
