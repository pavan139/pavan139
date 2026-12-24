/**
 * The name on the profile: its sixteen letters are the heads of sixteen pistons on one camshaft.
 *
 * What drives what: the shaft carries a cam for every letter, each a step behind its neighbor. The
 * nose of a cam pushes the roller of its piston, the piston slides in a brass bush in the rail, and
 * the letter on it rises out of the page. So one turn of the shaft is one wave through the name, and
 * as long as all noses point away from the letters, the name stands in line. Two pairs of gears take
 * the turn down to a drum with four sides. It goes on by a quarter at a time, as a Geneva drive
 * does, and each side carries one line about the person: LINES. (On a phone every word has a shaft of
 * its own, and cranks with a rod over all three keep them in step.)
 */
import { Builder, circle, slot, type V2 } from '../build';
import { LYING } from '../machine';
import { Cam, gearOutline, meshed, TAU } from '../mechanics';
import { Part } from '../parts';
import { type Kit, type Rig, type RigModule } from '../rig';
import { HUE, M, type Surf } from '../surf';
import { film, lamp, look, reach, type, under, type Lens } from './hero-lens';
import { DAY } from './page-kit';

const NAME = ['Pavan', 'Reddy', 'Mogili'] as const;
/** what the drum says, a side at a time */
const LINES = ['Applied AI Engineer', 'RAG, LLM evals, AI agents', 'Senior Data Scientist at Fidelity', 'Open to applied AI roles'] as const;
/** the letters before each word */
const BEFORE = [0, 5, 10, 16] as const;
/** the letter whose cam is the one to follow */
const RED = 2;
/** seconds for a round, which is one turn of the shaft at an even speed */
const ROUND = 10;
/** how long the drum takes for a quarter turn, and how long before the next line is due it has arrived */
const [QUARTER, EARLY] = [0.85, 0.1];
/** how much of a turn lifts a letter, and how far the last letter is behind the first, in turns */
const LOBE = 132 / 360;
const SPREAD = 138 / 360;
/** when the first letter starts to rise. (The rest of the time that nothing is lifted is the pause at the end.) */
const START = 0.35;
/** `only=drum` in the address draws the four sides of the drum and nothing else: render.py cuts them out of the whole picture with that */
const ALONE = new URLSearchParams(location.search).get('only') === 'drum';

// ------------------------------------------------------------------ what things are made of
const FACE: Surf = DAY ? { c: 0x0b0c0d, r: 0.42, m: 0.81 } : { c: 0xeceef0, r: 0.36, m: 0.8, g: 3 };
const SIDE: Surf = DAY ? { c: 0x8d9196, r: 0.32, m: 1 } : { c: 0x9a9da2, r: 0.32, m: 1 };
const BLOCK: Surf = DAY ? { c: 0xb9bdc2, r: 0.34, m: 0.9, g: 3 } : { c: 0x70747a, r: 0.36, m: 0.9, g: 3 };
const GROUND: Surf = DAY ? { c: 0xcdd0d4, r: 0.32, m: 0.7 } : { c: 0xf0f2f4, r: 0.3, m: 0.5 };
/** the drum, the rail and the posts: a little lighter on a dark page, so that they stand out from it */
const PLATE: Surf = DAY ? M.black : { ...M.black, c: 0x44474d };
const CARMINE: Surf = { c: DAY ? HUE.red : 0xdc3418, r: 0.3, m: 0.3, k: 0.25 };

async function build(k: Kit): Promise<Rig> {
  const small = k.w < 400;
  // from below and a little from the left, so that the cams and the gears are seen as shapes
  const lens: Lens = { x: -0.2, y: small ? -0.5 : -0.62, far: 2600 };
  look(k, lens);
  // (a little lower than on the site, so that it reaches the cams under the rail)
  lamp(k, DAY ? -0.44 : -0.36, 0.22, DAY ? 0.87 : 0.9);
  const [W, H] = [k.w + 80, k.h + 80];
  if (!ALONE) film(k, { strength: DAY ? 0.8 : 1, right: 26, bottom: 14, left: 6, size: [W, H] });
  const s = k.still;

  // ------------------------------------------------------------------ sizes
  const ink = (text: string) => reach(type(text, 1).glyphs.flatMap((g) => g.solids.map((o) => o.outer.map(([x, y]): V2 => [x + g.x, y]))));
  const full = ink(NAME.join(' '));
  const em = small ? 72 : 816 / (full[1] - full[0]);
  /** everything else is measured in this: a px at a type size of 88 px */
  const u = em / 88;
  /** how far a letter rises */
  const most = (small ? 19 : 26) * u;
  const base = (small ? 11 : 12.5) * u;
  const roller = 5.5 * u;
  const camW = 11 * u;
  const cam = new Cam((p) => (Math.abs(p - 0.25) < LOBE / 2 ? most * Math.cos((Math.PI * (p - 0.25)) / LOBE) ** 2 : 0), base, roller);
  const Z = { shaft: base + most + 1.5 * u, roller: 0, fork: 0, rail: 0, block: 0, letter: 0, face: 0 };
  Z.roller = Z.shaft + base + roller;
  Z.fork = Z.roller + 11 * u;
  Z.rail = Z.fork + most + 1.5 * u;
  Z.block = Z.rail + 6.5 * u;
  Z.letter = Z.block + 9 * u;
  Z.face = Z.letter + 12 * u;
  /** the angle of the shaft at this part of a round */
  const angle = (part: number) => -part * TAU;
  const lag = (i: number) => START / ROUND + LOBE / 2 + (i / (BEFORE[3] - 1)) * SPREAD;

  const moves: ((part: number) => void)[] = [];
  let drum: Part;

  /** Some words of the name on one shaft. The middle of its letters and their baseline are seen at x, y. */
  function row(words: readonly number[], x: number, y: number, frame?: { xa: number; xb: number; out: number }) {
    const near = 1 - Z.face / lens.far;
    const text = words.map((w) => NAME[w]).join(' ');
    const size = ink(text);
    const line = type(text, em * near);
    const [xm, yb] = under(lens, x, y, Z.face);
    const x0 = xm - ((size[0] + size[1]) / 2) * em * near;
    const ys = yb - 5 * u;
    const from = BEFORE[words[0]!]!;
    const n = line.glyphs.length;
    const word = line.glyphs.map((_, i) => words.find((w) => i + from < BEFORE[w + 1]!)!);
    const ends = line.glyphs.map((g) => {
      const [a, b] = reach(g.solids.map((o) => o.outer));
      return [x0 + g.x + a, x0 + g.x + b] as const;
    });
    const X = ends.map(([a, b]) => (a + b) / 2);

    // ---- the pistons, with a letter on each
    const pistons = line.glyphs.map((g, i) => {
      const b = new Builder(k.stage.labels);
      const f = ([px, py]: V2): V2 => [x0 + g.x + px - X[i]!, py + yb - ys];
      for (const o of g.solids) b.prism(o.outer.map(f), Z.face - Z.letter, FACE, { at: [0, 0, Z.letter], holes: o.holes.map((h) => h.map(f)), bevel: (DAY ? 1 : 1.3) * u, round: 2, crease: 28, side: SIDE });
      // (the dot of an i is held by a strap behind the letter)
      if (g.solids.length > 1) b.box(7 * u, 62 * u, 3 * u, M.black, { at: [0, 5 * u + 31 * u, Z.letter - 1 * u], bevel: 0.5 });
      // the block it stands on, which fits its neighbors
      const l = i && word[i - 1] === word[i] ? (ends[i - 1]![1] + ends[i]![0]) / 2 + 0.5 * u : ends[i]![0] - 2 * u;
      const r = i < n - 1 && word[i + 1] === word[i] ? (ends[i]![1] + ends[i + 1]![0]) / 2 - 0.5 * u : ends[i]![1] + 2 * u;
      b.box(r - l, 16 * u, Z.letter - Z.block, BLOCK, { at: [(l + r) / 2 - X[i]!, 0, (Z.letter + Z.block) / 2], bevel: 0.9 * u });
      // the rod, and the fork with the roller
      b.cyl(3.6 * u, Z.block - Z.fork + 1, M.rod, { at: [0, 0, Z.fork - 0.5], segs: 18, bevel: 0 });
      const t = Z.fork - Z.roller;
      b.box(17 * u, 10 * u, 4.6 * u, M.black, { at: [0, 0, Z.fork - 2.3 * u], bevel: 0.7 * u });
      for (const d of [-1, 1]) b.box(2.4 * u, 10 * u, t + 3 * u, M.black, { at: [d * 7.3 * u, 0, Z.roller + t / 2 - 1.5 * u], bevel: 0.5 * u });
      b.cyl(roller, 11.6 * u, GROUND, { at: [-5.8 * u, 0, Z.roller], rot: LYING, segs: 22, back: true, bevel: 0.6 * u });
      const p = new Part(b.geometry(), k.stage.solid);
      k.root.add(p);
      return p;
    });

    // ---- the shaft and its cams
    const { xa, xb, out } = frame ?? { xa: X[0]! - 19 * u, xb: X[n - 1]! + 15 * u, out: 4.5 * u };
    const bar = k.part((b) => void b.cyl(6.2 * u, xb - xa + 2 * out, M.rod, { rot: LYING, segs: 24 }), { at: [xa - out, ys, Z.shaft] });
    const make = (surf: Surf) => (b: Builder) => void b.in({ rot: LYING }, (p) => {
      p.prism(cam.outline(120), camW, surf, { at: [0, 0, -camW / 2], bevel: 0.8 * u, back: true, crease: 40 });
      p.cyl(8.6 * u, camW + 4 * u, M.black, { at: [0, 0, -camW / 2 - 2 * u], segs: 24, back: true, bevel: 0.5 * u });
    });
    const sets = [false, true].map((red) => {
      const own = X.map((_, i) => i).filter((i) => (i + from === RED) === red);
      return { own, c: own.length ? k.copies(own.length, make(red ? CARMINE : GROUND)) : null };
    });

    // ---- the rail the pistons slide in, and the posts that hold rail and shaft
    const [ra, rb] = [Math.min(ends[0]![0] - 4 * u, xa - 6 * u), Math.max(ends[n - 1]![1] + 4 * u, xb + 6 * u)];
    s.box(rb - ra, 18 * u, 6 * u, PLATE, { at: [(ra + rb) / 2, ys, Z.rail + 3 * u], bevel: 0.9 * u });
    for (const v of X) s.lathe([[6.8 * u, 0], [6.8 * u, 0.4], [3.8 * u, 0.4]], M.brass, { at: [v, ys, Z.rail + 6 * u], segs: 22, bevel: 0.2 });
    const post = (v: number) => {
      s.box(8 * u, 20 * u, Z.rail, PLATE, { at: [v, ys, Z.rail / 2], bevel: 0.9 * u });
      s.box(8 * u, 40 * u, 5 * u, PLATE, { at: [v, ys, 2.5 * u], bevel: 0.8 * u });
      s.cyl(8.8 * u, 11 * u, M.brass, { at: [v - 5.5 * u, ys, Z.shaft], rot: LYING, bore: 6.2 * u, bevel: 0.5, segs: 24, back: true });
      s.screw(v, ys - 15 * u, 5 * u, 2.6 * u, M.steel);
    };
    post(xa);
    post(xb);

    moves.push((part) => {
      const a = angle(part);
      bar.rotation.x = a;
      for (const { own, c } of sets) {
        own.forEach((i, j) => {
          const turn = a + lag(i + from) * TAU;
          c!.pose(j, X[i]!, ys, Z.shaft, turn, 0, 0);
          pistons[i]!.position.set(X[i]!, ys, cam.out(turn) - base - roller);
        });
      }
    });
    /** the middle of the gap after a letter */
    const gap = (i: number) => (ends[i - from]![1] + ends[i - from + 1]![0]) / 2;
    return { ys, xa, xb, X, ends, post, gap };
  }

  // ------------------------------------------------------------------ the drive
  const T = small ? 16 : 20;
  /** (large enough that the edges of the drum pass under the noses of the cams) */
  const gear = { r: (small ? 27.5 : 34) * u, w: 10 * u };
  const wheel = (surf: Surf, bored: boolean) => (b: Builder) => void b.in({ rot: LYING }, (c) => {
    b.teeth = T;
    c.prism(gearOutline(T, gear.r), gear.w, surf, { at: [0, 0, -gear.w / 2], bevel: 0.7 * u, crease: 26, back: true, holes: Array.from({ length: bored ? 5 : 0 }, (_, i) => circle(gear.r * 0.15, gear.r * 0.58 * Math.cos((i / 5) * TAU), gear.r * 0.58 * Math.sin((i / 5) * TAU), 14)) });
    c.cyl(11 * u, gear.w + 4 * u, M.turned, { at: [0, 0, -gear.w / 2 - 2 * u], segs: 24, back: true, bevel: 0.6 * u });
  });
  /** The drum under the shaft at ys, and the gears at these places that turn it. */
  function drive(ys: number, at: readonly number[], text: number): void {
    const yd = ys - 2 * gear.r;
    const upper = k.copies(at.length, wheel(M.steel, false));
    const lower = k.copies(at.length, wheel(M.brass, true));
    const [a, b] = [Math.min(...at), Math.max(...at)];
    const x = (a + b) / 2;
    const [w, h] = [b - a - 39 * u, (small ? 31 : 38) * u];
    drum = k.part((d) => {
      LINES.forEach((line, i) => d.in({ rot: [(-i * TAU) / 4, 0, 0] }, (q) => {
        q.slab(w, h, 5 * u, PLATE, { at: [0, 0, h / 2 - 5 * u], r: 2.2 * u, bevel: 1.1 * u });
        for (const e of [-1, 1]) for (const f of [-1, 1]) q.screw(e * (w / 2 - 6 * u), f * (h / 2 - 6 * u), h / 2, 2.1 * u, M.steel);
        q.label(line, text, { at: [0, -text * 0.35, h / 2], ink: 'light', align: 'center', weight: 600, max: w - 25 * u });
      }));
      d.box(w - 3 * u, h - 6 * u, h - 6 * u, M.ink, { bevel: 0 });
      if (!ALONE) d.cyl(4.6 * u, b - a + 12 * u, M.rod, { at: [-(b - a) / 2 - 6 * u, 0, 0], rot: LYING, segs: 18, back: true, bevel: 0.5 * u });
    }, { at: [x, yd, Z.shaft] });
    // the two posts it turns in
    for (const d of [-1, 1]) {
      const at = x + d * (w / 2 + 6.5 * u);
      s.box(7 * u, 17 * u, Z.shaft + 8 * u, PLATE, { at: [at, yd, (Z.shaft + 8 * u) / 2], bevel: 0.8 * u });
      s.box(7 * u, 34 * u, 5 * u, PLATE, { at: [at, yd, 2.5 * u], bevel: 0.8 * u });
      s.cyl(7 * u, 9 * u, M.brass, { at: [at - 4.5 * u, yd, Z.shaft], rot: LYING, bore: 4.6 * u, segs: 22, back: true, bevel: 0.4 * u });
    }
    const every = ROUND / LINES.length;
    moves.push((part) => {
      const turn = angle(part);
      at.forEach((v, i) => {
        upper.pose(i, v, ys, Z.shaft, turn, 0, 0);
        // (seen along the shaft, the drive stands on the side of -y)
        lower.pose(i, v, yd, Z.shaft, meshed(turn, T, T, Math.PI), 0, 0);
      });
      const t = part * ROUND;
      const on = Math.min(Math.max((t % every - (every - QUARTER - EARLY)) / QUARTER, 0), 1);
      drum.rotation.x = ((Math.floor(t / every) + on * on * on * (on * (6 * on - 15) + 10)) * TAU) / 4;
    });
  }

  /**
   * Shafts that lie under each other, turned as one: a crank on each of them, and a rod over all the
   * pins, as on the wheels of a locomotive. `ahead` is how far the crank is ahead of the cams, in turns.
   */
  function couple(x: number, all: readonly number[], side: 1 | -1, ahead: number): void {
    const arm = 10 * u;
    const discs = k.copies(all.length, (b) => void b.in({ rot: LYING }, (c) => {
      c.prism(circle(17 * u, 0, 0, 40), 5 * u, M.black, { at: [0, 0, -2.5 * u], bevel: 0.7 * u, back: true });
      c.cyl(9 * u, 7 * u, M.turned, { at: [0, 0, -3.5 * u], segs: 22, back: true, bevel: 0.5 * u });
      c.cyl(3.6 * u, 16 * u, M.rod, { at: [arm, 0, side > 0 ? 0 : -16 * u], segs: 16, back: true, bevel: 0.5 * u });
    }));
    const long = Math.max(...all) - Math.min(...all);
    const rod = k.part((b) => void b.in({ rot: LYING }, (c) => {
      const at = side * 9 * u - 2.5 * u;
      const pins = all.map((y) => y - Math.min(...all));
      c.prism(slot(0, 0, long, 0, 8 * u, 8), 5 * u, M.steel, { at: [0, 0, at], bevel: 0.8 * u, back: true });
      for (const p of pins) {
        c.prism(circle(7.4 * u, p, 0, 26), 6.4 * u, M.steel, { at: [0, 0, at - 0.7 * u], bevel: 0.8 * u, back: true });
        c.cyl(5 * u, 7.4 * u, M.brass, { at: [p, 0, at - 1.2 * u], bore: 3.6 * u, segs: 20, back: true, bevel: 0.4 * u });
      }
    }));
    moves.push((part) => {
      const a = angle(part) + ahead * TAU;
      all.forEach((y, i) => discs.pose(i, x, y, Z.shaft, a, 0, 0));
      rod.position.set(x, Math.min(...all) + arm * Math.cos(a), Z.shaft + arm * Math.sin(a));
    });
  }

  // ------------------------------------------------------------------ put together
  if (!small) {
    const r = row([0, 1, 2], -5, H / 2 - 88);
    // the posts stand between the words, the gears after the v and the second o
    r.post(r.gap(4));
    r.post(r.gap(9));
    drive(r.ys, [r.gap(2), r.gap(11)], 29 * u);
  } else {
    const x = 7;
    const mid = under(lens, x, 0, Z.shaft)[0];
    // one frame for all three words, so that the cranks stand in line
    const frame = { xa: mid - 137 * u, xb: mid + 117 * u, out: 27.5 * u };
    const ys = [0, 1, 2].map((w) => row([w], x, H / 2 - 63 - w * 113, frame).ys);
    drive(ys[2]!, [frame.xa - 12 * u, frame.xb + 12 * u], 17);
    // (a quarter turn apart, so that one of them always pulls)
    couple(frame.xa - 23 * u, ys, -1, 0);
    couple(frame.xb + 23 * u, ys, 1, 0.25);
  }
  let last = -1;
  return {
    update(f) {
      const part = f.calm ? 0 : (f.t % ROUND) / ROUND;
      if (part === last) return false;
      last = part;
      for (const m of moves) m(part);
      if (ALONE) for (const c of k.root.children) c.visible = c === drum;
      return true;
    },
  };
}
export default { build } satisfies RigModule;
