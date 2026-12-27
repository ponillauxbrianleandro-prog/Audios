/**
 * Minimal stderr logger. Stdout is reserved for the MCP stdio transport, so all
 * diagnostics must go to stderr to avoid corrupting the protocol stream.
 */
const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };
function envLevel() {
    const raw = (process.env.GODOT_MCP_LOG_LEVEL || 'info').toLowerCase();
    return LEVELS[raw] ?? LEVELS.info;
}
let threshold = envLevel();
export function setLogLevel(level) {
    threshold = LEVELS[level];
}
function emit(level, message, meta) {
    if (LEVELS[level] < threshold)
        return;
    const stamp = new Date().toISOString();
    let line = `[${stamp}] [${level.toUpperCase()}] ${message}`;
    if (meta !== undefined) {
        try {
            line += ` ${typeof meta === 'string' ? meta : JSON.stringify(meta)}`;
        }
        catch {
            line += ` ${String(meta)}`;
        }
    }
    process.stderr.write(line + '\n');
}
export const log = {
    debug: (m, meta) => emit('debug', m, meta),
    info: (m, meta) => emit('info', m, meta),
    warn: (m, meta) => emit('warn', m, meta),
    error: (m, meta) => emit('error', m, meta),
};
//# sourceMappingURL=log.js.map