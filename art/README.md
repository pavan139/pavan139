# How the pictures are made

The machines come from [pavanmogili.com](https://pavanmogili.com), where they run live in 3D. The site has its own WebGL 2 engine for steel, brass and light, without a 3D library. For the profile, the same engine draws them frame by frame in a headless browser with nothing behind them, so the steel stands on GitHub's page and its shadow falls there too.

| File | What it does |
| --- | --- |
| `render.py` | The list of pictures. Draws the frames, makes the loops, and writes `pictures/` |
| `frames.mjs` | Runs one machine in Chrome and saves the moments that are asked for |
| `colors.py` | Moves steel, red and brass to GitHub's own grays, green and yellow, for each theme |
| `rigs/` | The few machines made for this page: the name, the labs with their titles, and the keys |
| `site.patch` | Leaves out the page behind a machine. On the PlanDesk machine it writes the two amounts on the plates, colors the right one, and at the end brings back the quoted line with the amount |

## Drawing them again

```bash
git clone https://github.com/pavan139/pavanmogili.com site
git -C site checkout acaa557
git -C site apply ../site.patch
cp rigs/* site/src/wall/rigs/
(cd site && npm ci)
pip install numpy "pillow>=11.3"

# the site, in the background (it must not read from the terminal, or the shell stops it)
(cd site && HMR=off npx vite --configLoader runner --port 5199 --strictPort </dev/null) &
until curl -so /dev/null http://127.0.0.1:5199/bench/; do sleep 1; done

python3 render.py --stills            # all stills
python3 render.py count-lineages      # one picture with its loop
kill %1                               # stops the site
```

These commands run in this folder and need Node 22, Python 3.10 or later, and Chrome. If Chrome is not at `/usr/bin/google-chrome`, put `CHROME=/path/to/chrome` before `python3`. Frames stay in `frames/` and are used again. After a change to a machine, run the `cp` line again and add `--again`.

## How GitHub shows them

Each picture is a `<picture>` with a dark and a light version.

- Chrome, Edge and Firefox get a moving AVIF with a transparent background.
- Safari draws the transparent parts of a moving AVIF black. It is also the only browser that accepts `image/heic`, so a source of that type gives it a file it draws well: a still, or for the name an SVG in which only the drum turns.
- Windows up to 543 px wide, such as a phone held upright, and visitors who ask for less motion get stills everywhere. Up to 1,011 px only the name moves.
- The addresses go straight to `raw.githubusercontent.com`. Relative ones would cost every picture a redirect.
- When a visitor has fixed a theme, GitHub rewrites every media query that says `(prefers-color-scheme: dark)`. Written without the space, the query is left alone, so it can stand beside a width. The price is that these pictures follow the system's theme and not the visitor's choice. So every picture has a soft edge in the color of its own page: it cannot be seen there, and on the other page it outlines the letters.
