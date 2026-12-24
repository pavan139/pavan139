"""Draws the pictures of the profile README.

    python3 render.py [name ...] [--stills] [--again]

Every picture is a machine from pavanmogili.com (or one of the few in rigs/, which use the same parts), drawn by the
site's own WebGL engine in a headless browser, once for GitHub's dark theme and once for the light one. Nothing is drawn
behind it, so the steel stands on the page itself and its shadow falls there too. Each picture becomes a still (.webp)
and, if it has a loop, a moving picture (.avif) in pictures/. See README.md for how to set up the site.
"""
import argparse, base64, hashlib, io, json, os, shutil, subprocess, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from colors import github

HERE = Path(__file__).resolve().parent
THEMES = {'dark': 'night=1&wall=0d1117', 'light': 'night=0&wall=ffffff'}
OVER = 2        # drawn this many times larger, then scaled down
PACE = 1.5      # seconds of a machine's own time in one second of the picture


@dataclass
class Picture:
    name: str
    rig: str                                # the machine, as an address of the site's rig bench
    size: tuple[int, int]                   # the window it is drawn in, in px of its own layout
    width: int                              # px of the finished picture (twice what the page shows)
    still: float                            # the moment of the still
    loop: list[tuple] = field(default_factory=list)  # stretches of its time: (from, to) or (from, to, pace)
    melt: float = 0                         # seconds in which the end melts into the start, where they are not alike
    fps: int = 20
    quality: int = 50
    accent: str = 'green'                   # what the red of the machine becomes: see colors.py
    steps: int = 0                          # also an SVG that steps through this many pictures a second, for Safari

    def clock(self) -> list[float]:
        """The moments of the loop, one for each frame. Where the pace changes, it changes smoothly."""
        if not self.loop: return []
        parts = [(a, b, *(p or [PACE])) for a, b, *p in self.loop]
        ends = np.array([b for _, b, _ in parts]); pace = np.array([p for *_, p in parts], float)
        def speed(t):
            k = min(int(np.searchsorted(ends, t, 'right')), len(parts) - 1)
            v = pace[k]
            for j in (k - 1, k):                 # near a change of pace: in between, over a second of its time
                if 0 <= j < len(parts) - 1 and abs(t - ends[j]) < .5:
                    v = pace[j] + (pace[j + 1] - pace[j]) * (t - ends[j] + .5)
            return v
        t, out = parts[0][0], []
        while t < ends[-1] - .5 * speed(t) / self.fps:
            out.append(round(float(t), 4)); t += speed(t) / self.fps
        return out


def tile(name, still, *loop, **kw):
    return Picture(name, f'page-tile&of={name}', (412, 308), 422, still, list(loop), **kw)



def agent(name, still, *loop, **kw):
    return Picture(name, f'page-tile&of={name}&size=21&up=13', (412, 298), 564, still, list(loop), **kw)


def machine(name, rig, still, *loop, **kw):
    return Picture(name, f'page-machine&of={rig}', (406, 456), 778, still, list(loop), **kw)


def hero(name, size, **kw):
    return Picture(name, 'hero', size, 2 * size[0], 1 / 60, [(1 / 60, 10 + 1 / 60, 1)], **kw)


def key(name, text, width, more=''):
    return Picture(name, f'page-key&text={text}{more}', (width, 62), 2 * width, 1, accent='button')


PICTURES = [
    hero('hero', (846, 300), steps=8), hero('hero-narrow', (308, 410), steps=8),
    key('key-email', 'Email', 108, '&red=1'),
    key('key-linkedin', 'LinkedIn', 128),
    key('key-site', 'pavanmogili.com', 190),
    machine('plandesk', 'plandesk', 38, (1.6, 11), (11, 33, 6), (33, 41.9), melt=.4),
    machine('count-lineages', 'lineages', 16.5, (1.5, 28.0)),
    machine('turtledove', 'turtledove', 14.5, (2.25, 26.75)),
    agent('capability-guard', 22, (8.0, 32.0)),
    agent('resilient-agent-runtime', 16.5, (10.3, 35.3), melt=.3),
    agent('agent-regression', 59, (27.7, 60.0, 1.8), melt=.4, accent='red'),
    tile('temporal-rag', 19.5, (8.4, 19.8)),
    tile('hard-negative-retrieval', 31, (8.7, 32.2)),
    tile('tool-calling-lab', 70.5, (35.3, 71.7, 1.9), accent='red'),
    tile('agent-arena', 12.7, (12.7, 26.0), melt=.4),
    tile('speculative-decoding', 57.3, (57.3, 68.0), melt=.3),
    tile('constrained-generation', 19, (16.7, 42.4), melt=.3),
    tile('model-router', 16, (16.0, 32.3), melt=.3),
    tile('servegate', 18, (0.0, 24.3), melt=.4),
    tile('drift-sentinel', 32, (17.3, 38.0), melt=.5, accent='red'),
    tile('chronofeature', 12.5, (4.7, 22.2)),
    tile('eventflow', 47.5, (26.5, 56.9, 1.8), melt=.3),
    tile('incremental-lakehouse', 31, (15.6, 36.0), accent='red'),
    tile('query-forge', 43, (21.5, 43.3)),
    tile('model-ledger', 40, (33.0, 47.3), melt=.3),
    tile('quorum-lab', 32, (13.5, 37.5)),
    tile('pixel-to-program', 36.2, (19.0, 38.2), accent='red'),
]


def fade(a: np.ndarray, px: int) -> np.ndarray:
    """A shadow that reaches the edge of the picture runs out softly instead of being cut."""
    h, w = a.shape[:2]
    ramp = lambda n: np.minimum(1, np.minimum(np.arange(n) + .5, n - np.arange(n) - .5) / px)
    return a * (ramp(h)[:, None] * ramp(w)[None])[..., None]


def shrink(path: Path, width: int) -> Image.Image:
    """A frame at its final size. Colors are multiplied by their opacity meanwhile, so that no edge bleeds."""
    im = Image.open(path).convert('RGBa')
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    a = fade(np.asarray(im, np.float32), max(4, width // 45))
    return Image.fromarray((a + .5).astype(np.uint8), 'RGBa').convert('RGBA')


def draw(job) -> None:
    """Draws one part of a picture's frames and keeps them in frames/, at their final size."""
    p, theme, times, folder, args = job
    w, h = p.size
    with tempfile.TemporaryDirectory(dir=args.tmp) as d:
        env = {**os.environ, 'SITE': args.site, 'BENCH': args.bench, 'CHROME': args.chrome}
        subprocess.run(['nice', '-n', str(args.nice), 'node', str(HERE / 'frames.mjs'), d, f'rig={p.rig}&w={w}&h={h}&{THEMES[theme]}&q=high', '--dpr', str(OVER * p.width / w), '--times', ','.join(map(str, times))], check=True, env=env)
        for i, t in enumerate(times):
            shrink(Path(d) / f'{i:04d}.png', p.width).save(folder / f'{t:.4f}.png', compress_level=1)


def stepping(frames: list[Image.Image], ticks: list[int], tick: float, quality: int) -> str:
    """An SVG that shows the frames one after the other, each for so many ticks. Safari draws the see-through parts of a
    moving AVIF black and stutters on moving WebP, but it runs the styles inside an SVG and keeps still WebP clear."""
    w, h = frames[0].size
    total = sum(ticks)
    show = lambda n: f'@keyframes s{n}{{0%{{visibility:visible}}{100 * n / total:.4f}%{{visibility:hidden}}}}'
    css = f'image{{visibility:hidden;animation:{total * tick:.3f}s step-end infinite}}' + ''.join(map(show, sorted(set(ticks))))
    out, at = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><style>{css}</style>'], 0
    for im, n in zip(frames, ticks):
        data = io.BytesIO(); im.save(data, 'WEBP', quality=quality, method=6, alpha_quality=80)
        out.append(f'<image style="animation-name:s{n};animation-delay:{(at - total) * tick:.3f}s" width="{w}" height="{h}" href="data:image/webp;base64,{base64.b64encode(data.getvalue()).decode()}"/>')
        at += n
    return ''.join(out) + '</svg>'


def rests(frames: list[np.ndarray]) -> tuple[list[Image.Image], list[int]]:
    """The frames that differ from the one before, and for how many frames each one stands."""
    pages, long = [], []
    for f in frames:
        if pages and np.abs(f - pages[-1]).max() < 5: long[-1] += 1
        else: pages.append(f); long.append(1)
    return [Image.fromarray((f + .5).astype(np.uint8), 'RGBa').convert('RGBA') for f in pages], long


def encode(job) -> str:
    p, theme, folder, args = job
    t0, out = time.time(), Path(args.out)
    frame = lambda t: github(Image.open(folder / f'{t:.4f}.png'), theme, p.accent)
    name = out / f'{p.name}-{theme}'
    frame(p.still).save(f'{name}.webp', quality=88, method=6, alpha_quality=95)
    note = f'{p.name:24s} {theme:5s} still {os.path.getsize(f"{name}.webp") / 1024:4.0f} KB'
    times = [] if args.stills else p.clock()
    if not times: return note
    frames = [np.asarray(frame(t).convert('RGBa'), np.float32) for t in times]
    n = round(p.melt * p.fps)
    for i in range(n):                          # the end melts into the start
        k = (i + 1) / (n + 1)
        frames[i - n] = frames[i - n] * (1 - k) + frames[0] * k
    k = int(np.argmin(np.abs(np.array(times) - p.still)))       # it starts with the moment of the still
    frames = frames[k:] + frames[:k]
    pages, long = rests(frames)
    pages[0].save(f'{name}.avif', save_all=True, append_images=pages[1:], duration=[round(1000 * n / p.fps) for n in long], quality=p.quality, speed=args.speed, codec='aom', subsampling='4:4:4', max_threads=1)
    if p.steps:
        every = round(p.fps / p.steps)
        some, ticks = rests(frames[::every])
        Path(f'{name}.svg').write_text(stepping(some, ticks, every / p.fps, 80))
        note += f'  stepping {os.path.getsize(f"{name}.svg") / 1024:5.0f} KB, {len(some)} pictures'
    return note + f'  moving {os.path.getsize(f"{name}.avif") / 1024:5.0f} KB, {len(frames) / p.fps:4.1f} s, {len(pages)} of {len(frames)} frames  ({time.time() - t0:.0f} s)'


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('names', nargs='*', help='pictures to make (all of them if none is named)')
    a.add_argument('--stills', action='store_true', help='stills only')
    a.add_argument('--again', action='store_true', help='draw frames that are there already once more')
    a.add_argument('--jobs', type=int, default=3); a.add_argument('--nice', type=int, default=0); a.add_argument('--speed', type=int, default=4, help='of the encoder: 0 is slow and small, 10 is fast')
    a.add_argument('--themes', default='dark,light'); a.add_argument('--out', default=str(HERE / 'pictures')); a.add_argument('--frames', default=str(HERE / 'frames')); a.add_argument('--tmp')
    a.add_argument('--site', default=os.environ.get('SITE', str(HERE / 'site'))); a.add_argument('--bench', default='http://127.0.0.1:5199/bench/'); a.add_argument('--chrome', default=os.environ.get('CHROME', '/usr/bin/google-chrome'))
    args = a.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    todo, ready = [], []
    for p in PICTURES:
        if args.names and p.name not in args.names: continue
        for theme in args.themes.split(','):
            key = hashlib.sha1(json.dumps([p.rig, p.size, p.width, OVER]).encode()).hexdigest()[:8]
            folder = Path(args.frames) / f'{p.name}-{theme}-{key}'
            if args.again: shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True, exist_ok=True)
            want = sorted({p.still, *([] if args.stills else p.clock())})      # a machine's clock only runs forward
            miss = [t for t in want if not (folder / f'{t:.4f}.png').exists()]
            size = 130                          # long loops are drawn in parts, side by side
            todo += [(p, theme, miss[i:i + size], folder, args) for i in range(0, len(miss), size)]
            ready.append((p, theme, folder, args))
    with ProcessPoolExecutor(args.jobs) as pool:
        list(pool.map(draw, todo))
        for line in pool.map(encode, ready): print(line, flush=True)
