/** What the pictures of the profile share. */
import { Builder } from '../build';
import { layout, letter, METRICS } from '../glyph';
import { Part } from '../parts';
import type { Kit } from '../rig';
import type { Surf } from '../surf';

/** drawn for GitHub's light theme? */
export const DAY = new URLSearchParams(location.search).get('night') === '0';

/** A line of solid letters. Its middle is at x, its baseline at y, and it stands `deep` px out of the page. */
export function title(k: Kit, text: string, o: { x: number; y: number; size: number; deep: number; bevel: number; face: Surf; side: Surf }): void {
  const line = layout(text);
  const x0 = o.x - (line.width * o.size) / 2;
  line.forEach(({ ch, x }, i) => {
    if (!ch.trim()) return;
    const next = line[i + 1]?.x ?? line.width;
    const [mx, my] = [x0 + ((x + next) / 2) * o.size, o.y + METRICS.x * 0.6 * o.size];
    const b = new Builder(null);
    for (const g of letter(ch, 12)) {
      const f = (p: readonly [number, number]): [number, number] => [x0 + (x + p[0]) * o.size - mx, o.y + p[1] * o.size - my];
      b.prism(g.outer.map(f), o.deep, o.face, { holes: g.holes.map((h) => h.map(f)), bevel: o.bevel, round: 1, crease: 28, side: o.side });
    }
    const part = new Part(b.geometry(), k.stage.solid);
    part.position.set(mx, my, 0);
    k.root.add(part);
  });
}
