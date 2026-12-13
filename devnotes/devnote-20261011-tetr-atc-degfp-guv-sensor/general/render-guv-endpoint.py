#!/usr/bin/env python3
"""Render a static endpoint montage of encapsulated GUVs for Figure 3,
replacing the full interactive plate viewer (moved to ../viewers.md).

Scope and choices made in response to review feedback on the interactive
Figure 3 (devnote review, 2026-12-13), not chosen freely:

1. Rows/columns. The full plate has 12 condition/[aTc] combinations (No
   DNA, Unrepressed, 1000 nM TetR, each at 0/0.25/0.5/1 uM aTc) x 4 well
   columns (2 gel + 2 solution duplicate) x 5 timepoints. The gel columns
   are dropped (reviewer: "not interpretable for expression", already
   stated in main.md). The No DNA rows are dropped too (reviewer: keep
   only Unrepressed and 1000 nM TetR), since No DNA stays flat/dark at
   every dose and is already described in the main text. The time
   dimension is dropped as well: the dose response over time is already
   shown as line plots in Figures 4-5, so this figure shows only the last
   timepoint (the most-developed endpoint), one panel per condition/dose.
   That leaves a 2 (condition) x 4 ([aTc] dose) grid, 8 panels.

2. Replicate. Each condition/dose had 2 duplicate solution wells (column 5
   and column 6). One representative well per combination was picked by
   eye from a contact sheet of both replicates at the last timepoint,
   preferring the well with fewer saturated pixels and no stray
   out-of-focus blob:

       row  condition          [aTc]  col5 sat  col6 sat  picked
       G    Unrepressed        0      0.051     0.035     6
       H    Unrepressed        0.25   0.053     0.036     6
       I    Unrepressed        0.5    0.035     0.055     5
       J    Unrepressed        1      0.050     0.065     5
       K    1000 nM TetR       0      0.007     0.009     5
       L    1000 nM TetR       0.25   0.010     0.007     6
       M    1000 nM TetR       0.5    0.011     0.009     6
       N    1000 nM TetR       1      0.010     0.011     5

   ("sat" = fraction of membrane-channel pixels above 60000/65535 in a
   center 1/3-linear-fraction crop at the last timepoint.)

3. Contrast. One fixed window per channel, shared by every panel
   (reviewer: "the contrast window should be fixed throughout"), rather
   than the per-row percentile stretch other devnotes in this repo use.
   The window is the 1st-99.5th percentile of the pixels actually
   rendered (all 8 panels, at the crop below), computed once in `main()`
   and printed, then reused for every panel. This means brightness is
   directly comparable panel to panel, at the cost of the dimmer,
   lower-[aTc] panels looking darker than they would under their own
   per-panel stretch.

4. Crop. 1/6 of the well's linear extent (1/36 of its area) at the s1
   multiscale level (0.376 um/px), half the linear fraction the other FOV
   scripts in this repo use (1/3). At the repo's usual 1/3 crop these
   solution-phase GUVs render as scattered sub-pixel speckle rather than
   distinguishable vesicles, because they are small relative to that field
   of view; the reviewer asked to zoom in tighter so individual vesicles
   are easier to see, at the cost of departing from that convention.

Writes one PNG per panel to figures/endpoint-<well>.png and the full montage
to figures/fig3-guv-endpoint.png. Run from the DevNote directory:

    python3 general/render-guv-timeseries.py

Requires: zarr>=3, numpy, pillow.
"""
import json

import numpy as np
import zarr
from PIL import Image, ImageDraw, ImageFont

STORE = (
    'https://data.nucleus.engineering/microscopy/nucleus-bnext-01/'
    'deGFP-GUV-PegNB-Soln_2026-09-28_17-44-06.899443.zarr'
)

# grid: 2 condition rows x 4 [aTc] dose columns
CONDITIONS = ['Unrepressed', '1000 nM TetR']
DOSES = ['0 uM aTc', '0.25 uM aTc', '0.5 uM aTc', '1 uM aTc']

# (condition, dose) -> (plate row, picked well column)
WELLS = {
    ('Unrepressed', '0 uM aTc'): ('G', '6'),
    ('Unrepressed', '0.25 uM aTc'): ('H', '6'),
    ('Unrepressed', '0.5 uM aTc'): ('I', '5'),
    ('Unrepressed', '1 uM aTc'): ('J', '5'),
    ('1000 nM TetR', '0 uM aTc'): ('K', '5'),
    ('1000 nM TetR', '0.25 uM aTc'): ('L', '6'),
    ('1000 nM TetR', '0.5 uM aTc'): ('M', '6'),
    ('1000 nM TetR', '1 uM aTc'): ('N', '5'),
}

LAST_T = 4  # endpoint: last of 5 timepoints (indices 0-4)
LEVEL = 's1'
UM_PER_PX = 0.376
CROP_FRACTION = 1 / 6
WINDOW_PCT = (1.0, 99.5)
MEMBRANE_COLOR = np.array([1.0, 0.0, 1.0])  # magenta
GFP_COLOR = np.array([0.0, 1.0, 0.0])        # green
OUT_PX = 420
ROW_LABEL_PX = 170
COL_HEADER_PX = 40
GAP = 6
OUTDIR = 'figures'


def center_crop(frame, fraction):
    h, w = frame.shape
    ch, cw = round(h * fraction), round(w * fraction)
    y0, x0 = (h - ch) // 2, (w - cw) // 2
    return frame[y0:y0 + ch, x0:x0 + cw]


def font(px, scale=1.0):
    try:
        return ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', max(10, int(px * scale)))
    except OSError:
        return ImageFont.load_default()


def stretch(channel, lo, hi):
    return np.clip((channel.astype(np.float32) - lo) / max(hi - lo, 1), 0, 1)


def main():
    crops = {}
    for (condition, dose), (row, col) in WELLS.items():
        arr = zarr.open(f'{STORE}/{row}/{col}/0/{LEVEL}', mode='r')
        gfp = center_crop(np.asarray(arr[LAST_T, 0, 0]), CROP_FRACTION)
        mem = center_crop(np.asarray(arr[LAST_T, 1, 0]), CROP_FRACTION)
        crops[(condition, dose)] = (gfp, mem)
        print(f'  {row}{col} ({condition}, {dose}): crop {gfp.shape}, '
              f'gfp mean {gfp.mean():.0f}, mem mean {mem.mean():.0f}')

    gfp_pool = np.concatenate([g.ravel() for g, _ in crops.values()])
    mem_pool = np.concatenate([m.ravel() for _, m in crops.values()])
    gfp_lo, gfp_hi = (float(v) for v in np.percentile(gfp_pool, WINDOW_PCT))
    mem_lo, mem_hi = (float(v) for v in np.percentile(mem_pool, WINDOW_PCT))
    print(f'\nfixed GFP window: {gfp_lo:.0f} - {gfp_hi:.0f}')
    print(f'fixed membrane window: {mem_lo:.0f} - {mem_hi:.0f}')

    crop_px = next(iter(crops.values()))[0].shape[0]
    bar_um = min([5, 10, 20, 25, 50, 100], key=lambda v: abs(v - crop_px * UM_PER_PX / 5))
    bar_px = round(bar_um / UM_PER_PX * (OUT_PX / crop_px))

    panels = {}
    for (condition, dose), (row, col) in WELLS.items():
        gfp, mem = crops[(condition, dose)]
        rgb = np.zeros(gfp.shape + (3,), np.float32)
        rgb += stretch(gfp, gfp_lo, gfp_hi)[..., None] * GFP_COLOR
        rgb += stretch(mem, mem_lo, mem_hi)[..., None] * MEMBRANE_COLOR
        img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
        img = img.resize((OUT_PX, OUT_PX), Image.LANCZOS)

        draw = ImageDraw.Draw(img)
        margin = int(OUT_PX * 0.04)
        bar_h = max(3, int(OUT_PX * 0.012))
        draw.rectangle(
            [OUT_PX - margin - bar_px, OUT_PX - margin - bar_h,
             OUT_PX - margin, OUT_PX - margin], fill=(255, 255, 255))
        if dose == DOSES[0]:
            f = font(OUT_PX, 0.045)
            label = f'{bar_um} um'
            box = draw.textbbox((0, 0), label, font=f)
            draw.text((OUT_PX - margin - (box[2] - box[0]),
                       OUT_PX - margin - bar_h - (box[3] - box[1]) - int(OUT_PX * 0.015)),
                      label, fill=(255, 255, 255), font=f)

        panels[(condition, dose)] = img
        out_path = f'{OUTDIR}/endpoint-{row.lower()}{col}.png'
        img.save(out_path)

    # stitch into one grid: row-label column on the left, dose headers on top
    n_rows, n_cols = len(CONDITIONS), len(DOSES)
    width = ROW_LABEL_PX + n_cols * OUT_PX + (n_cols - 1) * GAP
    height = COL_HEADER_PX + n_rows * OUT_PX + (n_rows - 1) * GAP
    sheet = Image.new('RGB', (width, height), (12, 12, 12))
    draw = ImageDraw.Draw(sheet)
    header_font = font(COL_HEADER_PX, 0.55)
    label_font = font(OUT_PX, 0.06)

    for c, dose in enumerate(DOSES):
        x = ROW_LABEL_PX + c * (OUT_PX + GAP)
        box = draw.textbbox((0, 0), dose, font=header_font)
        draw.text((x + (OUT_PX - (box[2] - box[0])) / 2, 8),
                  dose, fill=(255, 255, 255), font=header_font)

    for r, condition in enumerate(CONDITIONS):
        y = COL_HEADER_PX + r * (OUT_PX + GAP)
        draw.text((10, y + OUT_PX / 2 - 12), condition, fill=(255, 255, 255), font=label_font)
        for c, dose in enumerate(DOSES):
            x = ROW_LABEL_PX + c * (OUT_PX + GAP)
            sheet.paste(panels[(condition, dose)], (x, y))

    out_path = f'{OUTDIR}/fig3-guv-endpoint.png'
    sheet.save(out_path)
    print(f'\n  -> {out_path} {sheet.size}')

    with open(f'{OUTDIR}/fig3-guv-endpoint-params.json', 'w') as handle:
        json.dump({
            'store': STORE,
            'level': LEVEL,
            'um_per_px': UM_PER_PX,
            'crop_fraction_linear': CROP_FRACTION,
            'window_pooled_percentiles': WINDOW_PCT,
            'gfp_window': [gfp_lo, gfp_hi],
            'membrane_window': [mem_lo, mem_hi],
            'bar_um': bar_um,
            'timepoint': LAST_T,
            'wells': {f'{cond} | {dose}': {'row': row, 'column': col}
                      for (cond, dose), (row, col) in WELLS.items()},
        }, handle, indent=1)


if __name__ == '__main__':
    main()
