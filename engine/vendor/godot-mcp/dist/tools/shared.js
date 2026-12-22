/**
 * Shared infrastructure for tool modules: a thin `register` helper over the MCP
 * SDK that standardises error handling, common Zod parameter shapes, pagination,
 * and helpers for building text/JSON/image responses.
 */
import { z } from 'zod';
import { toToolError, renderError } from '../util/errors.js';
import { log } from '../util/log.js';
/** Names of every tool registered via `register`, for /health reporting. */
const registeredToolNames = new Set();
/** Number of distinct tools the server exposes. */
export function toolCount() {
    return registeredToolNames.size;
}
/** Registers a tool, wrapping the handler so thrown errors become tool errors. */
export function register(server, def) {
    registeredToolNames.add(def.name);
    const callback = async (args) => {
        const started = Date.now();
        try {
            const result = await def.handler(args);
            log.debug(`tool ${def.name} ok (${Date.now() - started}ms)`);
            return result;
        }
        catch (err) {
            const toolErr = toToolError(err);
            log.warn(`tool ${def.name} failed: ${toolErr.message.slice(0, 200)}`);
            return { content: [{ type: 'text', text: renderError(toolErr) }], isError: true };
        }
    };
    server.registerTool(def.name, {
        title: def.title,
        description: def.description,
        inputSchema: def.schema,
        annotations: { title: def.title, ...def.annotations },
    }, callback);
}
// --- Response builders --------------------------------------------------------
export function text(body) {
    return { content: [{ type: 'text', text: body }] };
}
export function json(data) {
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
}
export function image(base64, mimeType = 'image/png') {
    return { content: [{ type: 'image', data: base64, mimeType }] };
}
/** Returns JSON when the requested format is "json", otherwise the markdown. */
export function respond(format, data, markdown) {
    return format === 'json' ? json(data) : text(markdown());
}
// --- Common parameters --------------------------------------------------------
export const projectRootParam = z
    .string()
    .optional()
    .describe('Path to the Godot project root (folder containing project.godot). Defaults to $GODOT_PROJECT_ROOT or an upward search from the working directory.');
export const versionParam = z
    .string()
    .optional()
    .describe('Godot version to use, e.g. "4.7", "4.7-stable", "stable"/"latest". Defaults to the project\'s declared version, then the latest stable release.');
export const responseFormatParam = z
    .enum(['markdown', 'json'])
    .default('markdown')
    .describe('Output format. "markdown" is human-readable; "json" is structured.');
export const resourcePathParam = z
    .string()
    .describe('A resource path, e.g. "res://main/player.tscn" or "main/player.tscn".');
export const gameIdParam = z
    .string()
    .optional()
    .describe('Handle of a running game (e.g. "game-1"). Optional when exactly one game is running.');
export const limitParam = z.number().int().min(1).max(1000).default(100).describe('Maximum items to return.');
export const offsetParam = z.number().int().min(0).default(0).describe('Number of items to skip (for pagination).');
export function paginate(all, limit, offset) {
    const items = all.slice(offset, offset + limit);
    return { items, total: all.length, offset, limit, has_more: offset + items.length < all.length };
}
export function paginationFooter(page) {
    const end = page.offset + page.items.length;
    let line = `Showing ${page.items.length === 0 ? 0 : page.offset + 1}-${end} of ${page.total}.`;
    if (page.has_more)
        line += ` Pass offset=${end} for more.`;
    return line;
}
//# sourceMappingURL=shared.js.map