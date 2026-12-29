---
layout: lesson
permalink: /en/soi-sbend-gds/
lesson_title: "How do you simulate a silicon S-bend directly from its GDSII layout?"
lesson_summary: "Draw a 220 nm silicon S-bend (.gds) in gdsfactory, import its polygons with gdstk into Meep (2D and 3D) and 3D GPU fdtdx, and measure how long the bend must be so light turns smoothly without leaking."
lesson_goals:
  - "Export a .gds file containing the silicon waveguide, source plane, and port monitors in gdsfactory, then load its polygons into Meep's mp.Prism."
  - "Compare guided transmission (%) and loss (dB) across bend lengths L = 2–12 µm in a fast 2D slab model and full 3D simulations."
  - "Avoid three common GDSII import mistakes: stopping waveguides before PML, reading KLayout's empty $$$CONTEXT_INFO$$$ cell, and coarse stair-step grids."
lesson_prerequisites: "Chapter 04: guided modes & EigenModeSource · Chapter 05: waveguide bend loss · Chapter 27: mode decomposition"
date: 2026-12-29
title: "Meep Example 29 · Silicon S-Bend from a GDSII Layout — gdsfactory to Meep 2D/3D and fdtdx"
title_en: "Meep Example 29 · Silicon S-Bend from a GDSII Layout — gdsfactory to Meep 2D/3D and fdtdx"
lang: en
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "2D 6-length sweep ~20 s · 3D single length ~45 s (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, gdstk, fdtdx, sbend]
image: /assets/meep/29/02_sparam_benchmark.en.png
excerpt: "Draw a 220 nm silicon S-bend (soi_sbend.gds) in gdsfactory, load its polygons directly into Meep 2D/3D and 3D fdtdx, and check bend loss alongside PML lead extension rules."
---
<h2 id="observe">1. Observe · How long does a silicon S-bend need to be?</h2>

An S-bend shifts a waveguide sideways on a chip to connect two ports at different heights. When designing a real silicon photonics chip, that shape is stored in a **GDSII mask file (`.gds`)** for fabrication. Loading the `.gds` polygons directly into FDTD lets you verify the exact shape that will be etched on the wafer.

The plots below load `.gds` S-bends (`500 nm` wide, `220 nm` thick silicon core shifting upward by `2.0 µm` inside `SiO2`) into **Meep** (fast 2D model and full 3D) and 3D GPU **`fdtdx`** at `1550 nm`.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" alt="1550 nm S-bend insertion loss versus length L from 2 to 12 um across 2D Meep, 3D Meep, and 3D fdtdx, alongside C-band return loss for PML-extended versus cut-off GDS waveguides" loading="eager"></a>
<figcaption>Results computed directly from imported .gds polygons (Meep 1.33.0 and fdtdx 0.6.2). (a) Once horizontal length L reaches 6 µm or more (minimum bend radius ≥ 3.5 µm), loss drops below 0.011 dB (over 99.75% transmission). (b) Stopping the waveguide before PML reflects ~8% of the light from the cut end, dropping return loss to 11 dB.</figcaption>
</figure>

When the transition is squeezed into `L = 2.0 µm` (minimum bend radius `0.65 µm`), the turn is too sharp and about `29%` of the guided power leaks into the glass cladding (**71.3%** transmission, or **1.47 dB** loss in 3D Meep). Stretching the bend to **`L = 8.0 µm`** (minimum radius `6.67 µm`) delivers **99.97%** (**0.0012 dB** loss in 3D Meep) into the fundamental mode of the output waveguide.

<h2 id="predict">2. Predict · How does a 2D effective-index run differ at tight bends?</h2>

<fieldset class="prediction">
<legend>If we flatten the 220 nm thickness into a 2D effective index, how will its loss at a tight bend (L = 2 µm) compare with full 3D?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="overestimate"> The 2D model uses a lower core index (2.8514 instead of 3.48), holding light less tightly around sharp corners and predicting higher loss than 3D.</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="identical"> Because the vertical slab index is matched, 2D and 3D predict nearly identical loss even at sub-micron bend radii.</label>
</fieldset>

The first choice is right. A `220 nm` silicon sheet in `SiO2` has a vertical `TE0` slab effective index of `2.8514`. Using `2.8514` instead of `3.48` reduces the index step against the side `SiO2` cladding (`1.44`), so light leaks out more easily around a sharp `L = 2 µm` curve (`60.1%` transmission in 2D vs. `71.3%` in 3D). Once the curve becomes gentle (`L ≥ 6 µm`), both 2D and 3D agree above `99.75%`, making 2D useful for quick sweeps before a final 3D check.

<h2 id="understand">3. Understand · Storing the waveguide and monitors in one .gds file</h2>

{% include chapter-illustration.html %}

To keep layout and FDTD coordinates aligned, [`soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) places the silicon core, source plane, and port monitors on dedicated GDSII layer numbers:

| GDS layer | Role | Size (`L = 8.0 µm` cell) | How FDTD uses it |
|---|---|---|---|
| `(1, 0)` | Silicon waveguide core | Width `0.50 µm`, thickness `0.22 µm`, `x = −7.6 → +7.6 µm` | Extruded via `mp.Prism` (extends all the way through PML) |
| `(10, 0)` | Simulation cell outline | `14.0 × 7.0 µm²` (with `1.0 µm` PML inside the walls) | Sets `cell_size` |
| `(15, 0)` | Input mode source | `x = −5.55 µm`, span `2.5 µm` | Launches the fundamental `TE0` mode toward `+x` |
| `(11, 0)` | Port 1 (input & reflection) | `x = −5.05 µm`, span `2.5 µm` | Records straight-reference input power and backward reflection |
| `(12, 0)` | Port 2 (output transmission) | `x = +5.25 µm`, span `2.5 µm` | Measures forward fundamental `TE0` mode power |

Photonic datasheets report guided transmission $T = |S_{21}|^2$ and reflection $R = |S_{11}|^2$ in decibels:

$$
\text{Insertion loss (dB)} = -10\log_{10} T, \qquad
\text{Return loss (dB)} = -10\log_{10} R.
$$

- **Insertion loss:** smaller is better (`0 dB` means `100%` gets through; `1.47 dB` means `71.3%` gets through).
- **Return loss:** larger is better (`40 dB` means only `0.01%` reflects back; `11 dB` means `8%` reflects back).

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" alt="Top view of soi_sbend.gds layers, 500 by 220 nm silicon-in-SiO2 cross-section, and steady-state 1550 nm 3D Re(Ey) fields at L = 2 um and L = 8 um" loading="lazy"></a>
<figcaption>(a) Top view of soi_sbend.gds with silicon leads extending through the hatched 1.0 µm PML. (b) 500 × 220 nm silicon core inside SiO2. (c, d) Continuous-wave 1550 nm electric field Re(Ey) on the z = 0 mid-plane of the 3D run.</figcaption>
</figure>

<h2 id="run">4. Run · Execute in Colab or locally in Python</h2>

- **Files & Colab GPU notebook:** [GDSII layout (`soi_sbend.gds`)]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [Meep 2D/3D script (`soi_sbend_gds.py`)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [3D `fdtdx` script (`soi_sbend_fdtdx.py`)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [Colab notebook (`.ipynb`)]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [Saved results (`result.json`)]({{ '/assets/meep/29/result.json' | relative_url }})

Run the full `.gds` generation, Meep 2D/3D sweeps, and 3D `fdtdx` check from the repository root:

```bash
# 1. Export .gds files and run Meep 1.33.0 layout check, 2D sweep, and 3D SOI verification
python code/soi_sbend_gds.py --mode all

# 2. Cross-check the same .gds files in 3D JAX fdtdx 0.6.2
python code/soi_sbend_fdtdx.py --spacing-nm 40 --lengths 2.0 4.0 8.0
```

Reading layer `(1, 0)` polygons from `.gds` into Meep's `mp.Prism` with `gdstk`:

```python
import gdstk
import meep as mp

def load_gds_layers(gds_path):
    lib = gdstk.read_gds(str(gds_path))
    # Skip KLayout's empty $$$CONTEXT_INFO$$$ metadata cell stored by gdsfactory 9.
    top = [c for c in lib.top_level() if not c.name.startswith("$$$")][0].copy()
    top.flatten()
    by_layer = {}
    for poly in top.polygons:
        by_layer.setdefault((poly.layer, poly.datatype), []).append(poly.points)
    return by_layer

layers = load_gds_layers("assets/gds/soi_sbend.gds")
geometry = [
    mp.Prism(
        vertices=[mp.Vector3(float(x), float(y), 0.0) for x, y in pts],
        height=0.22,                  # 220 nm silicon thickness (use mp.inf and index=2.8514 in 2D)
        axis=mp.Vector3(0, 0, 1),
        center=mp.Vector3(0, 0, 0),   # vertical center z = 0
        material=mp.Medium(index=3.48),
    )
    for pts in layers[(1, 0)]
]
```

<h2 id="interpret">5. Interpret · Transmission across lengths and three common mistakes</h2>

All three simulations below read the same `.gds` polygons at `1550 nm` (`Δy = 2.0 µm`, `500 × 220 nm` silicon core):

| Length `L` (`µm`) | Min radius (`µm`) | Radius `≥ 3.5 µm`? | Meep 2D (fast) | Meep 3D SOI | `fdtdx` 3D (`40 nm` grid) |
|---|---|---|---|---|---|
| `2.0` | `0.65` | No | `60.1%` (`2.21 dB`) | **`71.3%`** (`1.47 dB`) | **`68.5%`** (`1.65 dB`) |
| `3.0` | `1.31` | No | `88.1%` (`0.55 dB`) | — | — |
| `4.0` | `2.09` | No | `98.1%` (`0.081 dB`) | **`99.1%`** (`0.038 dB`) | `96.7%` (`0.144 dB`) |
| `6.0` | `4.06` | **Yes** | `99.75%` (`0.011 dB`) | — | — |
| **`8.0` (`soi_sbend.gds`)** | **`6.67`** | **Yes (default)** | **`99.86%`** (`0.006 dB`) | **`99.97%`** (`0.0012 dB`) | `96.81%` (`0.141 dB`) |
| `12.0` | `13.98` | **Yes** | `99.98%` (`0.001 dB`) | — | — |

### Three points to read from the numbers

1. **Why mode transmission (`60.1%`) is lower than total flux (`84.9%`) at `L = 2.0 µm`:** Light that escapes a tight bend into the glass still crosses the nearby `2.5 µm`-wide output monitor. A plain flux monitor counts that stray cladding light, whereas `get_eigenmode_coefficients` counts only light guided inside the output waveguide core.
2. **Why Meep 3D (`99.97%`) and `fdtdx` 3D (`96.81%`) differ slightly at `L = 8.0 µm`:** Both use ~`40 nm` grid cells and agree well where real bend radiation dominates (`71.3%` vs. `68.5%` at `L = 2.0 µm`). At `L = 8.0 µm`, radiation loss is nearly zero, so grid boundary handling becomes visible: Meep smooths curved walls inside each grid cell (`0.0012 dB`), whereas `fdtdx` fills `40 nm` cells as solid stair-steps along the sloped bend (`0.14 dB` scatter across 50 sideways grid steps). Use a finer `20 nm` grid on a GPU when checking losses below `0.02 dB` without subpixel smoothing.
3. **Common mistakes when importing `.gds` files into FDTD:**

| Mistake | What goes wrong | Fix |
|---|---|---|
| **Stopping the waveguide at the `.gds` port pins** (Figure 1b, orange curve) | Ending the silicon strip before PML creates a flat silicon-to-glass end face that reflects `~8%` of the light (`11 dB` return loss instead of `37–60 dB`) and causes standing-wave ripples. | Extend straight input and output waveguide leads all the way through the outer PML boundary. |
| **Reading `lib.top_level()[0]` blindly** | `gdsfactory 9` and KLayout add a top-level metadata cell named `$$$CONTEXT_INFO$$$` with zero polygons, leaving an empty simulation box. | Skip cell names starting with `"$$$"` and call `top.flatten()` first. |
| **Scalar permeability error in `fdtdx 0.6.2`** | Newer `tidy3d` mode solvers reject a single scalar `inv_permeabilities = 1.0` with a shape `ValueError`. | Broadcast it to match the permittivity array shape (included in our script and Colab notebook). |

<h2 id="check">6. Check · Test your reading of the results</h2>

<details markdown="1"><summary>1. If total output flux is 85% behind a short bend, does 85% of the light continue in the output waveguide?</summary>

No. At `L = 2 µm`, total flux across the `2.5 µm` output monitor is `84.9%`, while fundamental mode transmission is `60.1%` (2D). The difference is leaked cladding light crossing the monitor plane on its way out.

</details>

<details markdown="1"><summary>2. Why did the cut-off waveguide curve dip slightly below 0 dB loss at some wavelengths?</summary>

A passive silicon waveguide never amplifies light. Reflections between the two cut waveguide ends form standing waves that shift the input phase relative to the straight reference run. Extending the waveguide leads through PML removes those end reflections completely.

</details>

<details markdown="1"><summary>3. If a foundry requires a minimum bend radius of 3.5 µm, what length L is safe for a 2.0 µm offset?</summary>

Lengths up to `4 µm` bend tighter than `3.5 µm`. Starting at `L = 6 µm` (minimum radius `4.06 µm`, `99.75%` transmission), the S-bend clears the `3.5 µm` rule, and `L = 8 µm` (`6.67 µm` radius, `99.97%` in 3D) gives comfortable fabrication margin.

</details>

<h2 id="reference">7. References and next steps</h2>

- **Related lessons:** [04 · Straight waveguide & guided modes]({{ '/en/straight-waveguide/' | relative_url }}) · [05 · 90° waveguide bend & radius trade-off]({{ '/en/waveguide-bend-90/' | relative_url }}) · [27 · Mode decomposition & flux diagnostics]({{ '/en/mode-decomposition/' | relative_url }})
- **Documentation & tools:** [Meep · GDSII Import tutorial](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · `coupler.py` example](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/) · [gdstk repository](https://github.com/heitzmann/gdstk) · [fdtdx repository](https://github.com/ymahlau/fdtdx)
- **Lesson files:** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [`code/soi_sbend_gds.py`]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py`]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb`]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
