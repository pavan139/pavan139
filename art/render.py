"""Draws the pictures of the profile README.

    python3 render.py [name ...] [--stills] [--again]

Every picture is a machine from pavanmogili.com (or one of the few in rigs/, which use the same parts), drawn by the
site's own WebGL engine in a headless browser, once for GitHub's dark theme and once for the light one. Nothing is drawn
behind it, so the steel stands on the page itself and its shadow falls there too. Each picture becomes a still (.webp)
and, if it has a loop, a moving picture (.avif) in pictures/. See README.md for how to set up the site.
"""
import argparse, base64, hashlib, io, json, os, shutil, subprocess, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from PIL import Image

from colors import edged, github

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
    turns: str = ''                         # the one part that also moves in Safari, as an option of the machine that draws it alone
    fade: int | None = None                 # px at the border in which shadows run out (the 45th part of the width if not set)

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


def wide(name, rig, still, *loop, **kw):
    return Picture(name, f'page-machine&of={rig}&wide=1&left=5&up=5', (824, 604), 1692, still, list(loop), fade=17, **kw)


def machine(name, rig, still, *loop, **kw):
    return Picture(name, f'page-machine&of={rig}', (406, 456), 778, still, list(loop), **kw)


def key(name, text, width, more=''):
    return Picture(name, f'page-key&text={text}{more}', (width, 62), 2 * width, 1, accent='button')


PICTURES = [
    Picture('hero', 'hero', (846, 300), 1692, 1 / 60, [(1 / 60, 10 + 1 / 60, 1)], turns='only=drum&solids', fade=0),
    Picture('hero-narrow', 'hero', (308, 410), 616, 1 / 60, fade=0),     # for phones, which get stills
    key('key-email', 'Email', 108, '&red=1'),
    key('key-linkedin', 'LinkedIn', 128),
    key('key-site', 'pavanmogili.com', 190),
    wide('plandesk-wide', 'plandesk', 35, (1 + 1 / 60, 9, 5 / 3), (9, 27, 6), (27, 39.1, 5 / 3)),
    machine('plandesk', 'plandesk', 39),                                 # for phones and tablets, which get stills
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
    if not px: return a
    h, w = a.shape[:2]
    ramp = lambda n: np.minimum(1, np.minimum(np.arange(n) + .5, n - np.arange(n) - .5) / px)
    return a * (ramp(h)[:, None] * ramp(w)[None])[..., None]


def shrink(path: Path, width: int, px: int | None) -> Image.Image:
    """A frame at its final size. Colors are multiplied by their opacity meanwhile, so that no edge bleeds."""
    im = Image.open(path).convert('RGBa')
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    a = fade(np.asarray(im, np.float32), max(4, width // 45) if px is None else px)
    return Image.fromarray((a + .5).astype(np.uint8), 'RGBa').convert('RGBA')


def store(p: Picture, theme: str, frames: str) -> Path:
    """The folder of a picture's frames. Another machine, window or size gets another one."""
    key = json.dumps([p.rig, p.size, p.width, OVER])
    return Path(frames) / f'{p.name}-{theme}-{hashlib.sha1(key.encode()).hexdigest()[:8]}'


def draw(job) -> None:
    """Draws one part of a picture's frames and keeps them in frames/, at their final size."""
    p, theme, times, folder, args = job
    w, h = p.size
    query = f'rig={p.rig}&w={w}&h={h}&{THEMES[theme]}&q=high'
    with tempfile.TemporaryDirectory(dir=args.tmp) as d:
        subprocess.run(
            ['nice', '-n', str(args.nice), 'node', str(HERE / 'frames.mjs'), d, query,
             '--dpr', str(OVER * p.width / w), '--times', ','.join(map(str, times))],
            env={**os.environ, 'SITE': args.site, 'BENCH': args.bench, 'CHROME': args.chrome}, check=True)
        for i, t in enumerate(times):
            part = folder / f'{t:.4f}-{os.getpid()}.part'       # it gets its name once it is whole
            shrink(Path(d) / f'{i:04d}.png', p.width, p.fade).save(part, 'PNG', compress_level=1)
            part.replace(folder / f'{t:.4f}.png')


def turning(times: list[float], frame, shape, still: str) -> str:
    """The still with one part that moves, as an SVG for Safari, which draws the see-through parts of a moving AVIF black.

    The part is cut out of the frames along its outline (`shape` gives its opacity). Its pictures hang in two strips under
    a small window: sharp ones for where it stands, and ones of half the size for where it moves. Each strip jumps from one
    picture to the next. Where the part looks as in the still, nothing covers it. If anything fails, the still is there.
    """
    solid = [np.asarray(shape(t).getchannel('A')) for t in times]
    seen = np.max(solid, 0)
    (top, bottom), (left, right) = [(i[0], i[-1] + 1) for i in (np.flatnonzero(seen.any(1)), np.flatnonzero(seen.any(0)))]
    h, w = [(n + 1) // 2 * 2 for n in (bottom - top, right - left)]
    def cut(i):
        a = np.zeros((h, w, 4), np.uint8)
        a[:bottom - top, :right - left] = np.asarray(frame(times[i]).crop((left, top, right, bottom)))
        a[:bottom - top, :right - left, 3] = solid[i][top:bottom, left:right]
        return Image.fromarray(a, 'RGBA')
    first = np.asarray(cut(0), int)
    turns = [0] + [i for i in range(1, len(times)) if (solid[i] != solid[i - 1]).any()] + [len(times)]
    strips = {'stands': (1, []), 'moves': (2, [])}                  # how much smaller, and its pictures
    jumps = {name: [(0, 0)] for name in strips}                     # from which frame on it shows which picture (0 is none)
    for i, end in zip(turns[1:], turns[2:]):
        picture = cut(i)
        now = None if np.abs(np.asarray(picture, int) - first)[..., :3].mean() < 1.5 else 'stands' if end - i > 3 else 'moves'
        for name, (small, pictures) in strips.items():
            if name == now: pictures.append(picture.convert('RGBa').resize((w // small, h // small), Image.BOX).convert('RGBA'))
            jumps[name].append((i, len(pictures) if name == now else 0))
    href = lambda b: 'data:image/webp;base64,' + base64.b64encode(b).decode()
    step, all_h, all_w, gap = times[1] - times[0], *seen.shape, 4   # the gap keeps a neighbor from showing at the edge of the window
    style = images = ''
    for name, (small, pictures) in strips.items():
        strip = Image.new('RGBA', (w // small, (h // small + gap) * (len(pictures) + 1)))
        for n, picture in enumerate(pictures, 1): strip.paste(picture, (0, n * (h // small + gap)))
        data = io.BytesIO(); strip.save(data, 'WEBP', quality=84, method=6, alpha_quality=90)
        keys = ''.join(f'{100 * i / len(times):.3f}%{{transform:translateY({-n * (h + gap * small)}px)}}' for i, n in jumps[name])
        style += f'@keyframes {name}{{{keys}}}.{name}{{animation:{name} {step * len(times):.3f}s step-end infinite}}'
        images += f'<image class="{name}" width="{w}" height="{strip.height * small}" href="{href(data.getvalue())}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {all_w} {all_h}" width="{all_w}" height="{all_h}">'
            f'<style>{style}@media(prefers-reduced-motion:reduce){{image{{animation:none!important}}}}</style>'
            f'<image width="{all_w}" height="{all_h}" href="{href(Path(still).read_bytes())}"/>'
            f'<svg x="{left}" y="{top}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{images}</svg></svg>')


def rests(frames: list[np.ndarray]) -> tuple[list[Image.Image], list[int]]:
    """The frames that differ from the one before, and for how many frames each one stands. It empties the list on the
    way, because two copies of a wide picture's frames would take 4 GB."""
    pages, long, last = [], [], None
    frames.reverse()
    while frames:
        f = frames.pop()
        if pages and (np.maximum(f, last) - np.minimum(f, last)).max() < 5: long[-1] += 1; continue
        pages.append(Image.fromarray(f, 'RGBa').convert('RGBA')); long.append(1); last = f
    return pages, long


def encode(job) -> str:
    p, theme, folder, alone, args = job
    t0, out = time.time(), Path(args.out)
    frame = lambda t: edged(github(Image.open(folder / f'{t:.4f}.png'), theme, p.accent), theme)
    name = out / f'{p.name}-{theme}'
    frame(p.still).save(f'{name}.webp', quality=88, method=6, alpha_quality=95)
    note = f'{p.name:24s} {theme:5s} still {os.path.getsize(f"{name}.webp") / 1024:4.0f} KB'
    times = [] if args.stills else p.clock()
    if not times: return note
    frames = [np.asarray(frame(t).convert('RGBa')) for t in times]
    n = round(p.melt * p.fps)
    for i in range(n):                          # the end melts into the start
        k = (i + 1) / (n + 1)
        frames[i - n] = (frames[i - n] * (1 - k) + frames[0] * k + .5).astype(np.uint8)
    k = int(np.argmin(np.abs(np.array(times) - p.still)))       # it starts with the moment of the still
    frames = frames[k:] + frames[:k]
    pages, long = rests(frames)
    pages[0].save(
        f'{name}.part', 'AVIF', save_all=True, append_images=pages[1:], duration=[round(1000 * n / p.fps) for n in long],
        quality=p.quality, speed=args.speed, codec='aom', subsampling='4:4:4', max_threads=1)
    os.replace(f'{name}.part', f'{name}.avif')
    if p.turns:
        Path(f'{name}.svg').write_text(turning(times, frame, lambda t: Image.open(alone / f'{t:.4f}.png'), f'{name}.webp'))
        note += f'  Safari {os.path.getsize(f"{name}.svg") / 1024:5.0f} KB'
    note += f'  moving {os.path.getsize(f"{name}.avif") / 1024:5.0f} KB, {sum(long) / p.fps:4.1f} s'
    return note + f', {len(pages)} of {sum(long)} frames  ({time.time() - t0:.0f} s)'


def arguments() -> argparse.Namespace:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('names', nargs='*', help='pictures to make (all of them if none is named)')
    a.add_argument('--stills', action='store_true', help='stills only')
    a.add_argument('--again', action='store_true', help='draw all frames anew, after a change to a machine')
    a.add_argument('--themes', default='dark,light')
    a.add_argument('--jobs', type=int, default=3, help='how many run side by side')
    a.add_argument('--nice', type=int, default=0, help='up to 19, to let other programs go first')
    a.add_argument('--speed', type=int, default=4, help='of the encoder: 0 is slow and small, 10 is fast')
    a.add_argument('--out', default=str(HERE / 'pictures'), help='where the pictures go')
    a.add_argument('--frames', default=str(HERE / 'frames'), help='where the frames are kept')
    a.add_argument('--tmp', help='where Chrome puts its large frames for a moment')
    a.add_argument('--site', default=os.environ.get('SITE', str(HERE / 'site')), help='the site, set up as in README.md')
    a.add_argument('--bench', default='http://127.0.0.1:5199/bench/', help='its rig bench on the running server')
    a.add_argument('--chrome', default=os.environ.get('CHROME', '/usr/bin/google-chrome'))
    args = a.parse_args()
    args.site = str(Path(args.site).resolve())
    unknown = set(args.names) - {p.name for p in PICTURES}
    if unknown: a.error(f'no such picture: {", ".join(sorted(unknown))}')
    return args


if __name__ == '__main__':
    args = arguments()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    todo, ready = [], []

    def plan(p: Picture, theme: str, moments: list[float]) -> Path:
        """Puts the frames that are missing on the list. Returns the folder they go to."""
        folder = store(p, theme, args.frames)
        if args.again: shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)
        want = sorted({p.still, *moments})              # a machine's clock only runs forward
        miss = [t for t in want if not (folder / f'{t:.4f}.png').exists()]
        size = 130                                      # long loops are drawn in parts, side by side
        todo.extend((p, theme, miss[i:i + size], folder, args) for i in range(0, len(miss), size))
        return folder

    for p in PICTURES:
        if args.names and p.name not in args.names: continue
        moments = [] if args.stills else p.clock()
        alone = None
        if p.turns and moments:                         # the part that moves in Safari has one outline for both themes
            alone = plan(replace(p, name=f'{p.name}-part', rig=f'{p.rig}&{p.turns}'), 'dark', moments)
        ready += [(p, theme, plan(p, theme, moments), alone, args) for theme in args.themes.split(',')]
    with ProcessPoolExecutor(args.jobs) as pool:
        list(pool.map(draw, todo))
        for line in pool.map(encode, ready): print(line, flush=True)
