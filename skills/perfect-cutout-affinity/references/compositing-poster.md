# Path D: place the cut-out on a background and make a poster

Scripts: `scripts/place.py` (composite on any background) and `scripts/poster.py` (a 4:5 "Meet the speaker" poster with depth text). Make the cut-out first with Path B or B+. Extra install: `scikit-image`.

## First decide: brand graphic or real photo background?

These need opposite treatment. Getting this wrong is the most common reason a composite looks fake or skin looks ill.

| Background | Goal | Do | Do not |
|---|---|---|---|
| **Brand graphic** (flat colour, gradient, poster template) | The person pops off the design | Keep skin natural. Join the person to the design with **light**: backlight glow, halo, soft rim light, a gentle contrast and warmth "pop" on the person only, shared fine grain | Colour-match skin to the background. On navy it turns skin purple |
| **Real photo** (park, office, stage) | The person looks like they were there | Match tone and colour (LAB, partial), black point, light direction, light wrap, contact and ambient shadow, matched grain, one shared grade | Leave the subject "too clean" or lit from a different side |

`place.py` detects this itself from the colour spread of the background (under 0.09 = graphic, then it only whispers the colour match).

```bash
python scripts/place.py cutout.png background.jpg out.png --height .85 --x .5
# steps: edge,match,blacks,light,wrap,shadow,grain,unify  (--steps to pick, --strength to scale)
```

## Choosing a background (for brand posters)

- **B, depth text (built in):** big headline behind the person, the head overlaps the lower part of line 2. Reads as 3D, strongest for "Meet the speaker".
- **A, glow and ring:** navy with a spotlight glow and a thin red ring behind the head. Calm and formal.
- **C, mesh:** navy-to-red gradient, fine dots, red rim light. Energetic, use sparingly.
- Avoid busy photos behind text. Leave space under the person so they do not look like they float; crop at the chest or waist and let the body run off the bottom edge.

## Poster B command

```bash
python scripts/cutout_plus.py speaker.jpg            # make the cut-out first
python scripts/poster.py speaker/cutout/speaker_cutout.png poster.png \
  --line1 "MEET THE" --line2 "SPEAKER" --footer "Session 3  |  10 Dec 2026" \
  --bg "#1B1464" --accent "#CC2127"
# tuning: --height .66  --x .5  --overlap .30  --glow 1.0  --rim 1.0  --font <bold TTF>
```

Output: 1080x1350 (4:5) PNG and WebP plus a JSON report (contrast per line, how much the top was darkened, skin shift, PASS or CHECK).

## How the lighting is built (from pro speaker and movie posters)

Sources: Photoshopcafe rim-light tutorial, Clip Studio backlighting tips, PHLEARN compositing lessons.

1. Background: dark top, navy body, a soft blue backlight glow behind the head and shoulders.
2. Halo: a soft blurred copy of the silhouette, below the title only, so it never lowers text contrast.
3. Rim light: a warm, thin edge light, stronger at the top (light from behind and above). Blur it; a hard rim looks like a sticker outline.
4. Person grade: contrast about 1.06 and a touch of warmth. No colour match.
5. Shared fine grain over the whole frame (about 0.004) so the person and the design share one "film". More than that looks sandy.

## Built-in checks (read the JSON, do not skip)

- **WCAG AA:** title lines 3:1 or more (large text), footer 4.5:1 or more. Brand pairs often fail: red #CC2127 on navy #1B1464 is only **2.87:1**. The script darkens the top of the poster in steps until the accent passes. It never changes the brand colour.
- **Skin shift (CIE ΔE):** the average skin colour before and after. Over 6 gives a warning (skin drifting purple or grey). Good results are around 2 to 4.
- **Title room:** warns if the title sits closer than 50 px to the top. Lower `--height` or shorten the title.

## Final look check

- View at 100% and at phone size. The face must stay clear of the title.
- Skin looks like the original photo, not tinted by the background.
- Glow and rim are visible but soft; no outline around the person.
- Nothing floats: the body runs off the bottom edge or into the footer fade.
