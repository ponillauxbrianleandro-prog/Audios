/**
 * Best-effort static outline of a C# (`.cs`) file for Godot .NET projects.
 * Like the GDScript scanner this is line-oriented rather than a full parser; it
 * recognises namespaces, classes (with base type), methods, properties, fields,
 * `[Export]` members and `[Signal]` delegates.
 */
import type { ScriptOutline } from './gdscript.js';
export declare function parseCSharp(text: string): ScriptOutline;
