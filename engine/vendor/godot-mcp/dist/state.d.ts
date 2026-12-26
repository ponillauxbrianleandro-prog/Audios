/**
 * Process-wide mutable state shared between the run/engine tools and the
 * services that drive them: the registry of launched games and their captured
 * logs. Kept deliberately small and dependency-free so any module can import it
 * without creating cycles.
 */
import type { ChildProcess } from 'node:child_process';
export interface LogLine {
    ts: number;
    stream: 'stdout' | 'stderr';
    text: string;
}
/** Bounded FIFO buffer of captured output lines. */
export declare class LogBuffer {
    private readonly capacity;
    private readonly lines;
    constructor(capacity?: number);
    push(stream: 'stdout' | 'stderr', text: string): void;
    /** Returns the most recent `count` lines, optionally filtered by stream. */
    tail(count: number, stream?: 'stdout' | 'stderr'): LogLine[];
    get size(): number;
}
export interface GameProcess {
    /** Short stable handle returned to the agent (e.g. "game-1"). */
    id: string;
    child: ChildProcess;
    pid: number;
    projectRoot: string;
    scene?: string;
    args: string[];
    startedAt: number;
    /** TCP port passed to `--remote-debug`, when remote control is enabled. */
    remoteDebugPort?: number;
    /** TCP port of the godot_mcp bridge autoload, when live control is enabled. */
    bridgePort?: number;
    logs: LogBuffer;
    exitCode: number | null;
    signal: NodeJS.Signals | null;
    exitedAt?: number;
}
declare class RuntimeState {
    private readonly games;
    private counter;
    nextId(prefix?: string): string;
    register(game: GameProcess): void;
    get(id: string): GameProcess | undefined;
    /** Returns the single running game when `id` is omitted and exactly one runs. */
    resolve(id?: string): GameProcess | undefined;
    list(): GameProcess[];
    remove(id: string): void;
    /** Kill every tracked process. Called on shutdown. */
    killAll(): Promise<void>;
}
export declare const runtime: RuntimeState;
export {};
