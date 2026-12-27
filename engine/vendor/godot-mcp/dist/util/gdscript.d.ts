/**
 * Best-effort static outline of a GDScript (`.gd`) file. This is not a full
 * parser — it is a line-oriented scanner that recognises the top-level
 * declarations an agent usually wants: extends/class_name, signals, enums,
 * constants, exported and plain variables, and functions (with params, return
 * type, static-ness and annotations such as @rpc / @onready).
 */
export interface ScriptParam {
    name: string;
    type?: string;
    default?: string;
}
export interface ScriptFunction {
    name: string;
    params: ScriptParam[];
    returnType?: string;
    line: number;
    isStatic: boolean;
    annotations: string[];
}
export interface ScriptVariable {
    name: string;
    type?: string;
    default?: string;
    line: number;
    exported: boolean;
    annotations: string[];
}
export interface ScriptOutline {
    language: 'gdscript' | 'csharp';
    extends?: string;
    className?: string;
    isTool: boolean;
    signals: {
        name: string;
        params: ScriptParam[];
        line: number;
    }[];
    constants: {
        name: string;
        value?: string;
        line: number;
    }[];
    enums: {
        name: string;
        line: number;
    }[];
    variables: ScriptVariable[];
    functions: ScriptFunction[];
    innerClasses: {
        name: string;
        extends?: string;
        line: number;
    }[];
}
export declare function parseGdScript(text: string): ScriptOutline;
