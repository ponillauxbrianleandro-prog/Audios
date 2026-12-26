/**
 * Resource tools: enumerate, parse (scenes/resources/scripts), create from
 * templates, and find references across the project.
 */
import { collectReferencedPaths } from '../util/scene.js';
import { type Server } from './shared.js';
export declare function registerResourceTools(server: Server): void;
export { collectReferencedPaths };
