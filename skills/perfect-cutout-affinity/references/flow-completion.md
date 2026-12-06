# Path C: completing a hidden hand, arm or shoulder

In the source photo, a hand or limb may be hidden behind another person or object. No cut-out can recover what isn't there. Report this honestly and give the options:

1. Remove the fragment.
2. Tidy the visible part. It will still look cut off.
3. Generate the missing part with AI.

For option 3, flag that this edits a real person's photo and that small text, such as on a lanyard or ID card, may change. Suggest the person in the photo approves it.

This guide uses Google Flow (`labs.google/fx/tools/flow`) with the Nano Banana image model. Another image-editing model works the same way; adapt the UI steps.

## Steps

1. **Prepare the input.** Use the best existing cut-out composited on pure white, saved as a high-quality JPEG. A clean white background gives the model less to invent.
2. **Open Flow** in the browser and sign in. Click **New project** and dismiss the intro cards.
3. **Set the generation options.** Choose Image mode and Nano Banana. Set an aspect ratio close to the source: 2:3 "Poster" for a portrait cut-out.
4. **Write a tightly scoped prompt.** Keep everything identical (face, hair, clothing, accessories, lighting, style) and change only the named part. Describe the part precisely: which hand, where it is, its pose and skin tone. Say to keep the pure white background and to add nothing else.
5. **Upload the image** with **+** in the prompt box. Confirm the thumbnail is attached before generating. Flow returns 2 results in about 30 seconds. (An AI agent driving the browser usually cannot open the system file picker, so the user uploads it.)
6. **Compare the results properly.** The result `img` URLs accept a size suffix: replacing it with `=s0` gives the full image (848×1264 for 2:3). Compare the hand region of each result side by side. Check finger count and shape, skin tone, and that the face and identity are unchanged.
7. **Download** the chosen result with **2K Upscaled** in its download menu (1696×2528).
8. **Cut it out again** with the Path B refine and decontamination steps, then apply the fixes below.

## Flow-specific fixes

- **The bottom fades to white.** If the input faded to white at the bottom, Flow keeps that fade, and segmentation punches holes in the lower body, such as an ID card or the lower jacket. Fix it:
  - Run `binary_fill_holes(alpha > 0.5)`, then `binary_closing` with a 41×41 kernel, then fill holes again.
  - Blur the result 3 px.
  - Below about 62% of the height, use `max(alpha, filled)`.
  - Then apply your own bottom fade.
- **The fringe gets baked in.** Flow reproduces any light halo that was in the input as solid pixels. Trim it:
  - Choke the alpha globally with `clip((a - 0.12) / 0.88)`.
  - In the hair zone only, take the min of the alpha and a grey erosion of about 17 px, blurred 2.5 px. Ramp this out below the hairline so the face edges stay intact.
- **The framing changes.** Flow re-frames to the chosen ratio, so don't reuse the old transform. Match the new cut-out to the old placement:
  - Search a scale k (about 0.5 to 0.8) that best matches the silhouette width profile over the head rows.
  - Align the head centre and the top of the hair.
  - New scale = old scale × k, and new offset = old offset + old scale × (dx, dy).
- **The new limb takes space.** A completed hand or arm reaches further. Re-check clearance against nearby text and divider lines. Shift the photo (and any ring or frame behind it), or shorten the lines, so nothing touches.
