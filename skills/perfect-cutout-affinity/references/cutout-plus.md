# Path B+: `cutout_plus.py`, scripted cut-out with an automatic QC sheet

`scripts/cutout_plus.py` builds on `scripts/cutout.py` (it imports it and does not change it). It adds a portrait model, a smarter edge, manual fix tools and a QC sheet that compares two models, so "nothing extra, nothing missing" can be checked instead of guessed.

Extra install: `pip install "rembg[cpu]" pymatting scipy pillow numpy scikit-image`. Optional: `cwebp` for sharper WebP (Pillow is used otherwise). Models download on first run (birefnet-portrait plus isnet-general-use, about 1.1 GB together).

For `--model vision` (macOS 14+ only, Apple's "Lift Subject" engine, finest hair) build the helper once: `swiftc -O scripts/vision_mask.swift -o scripts/vision_mask`.

## Command

```bash
python scripts/cutout_plus.py photo.jpg                                   # people, default birefnet-portrait
python scripts/cutout_plus.py photo.jpg --model vision                    # Apple Vision: finer hair, faster
python scripts/cutout_plus.py photo.jpg --model isnet-general-use --no-check   # products / objects
python scripts/cutout_plus.py photo.jpg --keep-point 320,140              # keep the part under the face
python scripts/cutout_plus.py photo.jpg --erase-poly "0,150 30,168 ... 0,362"  # remove an attached person (repeatable)
python scripts/cutout_plus.py photo.jpg --erase-rect 0,430,300,495        # remove a laptop / desk edge
python scripts/cutout_plus.py photo.jpg --refine-brush 247,93,10          # old background showing through a hair gap
```

Outputs in `<input folder>/cutout/`: `_cutout.png` (master), `.webp` (web, PSNR checked), `_on_white.png`, `_on_black.png`, `_QC.png`, `_QC.json`.

## Edge handling (why the edges look right)

- **Hybrid edge (default).** Soft matting only where there is texture (hair). Skin and clothes get a smooth, anti-aliased edge in the style of Photoshop Select and Mask: smooth the model mask, raise contrast, shift in slightly. This fixed two problems: the "bruised" cheek from a soft band on skin, and the jagged sleeve from blurring a binary mask. `--soft-all` brings back the old soft-everywhere edge.
- **Refine brush** `--refine-brush X,Y,R`. Inside the circle, pixels coloured like the old background become transparent with a soft matte. Use it for background seen through hair gaps (for example a bright spot of wall at the temple). It shows cyan on the QC sheet. Use small radii (8 to 14 px) and one brush per spot.
- **Dropped on purpose.** Automatic fringe and hair-gap repair was tested and removed from the defaults: it erased earrings and hair strands and still missed the spot. Biharmonic heal and clone fill left grey smudges. `--fix-fringe` is still there but marked experimental.

## Reading the QC sheet

- RED = possibly missing (second model says subject, cut-out dropped it).
- BLUE = possibly extra (cut-out kept it, second model says background).
- YELLOW outline = area removed by `--erase-poly` / `--erase-rect`. Check it did not cut into the subject's own shirt or arm.
- CYAN = refine-brush areas.
- The QC cannot see hair-gap spots or skin damage. Always do the zoom check below.

## Zoom check before calling it done (every cut-out)

1. Open `_on_white.png` and the cut-out on a dark brand colour (or the real background) at **4x zoom**.
2. Walk the whole edge: hair crown, temples, ears and earrings, shoulders, sleeves, hands.
3. Look for: background colour in hair gaps, a light or dark rim, jagged steps on smooth edges, blotchy or "damaged" skin near the edge, bits of other people or furniture.
4. Fix with `--refine-brush` (hair gaps) or `--erase-poly` (extra parts), then run again. Do not use automatic repair.
5. A small, heavily compressed source (around 500 px JPEG) gives blocky skin no matter what. Ask for the original photo before blaming the tool.

## Known limits

- Attached people or objects (shoulder touching, arm across) need a manual `--erase-poly`. Use a gridded zoom of the source to place the points.
- Models live in `~/.u2net` or `$U2NET_HOME` (rembg default).
