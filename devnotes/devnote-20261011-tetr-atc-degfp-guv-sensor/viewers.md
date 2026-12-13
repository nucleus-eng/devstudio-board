# Interactive viewer

This is the full plate behind [Figure 3](./main.md), as a pannable, zoomable
viewer. It holds all 48 wells: 3 conditions x 4 aTc doses x 2 formats x 2
replicate wells, with 5 timepoints each.

Figure 3 shows one representative solution-phase well per condition and
dose. It omits the gel wells and the No DNA rows. Use this page to inspect
those wells, and every other well, directly.

:::{anywidget} ../../plugins/vizarr/vizarr-viewer.mjs
:class: w-full

{
    "source": "https://data.nucleus.engineering/microscopy/nucleus-bnext-01/deGFP-GUV-PegNB-Soln_2026-09-28_17-44-06.899443.zarr",
    "height": "600px",
    "menuOpen": true
}
:::
