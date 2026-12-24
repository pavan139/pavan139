"""GitHub's colors for the machines.

The machines are drawn in gray steel, red and brass, as on the site. Each pixel is a gray plus some red plus some brass, also
where two of them blend at an edge, so both amounts can be read off exactly. Then the gray moves to the one of GitHub's own
grays that is just as light, the red becomes GitHub's green (or stays red, in GitHub's shade) and the brass becomes its yellow.
"""
from functools import cache

import numpy as np
from PIL import Image, ImageFilter

GRAYS = {   # GitHub's neutral scale in each theme, https://primer.style/foundations/color
    'dark': '#010409 #0d1117 #151b23 #212830 #262c36 #2a313c #2f3742 #3d444d #656c76 #9198a1 #b7bdc8 #d1d7e0 #f0f6fc #ffffff',
    'light': '#010409 #1f2328 #25292e #393f46 #454c54 #59636e #818b98 #c8d1da #d1d9e0 #dae0e7 #e6eaef #eff2f5 #f6f8fa #ffffff',
}
PAGE = {'dark': (13, 17, 23), 'light': (255, 255, 255)}
BUTTON = {'dark': '#238636', 'light': '#1f883d'}    # its main button
GREEN = {'dark': '#2ea043', 'light': '#2da44e'}     # its contribution graph
RED = {'dark': '#da3633', 'light': '#cf222e'}
GOLD = {'dark': '#d29922', 'light': '#d4a72c'}
LIT_RED = {'dark': '#ac2610', 'light': '#e43920'}   # what the red and the brass of the machines look like in the light they stand in
LIT_GOLD = {'dark': '#b48d40', 'light': '#cfa44e'}

WEIGHT = np.array([.2126, .7152, .0722], np.float32)
linear = lambda c: np.where(c <= .04045, c / 12.92, ((np.maximum(c, 0) + .055) / 1.055) ** 2.4).astype(np.float32)
coded = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, .0031308) ** (1 / 2.4) - .055)
rgb = lambda h: linear(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255)
hue = lambda c: c - c @ WEIGHT                      # what makes a color differ from the gray of its lightness


@cache
def table(theme: str, accent: str, n: int = 65) -> np.ndarray:
    """The new color of every old one, on a grid."""
    axis = linear(np.linspace(0, 1, n, dtype=np.float32))
    old = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), -1)
    red, gold, to_red, to_gold = rgb(LIT_RED[theme]), rgb(LIT_GOLD[theme]), rgb(accent), rgb(GOLD[theme])
    light = old @ WEIGHT
    own = old - light[..., None]
    hr, hg = hue(red), hue(gold)
    r, g = np.moveaxis(own @ np.linalg.pinv(np.stack([hr, hg], 1)).T, -1, 0)
    only = lambda h: np.maximum(own @ h / (h @ h), 0)
    r, g = np.where(g < 0, only(hr), np.maximum(r, 0)), np.where(r < 0, only(hg), np.maximum(g, 0))      # no negative amounts
    strong = np.maximum(r / (light / (red @ WEIGHT) + 1e-6), g / (light / (gold @ WEIGHT) + 1e-6))
    sure = np.clip((strong - .05) / .15, 0, 1)                                      # the steel has a faint tint of its own
    r, g = r * sure, g * sure
    rest = own - r[..., None] * hr - g[..., None] * hg                              # any other color stays what it is
    rest *= np.clip((np.linalg.norm(rest, axis=-1) / np.maximum(light, .004) - .7) / .4, 0, 1)[..., None]
    r, g = np.minimum(r, light / (red @ WEIGHT)), np.minimum(g, light / (gold @ WEIGHT))                 # never more vivid than GitHub's own
    scale = np.stack([rgb(h) for h in GRAYS[theme].split()])
    gray = np.stack([np.interp(light, scale @ WEIGHT, scale[:, i]) for i in range(3)], -1)
    a, b = r * (red @ WEIGHT) / np.maximum(light, 1e-6), g * (gold @ WEIGHT) / np.maximum(light, 1e-6)  # how far it is red, or brass
    plain = np.clip(1 - a - b, 0, 1)[..., None]
    lift = 1 + (to_red @ WEIGHT / (red @ WEIGHT) - 1) * a + (to_gold @ WEIGHT / (gold @ WEIGHT) - 1) * b
    new = light[..., None] * lift[..., None] + (gray - light[..., None]) * plain + r[..., None] * hue(to_red) + g[..., None] * hue(to_gold) + rest
    return coded(np.clip(new, 0, 1)).astype(np.float32)


def github(im: Image.Image, theme: str, accent: str = 'green') -> Image.Image:
    a = np.asarray(im.convert('RGBA'))
    t = table(theme, {'green': GREEN, 'button': BUTTON, 'red': RED}[accent][theme])
    at = a[..., :3].reshape(-1, 3).astype(np.float32) * (len(t) - 1) / 255
    low = np.minimum(at.astype(np.int32), len(t) - 2); part = at - low
    out = np.zeros_like(at)
    for i in range(8):                              # between the eight points of the grid around it
        d = np.array([i >> 2 & 1, i >> 1 & 1, i & 1])
        out += t[tuple((low + d).T)] * np.prod(np.where(d, part, 1 - part), 1, keepdims=True)
    return Image.fromarray(np.concatenate([(out * 255 + .5).astype(np.uint8).reshape(a.shape[:2] + (3,)), a[..., 3:]], -1), 'RGBA')


def edged(im: Image.Image, theme: str, px: int = 3) -> Image.Image:
    """The picture with a soft edge in the color of its page, which cannot be seen there.

    In a narrow window GitHub can show the picture for the other theme (see README.md). Then the edge keeps white letters
    legible on a white page, and dark ones on a dark page.
    """
    solid = im.getchannel('A').point(lambda v: 255 * (v >= 200))        # the steel without its shadow
    wide = solid.filter(ImageFilter.MaxFilter(2 * px + 1)).filter(ImageFilter.GaussianBlur(.6 * px))
    under = Image.new('RGBA', im.size, PAGE[theme])
    under.putalpha(wide)
    return Image.alpha_composite(under, im)
