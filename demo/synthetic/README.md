# Synthetic immune field

This 1,024 × 768 field contains 656 simulated cells. An algorithm generated all positions, shapes, labels, intensities and marker values. No specimen or patient data are present. These values and thresholds are for testing software.

## Try a CD3 gate

Open `story.html` in Mosaic Data with `cell.tif`, `nuclei.tif` and `cells.csv`. Use the **T cells** group. Use the default **ln(x)** cutoff of **−0.6931472** (CD3 intensity 0.5) with an inclusive comparison to create `CD3p`. The source CSV contains the original CD3 measurements only.

| Result | Count | Example |
| --- | ---: | --- |
| Positive, CD3 ≥ 0.5 | 164 | Cell 1 is exactly 0.5 and cell 4 is 1 |
| Negative, CD3 < 0.5 | 491 | Cell 2 is 0 |
| Missing | 1 | Cell 3 has a blank CD3 value |

Enter **−0.2876820724517809** for ln(CD3) (intensity 0.75) to get 116 positive cells. The first four cells are controls near the middle of the opening view. The other cells have simulated phenotype names.

## Explore the groups

With group linking enabled, switch between these views and compare the visible measurement columns. The **Epithelium** group hides CD3 and CD3p in the linked table. CD3 remains available in Gates and Scatter. Returning to **T cells** shows its table columns again.

| Group | Channels |
| --- | --- |
| T cells | DNA, CD3, CD8, FOXP3 |
| B cells | DNA, CD20, CD3, Ki67 |
| Myeloid | DNA, CD68, CD20, CD3 |
| Epithelium | DNA, PanCK, CD68, Ki67 |

Each channel uses the corresponding marker value as a simulated fluorescence amplitude between 0 and 1. The generator adds subcellular texture and optical blur. The CSV stores amplitudes before rendering. The missing CD3 control has no simulated CD3 signal.

Both 16-bit TIFFs use 0 for background and positive integers for `CellID`. Each nuclear region lies inside the cell with the same ID. The table reports the whole-cell area in pixels and zero-based centroids with X increasing rightward and Y downward. The story uses pixel units.

## Regenerate

From the project root, run `python tools/synthetic.py` with NumPy, SciPy, Pillow and tifffile installed. Seed 7301 fixes the sample. This replaces the four generated files in this folder. The reference build used NumPy 2.3.5, SciPy 1.17.0, Pillow 13.0.0 and tifffile 2026.12.12.
