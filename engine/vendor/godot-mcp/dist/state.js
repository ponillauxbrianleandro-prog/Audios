/**
 * Process-wide mutable state shared between the run/engine tools and the
 * services that drive them: the registry of launched games and their captured
 * logs. Kept deliberately small and dependency-free so any module can import it
 * without creating cycles.
 */
/** Bounded FIFO buffer of captured output lines. */
export class LogBuffer {
    capacity;
    lines = [];
    constructor(capacity = 5000) {
        this.capacity = capacity;
    }
    push(stream, text) {
        for (const piece of text.split(/\r?\n/)) {
            if (piece.length === 0)
                continue;
            this.lines.push({ ts: Date.now(), stream, text: piece });
        }
        if (this.lines.length > this.capacity) {
            this.lines.splice(0, this.lines.length - this.capacity);
        }
    }
    /** Returns the most recent `count` lines, optionally filtered by stream. */
    tail(count, stream) {
        const filtered = stream ? this.lines.filter((l) => l.stream === stream) : this.lines;
        return filtered.slice(Math.max(0, filtered.length - count));
    }
    get size() {
        return this.lines.length;
    }
}
class RuntimeState {
    games = new Map();
    counter = 0;
    nextId(prefix = 'game') {
        this.counter += 1;
        return `${prefix}-${this.counter}`;
    }
    register(game) {
        this.games.set(game.id, game);
    }
    get(id) {
        return this.games.get(id);
    }
    /** Returns the single running game when `id` is omitted and exactly one runs. */
    resolve(id) {
        if (id)
            return this.games.get(id);
        const running = this.list().filter((g) => g.exitCode === null && g.signal === null);
        if (running.length === 1)
            return running[0];
        return undefined;
    }
    list() {
        return [...this.games.values()].sort((a, b) => a.startedAt - b.startedAt);
    }
    remove(id) {
        this.games.delete(id);
    }
    /** Kill every tracked process. Called on shutdown. */
    async killAll() {
        for (const game of this.games.values()) {
            if (game.exitCode === null && game.signal === null) {
                try {
                    game.child.kill('SIGTERM');
                }
                catch {
                    /* ignore */
                }
            }
        }
    }
}
export const runtime = new RuntimeState();
//# sourceMappingURL=state.js.map