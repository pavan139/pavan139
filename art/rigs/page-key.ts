/** A link as a key of solid steel, like the ones on the site. `text` is what stands on it, `red=1` the one that matters most. */
import type { Kit, Rig, RigModule } from '../rig';
import { Grain, HUE, M, type Surf } from '../surf';
import { DAY } from './page-kit';

const q = new URLSearchParams(location.search);
/** room around the key: little on the left, so that it lines up with the text above, and more where its shadow falls */
const [LEFT, RIGHT, TOP, BOTTOM] = [2, 13, 5, 15];

function build(k: Kit): Rig {
  const [w, h] = [k.w + 80 - LEFT - RIGHT, k.h + 80 - TOP - BOTTOM];
  const at: [number, number, number] = [(LEFT - RIGHT) / 2, (BOTTOM - TOP) / 2, 0];
  const red = q.get('red') === '1';
  const cap: Surf = red ? { ...M.red, c: DAY ? 0xc8290f : 0xb8260d, g: Grain.brushX } : DAY ? { ...M.white, m: 1, g: Grain.brushX } : { ...M.black, c: 0x2c2d30 };
  k.still.slab(w, h, 11, cap, { r: 7, bevel: 1.8, dish: 1.1, at });
  k.still.label(q.get('text') ?? 'Email', Number(q.get('px') ?? 16), { at: [at[0], at[1] - 5.6, 11], ink: red || !DAY ? 'light' : 'dark', align: 'center', weight: 600 });
  return { update: () => false };
}
export default { build } satisfies RigModule;
