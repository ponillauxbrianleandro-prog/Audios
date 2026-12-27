/**
 * Small HTTP download helpers built on the global `fetch` (Node 18+). Used by
 * the toolchain service to pull Godot binaries / export templates and by the
 * refdoc service to fetch the class reference.
 */
export interface DownloadOptions {
    /** Abort the request after this many milliseconds. */
    timeoutMs?: number;
    /** Optional progress callback invoked with (received, total|undefined). */
    onProgress?: (received: number, total: number | undefined) => void;
    /** Extra request headers. */
    headers?: Record<string, string>;
}
/** Fetch a URL and return its body as text. Throws ToolError on non-2xx. */
export declare function fetchText(url: string, options?: DownloadOptions): Promise<string>;
/** Fetch a URL and parse it as JSON. */
export declare function fetchJson<T = unknown>(url: string, options?: DownloadOptions): Promise<T>;
/**
 * Download a URL to `destPath`, streaming to disk. Writes to a temporary file
 * first and renames on success so partial downloads never masquerade as
 * complete. Returns the number of bytes written.
 */
export declare function downloadToFile(url: string, destPath: string, options?: DownloadOptions): Promise<number>;
