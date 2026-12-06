# Path B: scripted cut-out for an Affinity design

Use this when Claude produces the design itself (for example through an Affinity MCP server) and the image has to be prepared outside Affinity.

The quickest route is the bundled script:

```bash
pip install "rembg[cpu]" pymatting scipy pillow numpy
python scripts/cutout.py photo.jpg cutout.png --refine --preview
```

It writes `cutout.png` plus `cutout_on_white.png` and `cutout_on_black.png` for checking. Run `python scripts/cutout.py --help` for every option. The steps below explain what it does and what to fix by hand.

## Steps

1. **Get the source at full resolution.** For a photo inside a PDF, run `pdfimages -png file.pdf img`, then view the largest image to confirm it is the right photo.
2. **Crop to the subject first.** Leave margin around hands and hair. Crop out other people where possible.
3. **Remove the background with rembg.**
   - Use `isnet-general-use` with alpha matting. The model is about 180 MB.
   - `birefnet-portrait` is about 1 GB and can run out of memory on small machines. Avoid it unless you have the RAM.
   - Write output to a file and keep stdout quiet. The first run's download progress bar floods the output.
4. **Inspect the edges before using the cut-out.** Composite it on both a light and a dark background. Zoom into hands, fingers, hair and shoulders. Light backgrounds expose leftover ghosts that dark ones hide.
5. **Clean stray fragments with targeted alpha edits, never with a broad fade.**
   - Where another person or object touched the subject, threshold the alpha in that zone: below about 150 goes to 0, above goes to 255. Then apply a 0.8 px Gaussian blur so the edge stays soft.
   - A wide left or right feather clips real fingertips. People notice a cut-off hand. Keep the subject's hands complete.
   - A soft bottom fade, with alpha ramping to 0 over the last ~20% of the height, blends a waist-up crop into a poster (`--bottom-fade 0.2`).
   - Re-check with a zoomed crop.
6. **Upscale 2x with LANCZOS** if the source is small, so it holds up at poster size (`--upscale 2`).
7. **Get the file into Affinity.** Affinity's scripting may only read from and save to the Desktop (`Application.userDesktopPath`). If saving elsewhere returns `PERMISSION_DENIED`, save the PNG and the `.af` and `.png` exports to the Desktop, then move them to the project folder.
8. **Place it in Affinity (scripting API).**
   - Load it with `Bitmap.loadFromFile(path, RasterFormat.RGBA8)`, then `ImageNodeDefinition.create(RasterFormat.RGBA8)` with `.bitmap = bm`, then `AddChildNodesCommandBuilder.addImageNode`.
   - Scale and position it with `DocumentCommand.createTransform`, using translate × scale × translate(-box).
   - To swap in an improved cut-out later, add the new image with the same transform, then delete the old node. Find the old node by its spread box.
9. **Render the spread** and check the subject's edges against the actual poster background before saving.

## Better edge quality: matting refine and colour decontamination

This is the scripted equivalent of Affinity's Refine and Decontaminate Colours (`--refine` in the script). Use it whenever the edges show a halo or jaggies on either matte.

- Get a hard mask with `remove(img, session=isnet, only_mask=True)`.
- Build a trimap from it: erode about 6 px for sure-foreground, and dilate about 6 px for sure-background. The band in between is unknown.
- Run `pymatting.estimate_alpha_cf(img, trimap)` for the refined alpha. Then run `pymatting.estimate_foreground_ml(img, alpha)` for decontaminated colours.
- On large images (over about 1.5 MP), compute alpha at half resolution. Upscale the alpha bilinearly, then estimate the foreground at full resolution.
- Keep only the subject: `scipy.ndimage.label(alpha > 0.3)`, then keep the component that contains the subject (by default the largest; pass `--keep-point X,Y` on the face to choose it), dilated 3 px. This drops background people and table edges.
- When a background person is attached to the subject, for example two white sleeves touching, remove them with a hand-drawn polygon (PIL `ImageDraw`) blurred 1.2 px. Zoom in at 3x on both mattes to place the points.
- Cropping wider picks up more strays, but it avoids clipping the subject. Clean the strays up afterwards rather than cropping tight.
