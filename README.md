# perfect-cutout-affinity

Created by Tuah ([@Xenobyb](https://github.com/Xenobyb)). The manual Affinity technique builds on [How to Get PERFECT Cutouts in Affinity (NEW Feature!)](https://www.youtube.com/watch?v=zEwqlimPL8g) by IAMRENSI.

![Before and after: a photo cut out with clean edges, checked on white and black](examples/before-after.png)

perfect-cutout-affinity is a Claude skill for cutting a subject out of a photo for Affinity, for posters, profile cut-outs and event graphics. Coloured halos come from the old background bleeding into the edges, so the skill never stops at a selection. It refines the edge, decontaminates the colours, checks the result on a white and a black matte, and keeps hands and hair complete.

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

## What it does

- **Path A, by hand.** Walks you through Affinity Photo 3 (or Affinity by Canva): Object Selection, Polygonal Lasso for straight edges, Refine, Decontaminate Colours, and an HSL fix for colour spill that decontamination cannot remove.
- **Path B, scripted.** Claude cuts the subject out with rembg, refines the edge with closed-form matting, decontaminates the colours with pymatting, removes stray fragments, and places the result in an Affinity design.
- **Path C, hidden limbs.** When a hand or arm is hidden in the source photo, it says so honestly. With your approval, it completes the limb with an AI image model, then cuts it out again and fixes the artefacts that model leaves behind.
- **Checklist.** No halo on white or black, complete hands and hair, no stray fragments, and an honest flag whenever part of a photo was AI-generated.

## Credits

- Manual Affinity technique (Path A) inspired by [How to Get PERFECT Cutouts in Affinity (NEW Feature!)](https://www.youtube.com/watch?v=zEwqlimPL8g) by IAMRENSI.
- Background removal: [rembg](https://github.com/danielgatis/rembg) (MIT).
- Matting and colour decontamination: [pymatting](https://github.com/pymatting/pymatting) (MIT).
- Scripted pipeline (Path B), the hidden-limb workflow (Path C) and the skill itself: Tuah.

## License

[CC BY 4.0](LICENSE). Use it, change it and share it, including commercially, as long as you credit Tuah and link back to this repository.
