/**
 * What the name on the profile needs beyond the kit: another lens, and letters as outlines.
 */
import { layout, letter } from '../glyph';
import type { V2 } from '../build';
import type { Gl } from '../gl';
import type { Kit } from '../rig';
import type { View } from '../stage';

/** Where the eye is: `far` px in front of the page, and for each of them this much to the right and up. */
export interface Lens {
  x: number;
  y: number;
  far: number;
}

/**
 * Looks at the picture through a long lens from off its middle. The page itself stays exactly where
 * it is, faces that lie parallel to it keep their shape, and whatever stands out of it is moved to
 * the side by its height: so a part that rises out of the page is seen to rise.
 */
export function look(k: Kit, lens: Lens): void {
  const s = k.stage;
  const render = s.render.bind(s);
  s.render = (v: View) => render({ ...v, eyeX: v.width / 2 + lens.x * lens.far, eyeY: v.height / 2 - lens.y * lens.far, eyeZ: lens.far });
}

/**
 * How the page below takes the shadows: `strength` makes all of them lighter, and toward the edges of
 * the picture (so many px from each) they fade out, so that no shadow ends in a cut. (The page is
 * drawn as a film that darkens what lies below; this puts one more factor into its shader. It has to
 * be called before the first picture.)
 */
export function film(k: Kit, o: { strength?: number; left?: number; right?: number; top?: number; bottom?: number; size: readonly [w: number, h: number] }): void {
  const s = k.stage as unknown as { wallMat: { parts: WebGLShader[] }; gl: Gl };
  const gl = s.gl.gl;
  const source = s.wallMat.parts.map((p) => gl.getShaderSource(p)!.replace(/^#version.*\n/, ''));
  const near = (d: number | undefined, from: string) => (d ? ` * smoothstep(0., ${d.toFixed(1)}, ${from})` : '');
  const [w, h] = o.size.map((v) => v.toFixed(1));
  const part = `${(o.strength ?? 1).toFixed(3)}${near(o.left, 'vP.x')}${near(o.right, `${w} - vP.x`)}${near(o.top, '-vP.y')}${near(o.bottom, `vP.y + ${h}`)}`;
  const fragment = source[1]!.replace('vec3 T = encode(col), P = vC;', `vec3 P = vC, T = mix(P, encode(col), ${part});`);
  if (fragment !== source[1]) s.wallMat = s.gl.program(source[0]!, fragment) as unknown as typeof s.wallMat;
}

/**
 * Moves the key light (a direction toward it). Shadows, highlights and the lamp that is mirrored in
 * polished parts all follow. It has to be called before the first picture, and must not come in
 * flatter than the light the shadow maps were made for: |x / z| up to 0.55, |y / z| up to 0.7.
 */
export function lamp(k: Kit, x: number, y: number, z: number): void {
  const s = k.stage as unknown as { light: number[]; dark: number; setNight(n: number): void; u: { uSlope: { value: number[] } } };
  const l = Math.hypot(x, y, z);
  [x, y, z].forEach((v, i) => (s.light[i] = v / l));
  s.u.uSlope.value = [x / z, y / z];
  // (how strong it is depends on where it stands)
  const n = s.dark;
  s.dark = -1;
  s.setNight(n);
}

/** The point at height z that is seen at x, y of the page. */
export const under = (l: Lens, x: number, y: number, z: number): V2 => {
  const near = z / l.far;
  return [x + (l.x * l.far - x) * near, y + (l.y * l.far - y) * near];
};

export interface Glyph {
  ch: string;
  /** where it starts on the line, and how wide it is, in px */
  x: number;
  w: number;
  /** its loops, from its own left end and the baseline: solid ones counterclockwise, the holes in them clockwise */
  solids: { outer: V2[]; holes: V2[][] }[];
}
/** A line of type as outlines, `size` px to the em. */
export function type(text: string, size: number, o: { track?: number; steps?: number } = {}): { width: number; glyphs: Glyph[] } {
  const line = layout(text, o.track ?? 0);
  const glyphs: Glyph[] = [];
  line.forEach(({ ch, x }, i) => {
    if (!ch.trim()) return;
    const next = line[i + 1]?.x ?? line.width;
    const up = (p: readonly V2[]): V2[] => p.map(([a, b]) => [a * size, b * size]);
    glyphs.push({ ch, x: x * size, w: (next - x) * size, solids: letter(ch, o.steps ?? 12).map((g) => ({ outer: up(g.outer), holes: g.holes.map(up) })) });
  });
  return { width: line.width * size, glyphs };
}
/** The ends of a loop: left, right, bottom, top. */
export const reach = (loops: readonly (readonly V2[])[]): [number, number, number, number] => {
  let [a, b, c, d] = [1e9, -1e9, 1e9, -1e9];
  for (const l of loops) for (const [x, y] of l) [a, b, c, d] = [Math.min(a, x), Math.max(b, x), Math.min(c, y), Math.max(d, y)];
  return [a, b, c, d];
};
