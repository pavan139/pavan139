/** One of the large machines of the wall in its narrow layout, moved a little up and to the left to make room for its shadow. */
import { Kit, type Frame, type Rig, type RigModule } from '../rig';

const q = new URLSearchParams(location.search);
const LEFT = Number(q.get('left') ?? 11);
const UP = Number(q.get('up') ?? 7);

async function build(k: Kit): Promise<Rig> {
  const mod = ((await import(/* @vite-ignore */ `/src/wall/rigs/${q.get('of')}.ts`)) as { default: RigModule }).default;
  const small = q.get('wide') === '1' ? undefined : mod.small;
  const [w, h] = small ?? mod.size!;
  const inner = new Kit(k.stage, w, h, !!small, k.scale, null);
  const rig = await mod.build(inner);
  inner.finish();
  inner.root.position.set(-LEFT, UP, 0);
  k.root.add(inner.root);
  const seen = { eye: { x: 0, y: 0, z: 0 } } as Frame;
  return {
    update(f) {
      return rig.update?.(Object.assign(seen, f, { eye: { ...f.eye, x: f.eye.x + LEFT, y: f.eye.y - UP } }));
    },
  };
}
export default { build } satisfies RigModule;
