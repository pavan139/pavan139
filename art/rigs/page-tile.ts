/**
 * One tile of the wall of labs: a machine from the site, and under it the name of its repository in
 * solid letters. `of` in the address says which machine, `name` what stands under it.
 */
import { Kit, type Frame, type Rig, type RigModule } from '../rig';
import { DAY, title } from './page-kit';
import { Grain } from '../surf';

const q = new URLSearchParams(location.search);
/** the machine stands this much higher than the middle, to make room for the name, and this much to the left, for its shadow */
const UP = Number(q.get('up') ?? 17);
const LEFT = Number(q.get('left') ?? 6);

async function build(k: Kit): Promise<Rig> {
  const of = q.get('of')!;
  const mod = ((await import(/* @vite-ignore */ `/src/wall/rigs/${of}.ts`)) as { default: RigModule }).default;
  const [w, h] = mod.size!;
  const inner = new Kit(k.stage, w, h, false, k.scale, null);
  const rig = await mod.build(inner);
  inner.finish();
  inner.root.position.set(-LEFT, UP, 0);
  k.root.add(inner.root);
  const size = Number(q.get('size') ?? 27);
  const text = q.get('name') ?? of;
  // the color of the text on the page around it
  const face = { c: Number(DAY ? 0x1f2328 : 0xf0f6fc), r: 1, m: 0, g: Grain.label };
  title(k, text, { x: -LEFT, y: UP - h / 2 - size * 1.12, size, deep: Number(q.get('deep') ?? 2), bevel: 0, face, side: face });
  const seen = { eye: { x: 0, y: 0, z: 0 } } as Frame;
  return {
    update(f) {
      const eye = { ...f.eye, x: f.eye.x + LEFT, y: f.eye.y - UP };
      return rig.update?.(Object.assign(seen, f, { eye }));
    },
  };
}
export default { build } satisfies RigModule;
