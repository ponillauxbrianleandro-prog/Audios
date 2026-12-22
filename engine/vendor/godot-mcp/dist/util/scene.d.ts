/**
 * Parser for Godot's text scene/resource format (`.tscn` / `.tres`).
 *
 * The format is a sequence of bracketed headers, each optionally followed by
 * `key = value` property lines:
 *
 *   [gd_scene load_steps=3 format=3 uid="uid://abc"]
 *   [ext_resource type="Script" path="res://player.gd" id="1_x"]
 *   [sub_resource type="RectangleShape2D" id="Rect_y"]
 *   size = Vector2(32, 32)
 *   [node name="Player" type="CharacterBody2D"]
 *   script = ExtResource("1_x")
 *   [node name="Sprite" type="Sprite2D" parent="."]
 *   [connection signal="ready" from="." to="." method="_on_ready"]
 *
 * Values are Godot variant literals, decoded best-effort via ini.decodeValue.
 */
export interface ExtResource {
    id: string;
    type?: string;
    path?: string;
    uid?: string;
}
export interface SubResource {
    id: string;
    type?: string;
    properties: Record<string, unknown>;
}
export interface SceneNode {
    name: string;
    type?: string;
    /** Parent path relative to root ("." for root's direct children); undefined for root. */
    parent?: string;
    /** Full path from root, e.g. "Sprite/Collision". Root is ".". */
    path: string;
    /** ExtResource id of an instanced scene, when this node is an instance. */
    instance?: string;
    /** Names of resources/scripts referenced by this node's properties. */
    properties: Record<string, unknown>;
}
export interface SceneConnection {
    signal: string;
    from: string;
    to: string;
    method: string;
    flags?: number;
}
export interface ParsedScene {
    kind: 'scene' | 'resource' | 'unknown';
    /** Attributes of the leading [gd_scene]/[gd_resource] header. */
    header: Record<string, unknown>;
    format?: number;
    uid?: string;
    extResources: ExtResource[];
    subResources: SubResource[];
    nodes: SceneNode[];
    connections: SceneConnection[];
    /** For .tres: the [resource] block's properties. */
    resource?: Record<string, unknown>;
}
export declare function parseScene(text: string): ParsedScene;
/** Returns res:// paths referenced anywhere in a scene (ext resources + props). */
export declare function collectReferencedPaths(scene: ParsedScene): string[];
