/**
 * Godot class-reference access. The reference is generated locally with the
 * editor's `--doctool` (version-accurate, offline) into the cache, parsed from
 * its XML, and indexed for search. Single-class lookups fall back to fetching
 * the class XML straight from the godotengine/godot repo for the target tag.
 */
import { type VersionSpec } from '../constants.js';
export interface DocMethod {
    name: string;
    returnType: string;
    params: {
        name: string;
        type: string;
    }[];
    description: string;
}
export interface DocMember {
    name: string;
    type: string;
    default?: string;
    description: string;
}
export interface ClassDoc {
    name: string;
    inherits?: string;
    brief: string;
    description: string;
    methods: DocMethod[];
    members: DocMember[];
    signals: {
        name: string;
        params: {
            name: string;
            type: string;
        }[];
        description: string;
    }[];
    constants: {
        name: string;
        value: string;
        description: string;
    }[];
}
/**
 * Ensure the class reference XML is generated for `spec`. Returns the directory
 * containing the per-class XML files, or undefined if generation isn't possible
 * (single-class lookups can still use the GitHub fallback).
 */
export declare function ensureClassDocs(spec: VersionSpec, binary?: string): Promise<string | undefined>;
export declare function parseClassXml(xml: string): ClassDoc;
/** Load a single class doc, preferring local docs and falling back to GitHub. */
export declare function getClassDoc(spec: VersionSpec, className: string, binary?: string): Promise<ClassDoc>;
export interface SearchHit {
    name: string;
    brief: string;
    kind: 'class' | 'method' | 'member' | 'signal' | 'constant';
    member?: string;
    inherits?: string;
}
/** Full-text-ish search across class names, briefs, and member names. */
export declare function searchClasses(spec: VersionSpec, query: string, binary?: string, limit?: number): Promise<SearchHit[]>;
