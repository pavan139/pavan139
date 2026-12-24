# How the pictures are made

The machines come from [pavanmogili.com](https://pavanmogili.com), where they run live in 3D. The site has its own WebGL 2 engine for steel, brass and light, without a 3D library. For the profile, the same engine draws them frame by frame in a headless browser with nothing behind them, so the steel stands on GitHub's page and its shadow falls there too.

| File | What it does |
| --- | --- |
| `render.py` | The list of pictures. Draws the frames, makes the loops, and writes `pictures/` |
| `frames.mjs` | Runs one machine in Chrome and saves the moments that are asked for |
| `colors.py` | Moves steel, red and brass to GitHub's own grays, green and yellow, for each theme |
| `rigs/` | The few machines made for this page: the name, the labs with their titles, and the keys |
| `site.patch` | Leaves out the page behind a machine, and writes the two amounts on the plates of the PlanDesk machine |

## Drawing them again

```bash
git clone https://github.com/pavan139/pavanmogili.com site
git -C site checkout acaa557
git -C site apply ../site.patch
cp rigs/* site/src/wall/rigs/
(cd site && npm ci && HMR=off npx vite --configLoader runner --port 5199 --strictPort) &

pip install numpy "pillow>=11.3"
python3 render.py --stills            # all stills
python3 render.py count-lineages      # one picture with its loop
```

These commands run in this folder. `CHROME` names the browser if it is not at `/usr/bin/google-chrome`.

## How GitHub shows them

Each picture is a `<picture>` with a dark and a light version.

- Chrome, Edge and Firefox get a moving AVIF with a transparent background.
- Safari draws the transparent parts of a moving AVIF black. It is also the only browser that accepts `image/heic`, so a source of that type gives it a file it draws well: a still, or for the name an SVG in which only the drum turns.
- Phones and visitors who ask for less motion get stills everywhere. In a narrow window on a computer only the name moves.
- When a visitor has fixed a theme, GitHub rewrites every media query that says `(prefers-color-scheme: dark)`. Written without the space, the query is left alone, so it can stand beside a width. The price is that these pictures follow the system's theme and not the visitor's choice. So every picture has a soft edge in the color of its own page: it cannot be seen there, and on the other page it outlines the letters.
