---
name: perfect-cutout-affinity
description: Use when cutting a subject out of a photo for Affinity (posters, profile cut-outs), or guiding someone to remove a background in Affinity with clean edges and no colour fringing.
---

# Perfect cut-outs in Affinity

The goal is a clean subject with no coloured halo, ready to place on any background. Coloured fringes come from the old background bleeding into the subject's edges. Selection alone is never the whole job: always check the edges and decontaminate them.

Pick the path that fits the situation:

- **Path A** (below): the user works in Affinity by hand. Walk them through it.
- **Path B**: Claude prepares the cut-out itself with a script, then places it in Affinity. Read [references/scripted-pipeline.md](references/scripted-pipeline.md).
- **Path C**: part of the subject (a hand, arm or shoulder) is hidden in the source photo and has to be generated. Read [references/flow-completion.md](references/flow-completion.md).
- **Path B+**: as Path B, with a portrait model, a hybrid edge (soft on hair, smooth on skin and clothes), a refine brush for hair gaps and a two-model QC sheet. Read [references/cutout-plus.md](references/cutout-plus.md).
- **Path D**: place the cut-out on a background or build a poster. Read [references/compositing-poster.md](references/compositing-poster.md). On brand graphics keep skin natural and never colour-match it to the background.

## Path A: the user works in Affinity by hand (Affinity Photo 3 / Affinity by Canva)

Walk them through these steps in order.

1. **Select the subject.** Select the photo's own pixel layer first. A selection on the wrong layer does nothing. Use the Object Selection tool and drag a box over the subject. Add to the selection with click-and-adjust if it missed parts.
2. **Straight edges get the Polygonal Lasso.** If the automatic selection is messy along hard, straight edges (cans, boxes, frames), press L, switch to Polygonal, hold Shift to add to the selection, click point to point, and double-click to close the loop.
3. **Do not mask straight away.** A plain mask leaves a wonky, coloured edge, and it gets worse with soft edges turned off. Open **Refine** first.
4. **Refine the edge.** Let Affinity re-examine the border. Brush over the worst spots, such as hair, fingers and fuzzy edges. For a selection that is already crisp, lower the border width, or Refine will blur it.
5. **Check on a black matte and then a white matte.** Fringing that hides on one shows on the other.
6. **Turn on Decontaminate Colours.** This is new in version 3. It recolours edge pixels to match the subject, not the old background. For output, choose **New decontaminated layer** for a plain cut-out, or **New decontaminated layer with mask** to keep it editable.
7. **When decontamination fails,** for example when the background colour has reflected onto the subject itself (a yellow wall tinting a yellow can), cancel Refine and keep the crisp selection. Then:
   - Put the new background in place with a Fill Layer below the subject.
   - Add an **HSL adjustment** and clip it to the subject by dragging it onto the subject layer. Target only the contaminating hue, then shift it toward the new background and lower saturation and luminosity until the spill blends in.
   - The HSL also hits parts that should keep that colour, such as logos and labels. Paint on the HSL layer's mask to protect them: B for the brush, D for default black and white.
8. **Finish.** Place the subject on the final background and nudge colour so it sits naturally. Mist, cloud or rain brushes on a new pixel layer can add separation, but they are optional.

## Checklist before calling it done

- No coloured halo on a white or a black matte.
- Hands, fingers and hair are complete, not clipped.
- No fragments of other people or objects.
- Edges are soft but not blurry, and straight edges stay crisp.
- The colour spill on the subject is fixed, or deliberately left.
- Zoom-checked at 4x on a light and a dark background: no background showing through hair gaps, no jagged steps on smooth edges.
- No holes inside the body, especially where a white or faded area meets a bottom fade.
- If AI generated a part: finger count and shape look natural, the face and identity are unchanged, and the user knows the photo was AI-edited.
