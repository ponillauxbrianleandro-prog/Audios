// Visor 3D propio (WebGL2, sin librerías ni red): muestra los GLB que escribe Kernel, sea el personaje articulado con sus animaciones o el escenario por planos.
const VS = `#version 300 es
in vec3 p; in vec3 n; in vec2 uv;
uniform mat4 vp; uniform mat4 m;
out vec3 vn; out vec2 vuv; out vec3 vw;
void main() { vec4 w = m * vec4(p, 1.0); vw = w.xyz; vn = mat3(m) * n; vuv = uv; gl_Position = vp * w; }`;

const FS = `#version 300 es
precision highp float;
in vec3 vn; in vec2 vuv; in vec3 vw;
uniform sampler2D tex; uniform float cutoff; uniform bool unlit; uniform float metal; uniform vec3 eye;
out vec4 o;
void main() {
  vec4 c = texture(tex, vuv);
  if (c.a < cutoff) discard;
  vec3 col = c.rgb;
  if (!unlit) {
    vec3 N = normalize(vn), V = normalize(eye - vw);
    if (dot(N, V) < 0.0) N = -N;
    vec3 L = normalize(vec3(0.45, 0.75, 0.9)), H = normalize(L + V);
    float d = max(dot(N, L), 0.0), sky = 0.5 + 0.5 * N.y;
    col = c.rgb * (0.40 + 0.18 * sky + 0.55 * d);
    col += pow(max(dot(N, H), 0.0), mix(20.0, 60.0, metal)) * mix(0.06, 0.55, metal) * mix(vec3(1.0), c.rgb, metal);
    if (metal > 0.5) col += pow(1.0 - max(dot(N, V), 0.0), 3.0) * 0.22;
  }
  o = vec4(col, 1.0);
}`;

// ───────────────────────── matemática mínima (matrices 4×4 por columnas, como las pide WebGL)
const mul = (a, b) => {
  const r = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let row = 0; row < 4; row++) for (let k = 0; k < 4; k++) r[c * 4 + row] += a[k * 4 + row] * b[c * 4 + k];
  return r;
};
const fromTRS = (t, q) => {
  const [x, y, z, w] = q;
  return new Float32Array([
    1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0,
    2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0,
    2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0,
    t[0], t[1], t[2], 1]);
};
const perspective = (fovy, aspect, near, far) => {
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]);
};
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const norm = (a) => { const l = Math.hypot(...a) || 1; return a.map((v) => v / l); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const lookAt = (eye, target) => {
  const z = norm(sub(eye, target)), x = norm(cross([0, 1, 0], z)), y = cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
    -(x[0] * eye[0] + x[1] * eye[1] + x[2] * eye[2]), -(y[0] * eye[0] + y[1] * eye[1] + y[2] * eye[2]), -(z[0] * eye[0] + z[1] * eye[1] + z[2] * eye[2]), 1]);
};
const nlerp = (a, b, f) => {
  const dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = dot < 0 ? -1 : 1;
  return norm4([a[0] + (s * b[0] - a[0]) * f, a[1] + (s * b[1] - a[1]) * f, a[2] + (s * b[2] - a[2]) * f, a[3] + (s * b[3] - a[3]) * f]);
};
const norm4 = (q) => { const l = Math.hypot(...q) || 1; return q.map((v) => v / l); };

// ───────────────────────── lectura del archivo
export function parseGLB(buf) {
  const dv = new DataView(buf);
  if (buf.byteLength < 20 || dv.getUint32(0, true) !== 0x46546c67) throw new Error("glb");
  let off = 12, json = null, bin = null;
  while (off + 8 <= dv.byteLength) {
    const len = dv.getUint32(off, true), type = dv.getUint32(off + 4, true);
    if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, off + 8, len)));
    else if (type === 0x004e4942) bin = buf.slice(off + 8, off + 8 + len);
    off += 8 + len;
  }
  if (!json || !bin) throw new Error("glb");
  return { json, bin };
}

const TYPES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
const ARRAYS = { 5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array };

function accessor(g, i) {
  const a = g.json.accessors[i], v = g.json.bufferViews[a.bufferView];
  return new ARRAYS[a.componentType](g.bin, (v.byteOffset || 0) + (a.byteOffset || 0), a.count * TYPES[a.type]);
}

// ───────────────────────── visor
/** Muestra el GLB de `url` dentro de `host`. -> {setAction(name|null), setSpin(bool), actions, destroy()}. Falla si no hay WebGL2 o el archivo no se puede leer. */
export async function mountViewer(host, url, { label = "" } = {}) {
  const canvas = document.createElement("canvas");
  canvas.className = "viewer3d";
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", label);
  canvas.tabIndex = 0;
  const gl = canvas.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: false });
  if (!gl) throw new Error("webgl2");
  const res = await fetch(url, { credentials: "same-origin" });
  if (!res.ok) throw new Error(String(res.status));
  const g = parseGLB(await res.arrayBuffer());
  const extras = g.json.asset?.extras || {};
  const isScene = extras.kind === "scene";

  const prog = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(prog, s);
  }
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog);
  const loc = (n) => gl.getUniformLocation(prog, n);
  const U = { vp: loc("vp"), m: loc("m"), tex: loc("tex"), cutoff: loc("cutoff"), unlit: loc("unlit"), metal: loc("metal"), eye: loc("eye") };

  // texturas
  const textures = await Promise.all((g.json.images || []).map(async (img) => {
    const v = g.json.bufferViews[img.bufferView];
    const bmp = await createImageBitmap(new Blob([new Uint8Array(g.bin, v.byteOffset || 0, v.byteLength)], { type: img.mimeType }),
      { premultiplyAlpha: "none", colorSpaceConversion: "none" });
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bmp);
    for (const [k, val] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]])
      gl.texParameteri(gl.TEXTURE_2D, k, val);
    bmp.close?.();
    return t;
  }));

  // mallas
  const attribs = { p: gl.getAttribLocation(prog, "p"), n: gl.getAttribLocation(prog, "n"), uv: gl.getAttribLocation(prog, "uv") };
  const meshes = (g.json.meshes || []).map((mesh) => mesh.primitives.map((pr) => {
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    for (const [name, key, size] of [["p", "POSITION", 3], ["n", "NORMAL", 3], ["uv", "TEXCOORD_0", 2]]) {
      const b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, accessor(g, pr.attributes[key]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(attribs[name]);
      gl.vertexAttribPointer(attribs[name], size, gl.FLOAT, false, 0, 0);
    }
    const idx = accessor(g, pr.indices);
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    const mat = g.json.materials[pr.material] || {};
    const pbr = mat.pbrMetallicRoughness || {};
    return { vao, count: idx.length, type: idx instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT,
      tex: textures[g.json.textures[pbr.baseColorTexture?.index ?? 0]?.source ?? 0], cutoff: mat.alphaMode === "MASK" ? (mat.alphaCutoff ?? 0.5) : 0.01,
      unlit: !!mat.extensions?.KHR_materials_unlit, metal: pbr.metallicFactor ?? 1 };
  }));

  // jerarquía y animaciones
  const nodes = g.json.nodes || [];
  const rest = nodes.map((n) => ({ t: n.translation || [0, 0, 0], q: n.rotation || [0, 0, 0, 1] }));
  const roots = g.json.scenes?.[g.json.scene || 0]?.nodes || [];
  const clips = new Map((g.json.animations || []).map((a) => {
    const channels = a.channels.map((c) => {
      const s = a.samplers[c.sampler];
      return { node: c.target.node, path: c.target.path, times: accessor(g, s.input), values: accessor(g, s.output) };
    });
    return [a.name, { channels, length: Math.max(0.001, ...channels.map((c) => c.times[c.times.length - 1])) }];
  }));

  const worlds = new Array(nodes.length);
  function pose(clip, time) {
    const local = rest.map((r) => ({ t: r.t, q: r.q }));
    if (clip) {
      const at = time % clip.length;
      for (const c of clip.channels) {
        let k = 0;
        while (k < c.times.length - 1 && c.times[k + 1] <= at) k++;
        const k1 = Math.min(k + 1, c.times.length - 1);
        const f = k1 === k ? 0 : (at - c.times[k]) / (c.times[k1] - c.times[k]);
        const size = c.path === "rotation" ? 4 : 3;
        const a = c.values.subarray(k * size, k * size + size), b = c.values.subarray(k1 * size, k1 * size + size);
        if (c.path === "rotation") local[c.node].q = nlerp(a, b, f);
        else local[c.node].t = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
      }
    }
    const walk = (i, parent) => {
      const m = fromTRS(local[i].t, local[i].q);
      worlds[i] = parent ? mul(parent, m) : m;
      for (const ch of nodes[i].children || []) walk(ch, worlds[i]);
    };
    for (const r of roots) walk(r, null);
  }

  // encuadre
  pose(null, 0);
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  nodes.forEach((n, i) => {
    if (n.mesh == null || !worlds[i]) return;
    for (const pr of g.json.meshes[n.mesh].primitives) {
      const pos = accessor(g, pr.attributes.POSITION), m = worlds[i];
      for (let k = 0; k < pos.length; k += 3) {
        for (let d = 0; d < 3; d++) {
          const v = m[d] * pos[k] + m[4 + d] * pos[k + 1] + m[8 + d] * pos[k + 2] + m[12 + d];
          if (v < lo[d]) lo[d] = v;
          if (v > hi[d]) hi[d] = v;
        }
      }
    }
  });
  const center = lo.map((v, d) => (v + hi[d]) / 2);
  const size = hi.map((v, d) => Math.max(1e-3, v - lo[d]));
  const aspect = isScene ? extras.aspect || 16 / 9 : Math.min(1.1, Math.max(0.72, (size[0] * 1.6) / size[1]));
  const focal = extras.focal || 1.15;
  canvas.style.aspectRatio = String(aspect);

  const view = { yaw: 0, pitch: 0, zoom: 1, spin: !isScene, clip: null, start: performance.now(), dirty: true, visible: true, stop: false };
  const limit = isScene ? { yaw: 0.32, pitch: 0.14, zoom: [1, 1.6] } : { yaw: Infinity, pitch: 0.7, zoom: [0.6, 3] };

  function draw(now) {
    const w = Math.max(2, Math.round(canvas.clientWidth * Math.min(2, window.devicePixelRatio || 1)));
    const h = Math.max(2, Math.round(w / aspect));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    pose(view.clip, (now - view.start) / 1000);
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    let eye, target, fovy, near, far;
    if (isScene) {
      const pivot = extras.pivot || [0, 0, -10];
      const dist = Math.hypot(...pivot) || 1;
      const cy = Math.cos(view.yaw), sy = Math.sin(view.yaw), cp = Math.cos(view.pitch), sp = Math.sin(view.pitch);
      eye = [pivot[0] + dist * sy * cp, pivot[1] + dist * sp, pivot[2] + dist * cy * cp];
      target = pivot;
      fovy = 2 * Math.atan(0.5 / (focal * aspect)) / view.zoom;
      near = 0.05; far = dist * 60;
    } else {
      fovy = 0.52;
      const radius = Math.max(size[1], size[0] / aspect, size[2]) / 2;
      const dist = (radius * 1.12) / Math.tan(fovy / 2) / view.zoom;
      const cy = Math.cos(view.yaw), sy = Math.sin(view.yaw), cp = Math.cos(view.pitch), sp = Math.sin(view.pitch);
      eye = [center[0] + dist * sy * cp, center[1] + dist * sp, center[2] + dist * cy * cp];
      target = center;
      near = dist / 50; far = dist * 10;
    }
    gl.uniformMatrix4fv(U.vp, false, mul(perspective(fovy, aspect, near, far), lookAt(eye, target)));
    gl.uniform3fv(U.eye, eye);
    gl.uniform1i(U.tex, 0);
    gl.activeTexture(gl.TEXTURE0);
    nodes.forEach((n, i) => {
      if (n.mesh == null || !worlds[i]) return;
      gl.uniformMatrix4fv(U.m, false, worlds[i]);
      for (const pr of meshes[n.mesh]) {
        gl.bindTexture(gl.TEXTURE_2D, pr.tex);
        gl.uniform1f(U.cutoff, pr.cutoff);
        gl.uniform1i(U.unlit, pr.unlit ? 1 : 0);
        gl.uniform1f(U.metal, pr.metal);
        gl.bindVertexArray(pr.vao);
        gl.drawElements(gl.TRIANGLES, pr.count, pr.type, 0);
      }
    });
  }

  let frame = 0;
  let last = performance.now();
  function loop(now) {
    if (view.stop) return;
    frame = requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!view.visible || document.hidden) return;
    if (view.spin && !drag) { view.yaw += dt * 0.55; view.dirty = true; }
    if (view.dirty || view.clip) { view.dirty = false; draw(now); }
  }

  // arrastrar para girar, pellizcar o rueda para acercar
  let drag = null;
  const points = new Map();
  const clamp = (v, m) => Math.max(-m, Math.min(m, v));
  canvas.addEventListener("pointerdown", (e) => {
    points.set(e.pointerId, e);
    canvas.setPointerCapture(e.pointerId);
    view.spin = false;
    drag = { x: e.clientX, y: e.clientY };
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!points.has(e.pointerId)) return;
    const prev = points.get(e.pointerId);
    points.set(e.pointerId, e);
    if (points.size === 2) {
      const [a, b] = [...points.values()];
      const other = a.pointerId === e.pointerId ? b : a;
      const before = Math.hypot(prev.clientX - other.clientX, prev.clientY - other.clientY);
      const now = Math.hypot(e.clientX - other.clientX, e.clientY - other.clientY);
      if (before > 0) view.zoom = Math.max(limit.zoom[0], Math.min(limit.zoom[1], view.zoom * (now / before)));
    } else if (drag) {
      view.yaw = clamp(view.yaw - (e.clientX - drag.x) * 0.01, limit.yaw);
      view.pitch = clamp(view.pitch + (e.clientY - drag.y) * 0.006, limit.pitch);
      drag = { x: e.clientX, y: e.clientY };
    }
    view.dirty = true;
  });
  const end = (e) => { points.delete(e.pointerId); if (!points.size) drag = null; };
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    view.zoom = Math.max(limit.zoom[0], Math.min(limit.zoom[1], view.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1)));
    view.dirty = true;
  }, { passive: false });
  canvas.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
    if (!k) return;
    e.preventDefault();
    view.spin = false;
    view.yaw = clamp(view.yaw + k[0], limit.yaw);
    view.pitch = clamp(view.pitch + k[1], limit.pitch);
    view.dirty = true;
  });

  host.append(canvas);
  const observer = "IntersectionObserver" in window ? new IntersectionObserver((list) => { view.visible = list[0].isIntersecting; view.dirty = true; }) : null;
  observer?.observe(canvas);
  const resize = "ResizeObserver" in window ? new ResizeObserver(() => { view.dirty = true; }) : null;
  resize?.observe(canvas);
  frame = requestAnimationFrame(loop);

  return {
    actions: [...clips.keys()],
    isScene,
    setAction(name) { view.clip = name ? clips.get(name) || null : null; view.start = performance.now(); view.dirty = true; },
    setSpin(on) { view.spin = on; view.dirty = true; },
    destroy() {
      view.stop = true;
      cancelAnimationFrame(frame);
      observer?.disconnect();
      resize?.disconnect();
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}
