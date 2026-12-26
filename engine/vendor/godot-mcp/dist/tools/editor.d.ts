/**
 * Editor-side tools that run the Godot binary headlessly: validating GDScript
 * for parse errors and (re)installing the live-control bridge addon.
 */
import { type Server } from './shared.js';
export declare function registerEditorTools(server: Server): void;
