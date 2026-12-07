# perfect-cutout-affinity

Created by Tuah ([@Xenobyb](https://github.com/Xenobyb)). The manual Affinity technique builds on [How to Get PERFECT Cutouts in Affinity (NEW Feature!)](https://www.youtube.com/watch?v=zEwqlimPL8g) by IAMRENSI.

![Original, without skill and with skill: the skill removes the light halo and blocky edges around the hair](examples/comparison-man.jpg)

perfect-cutout-affinity is a Claude skill for cutting a subject out of a photo for Affinity, for posters, profile cut-outs and event graphics. Coloured halos come from the old background bleeding into the edges, so the skill never stops at a selection. It refines the edge, decontaminates the colours, checks the result on a white and a black matte, and keeps hands and hair complete.

## Examples

Both cut-outs in each comparison were made in Affinity from the same photo. "Without skill" uses only Affinity's Polygonal Lasso and a plain delete, with no Refine and no decontamination. "With skill" follows this skill.

- [Man in pink shirt](examples/comparison-man.jpg): the light halo around the hair is gone, and the books behind the tablet are removed.
- [Woman in white shirt](examples/comparison-girl.jpg): flyaway hair against a bright background, the hardest case. The parts hidden by another person and by a laptop are cut honestly, not invented.

Image from [Magnific](https://www.magnific.com). Designed by Magnific.

## Install

**Claude.ai and the Claude app.** Download [`skills/perfect-cutout-affinity`](skills/perfect-cutout-affinity) as a zip, then upload it under Settings → Capabilities → Skills.

**Claude Code.** Install it as a plugin:

```bash
claude plugin marketplace add Xenobyb/perfect-cutout-affinity
claude plugin install perfect-cutout-affinity@Xenobyb
```

Or copy it into your skills folder by hand:

```bash
git clone https://github.com/Xenobyb/perfect-cutout-affinity
mkdir -p ~/.claude/skills && cp -r perfect-cutout-affinity/skills/perfect-cutout-affinity ~/.claude/skills/
```

**Scripted cut-outs (optional).** The bundled script needs Python 3.9+:

```bash
pip install "rembg[cpu]" pymatting scipy pillow numpy
```

The first run downloads the `isnet-general-use` model (about 180 MB).

## Use

Ask in your own words and Claude picks the skill up. Some examples:

```
Guide me to cut this product out in Affinity Photo without the yellow fringe
Cut the speaker out of this photo for our event poster
The hand is hidden behind someone else in this photo. Can we still use it?
```

Or run the script yourself:

```bash
python skills/perfect-cutout-affinity/scripts/cutout.py photo.jpg cutout.png --refine --preview
```

Add `--keep-point X,Y` on the subject's face to drop other people, `--bottom-fade 0.2` to blend a waist-up crop, and `--upscale 2` for poster size.

**Cut-out with QC, then a poster (optional, needs `scikit-image` too):**

```bash
python skills/perfect-cutout-affinity/scripts/cutout_plus.py photo.jpg --keep-point 320,140
python skills/perfect-cutout-affinity/scripts/poster.py photo/cutout/photo_cutout.png poster.png \
  --line1 "MEET THE" --line2 "SPEAKER" --bg "#1B1464" --accent "#CC2127"
```

`cutout_plus.py` writes a PNG, a WebP, white and black previews and a QC sheet (red = possibly missing, blue = possibly extra). `poster.py` checks WCAG contrast for every text line and the skin colour shift, and prints PASS or CHECK.

## What it does

- **Path A, by hand.** Walks you through Affinity Photo 3 (or Affinity by Canva): Object Selection, Polygonal Lasso for straight edges, Refine, Decontaminate Colours, and an HSL fix for colour spill that decontamination cannot remove.
- **Path B, scripted.** Claude cuts the subject out with rembg, refines the edge with closed-form matting, decontaminates the colours with pymatting, removes stray fragments, and places the result in an Affinity design.
- **Path B+, scripted with QC.** A portrait model (birefnet-portrait, or Apple Vision on macOS), a hybrid edge that stays soft on hair and smooth on skin and clothes, a refine brush for background showing through hair gaps, erase polygons for attached people or objects, and a QC sheet where a second model flags what may be missing or extra.
- **Path D, compositing and posters.** Places the cut-out on a photo background (tone match, light wrap, shadow, grain) or builds a 4:5 depth-text poster that keeps skin natural and joins the person to the design with backlight glow, halo and rim light, with WCAG contrast and skin-shift checks.
- **Path C, hidden limbs.** When a hand or arm is hidden in the source photo, it says so honestly. With your approval, it completes the limb with an AI image model, then cuts it out again and fixes the artefacts that model leaves behind.
- **Checklist.** No halo on white or black, complete hands and hair, no stray fragments, and an honest flag whenever part of a photo was AI-generated.

## Credits

- Manual Affinity technique (Path A) inspired by [How to Get PERFECT Cutouts in Affinity (NEW Feature!)](https://www.youtube.com/watch?v=zEwqlimPL8g) by IAMRENSI.
- Background removal: [rembg](https://github.com/danielgatis/rembg) (MIT).
- Example image from [Magnific](https://www.magnific.com). Designed by Magnific.
- Matting and colour decontamination: [pymatting](https://github.com/pymatting/pymatting) (MIT).
- Scripted pipeline (Path B), the hidden-limb workflow (Path C) and the skill itself: Tuah.
- Path B+ (QC, hybrid edge, refine brush) and Path D (compositing and poster): [@Amry499](https://github.com/Amry499).

## License

[MIT](LICENSE). Use it, change it and share it, including commercially. Keep the copyright notice in copies.
