---
layout: lesson
permalink: /en/soi-sbend-gds/
lesson_title: "What happens when you feed a tape-out GDSII layout directly into 3D FDTD?"
lesson_summary: "Author a 220 nm SOI silicon S-bend (Δy = 2.0 µm) in gdsfactory, import the exact GDSII polygons via gdstk into Meep 2D Slab-EIM, Meep 3D SOI, and JAX-based 3D fdtdx, and diagnose the PDK minimum bend-radius knee alongside three real-world GDSII-to-FDTD traps."
lesson_goals:
  - "Export a 5-layer GDSII testbench (soi_sbend.gds) with dedicated core, source, and port-monitor layers in gdsfactory and extrude gdstk polygons into Meep mp.Prism objects."
  - "Compare S21 insertion loss and S11 return loss across 2D Slab Effective-Index (n_slab = 2.8514), full 3D 220 nm SOI Meep 1.33.0, and independent 3D JAX fdtdx 0.6.2 simulations."
  - "Avoid the three most common GDS-to-FDTD pitfalls: KLayout $$$CONTEXT_INFO$$$ metadata top cells, 11 dB facet reflections from PML-truncated port pins, and 40 nm voxel sidewall staircasing."
lesson_prerequisites: "Chapter 04: guided modes & EigenModeSource · Chapter 05: waveguide bend loss · Chapter 27: mode decomposition"
date: 2026-12-29
title: "Meep Example 29 · 220 nm SOI S-Bend from GDSII — gdsfactory Layout to 2D EIM, 3D Meep, and fdtdx S-Parameters"
title_en: "Meep Example 29 · 220 nm SOI S-Bend from GDSII — gdsfactory Layout to 2D EIM, 3D Meep, and fdtdx S-Parameters"
lang: en
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "2D EIM 6-length sweep ~20 s · 3D 220 nm SOI single point ~45 s (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, gdstk, fdtdx, sbend, s-parameters]
image: /assets/meep/29/02_sparam_benchmark.en.png
excerpt: "Design a DRC-clean 220 nm SOI silicon S-bend (soi_sbend.gds) in gdsfactory, ingest its polygons via gdstk into Meep 1.33.0 (2D EIM & 3D SOI) and 3D JAX fdtdx 0.6.2, and benchmark S21/S11 across bend lengths and PML lead extensions."
---
<h2 id="observe">1. Observe: can your tape-out GDSII file be the single source of truth for FDTD?</h2>

In Chapters 04 and 05 we built waveguides directly inside the simulation script with `mp.Block` primitives and analytical arcs. On a real 220 nm silicon-on-insulator (SOI) chip, however, the **GDSII mask file (`.gds`)** sent to the foundry must be the single source of truth. Whenever hand-coded FDTD geometry drifts from the actual mask polygons, minimum-bend-radius violations or truncated port facets slip past verification.

The benchmark below takes cubic-Bezier silicon S-bends ($\Delta y = 2.0\text{ }\mu\text{m}$ lateral offset, $w = 500\text{ nm}$ width, $t_{\mathrm{Si}} = 220\text{ nm}$ thickness in $\mathrm{SiO}_2$) exported by `gdsfactory` as `.gds` files and runs the **exact same polygon vertices** through three solvers at $\lambda_0 = 1550\text{ nm}$: **Meep 2D Slab Effective-Index (EIM)**, **Meep 3D 220 nm SOI**, and **3D JAX `fdtdx 0.6.2`**.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" alt="220 nm SOI S-bend insertion loss versus transition length L across Meep 2D EIM, Meep 3D SOI, and 3D JAX fdtdx alongside C-band return loss for PML-extended versus port-truncated GDS leads" loading="eager"></a>
<figcaption>Verified GDSII round-trip data (Meep 1.33.0 and fdtdx 0.6.2). (a) Once transition length crosses the PDK minimum-radius knee (R_min = 3.5 µm at L ≈ 5.2 µm), insertion loss drops below 0.01 dB. (b) Truncating GDS silicon leads at the port pins before PML collapses return loss from 37–60 dB down to 11 dB.</figcaption>
</figure>

At a tight transition length of $L = 2.0\text{ }\mu\text{m}$ ($R_{\min} = 0.65\text{ }\mu\text{m}$, violating DRC), curvature mismatch radiates guided power into the oxide cladding, producing **1.469 dB** insertion loss in 3D Meep (**1.645 dB** in 3D `fdtdx`, **2.213 dB** in 2D EIM). At the canonical DRC-clean layout **$L = 8.0\text{ }\mu\text{m}$** ($R_{\min} = 6.67\text{ }\mu\text{m} \ge 3.5\text{ }\mu\text{m}$), modal insertion loss drops to **0.0060 dB** in 2D EIM and **0.0012 dB** in subpixel-smoothed 3D Meep.

<h2 id="predict">2. Predict: how does 2D Slab-EIM bias tight-bend radiation loss?</h2>

<fieldset class="prediction">
<legend>In a sharply curved S-bend (L = 2 µm), how will a 2D Slab Effective-Index (EIM) run compare against full 3D 220 nm SOI FDTD?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="overestimate"> 2D EIM lowers lateral core-cladding index contrast (3.48 → 2.8514), so it over-predicts tight-bend radiation loss compared with 3D SOI.</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="identical"> Because the vertical slab effective index is exact, 2D EIM and 3D SOI agree within 0.01 dB at every bend radius.</label>
</fieldset>

A 220 nm silicon slab embedded in $\mathrm{SiO}_2$ ($n = 1.44$) supports a fundamental vertical $\mathrm{TE}_0$ slab mode with $n_{\mathrm{slab}} = 2.8514$ at $\lambda_0 = 1550\text{ nm}$. Replacing the 3D silicon core index ($3.48$) by $n_{\mathrm{slab}} = 2.8514$ in a 2D simulation reduces the lateral sidewall index step $\Delta n$, weakening confinement around sub-micron bends. Once $R_{\min} \ge 4\text{ }\mu\text{m}$ ($L \ge 6\text{ }\mu\text{m}$), both 2D EIM and 3D SOI converge below $0.01\text{ dB}$, making 2D EIM a fast, conservative screening tool for parameter sweeps.

<h2 id="understand">3. Understand: the 5-layer GDSII testbench and modal S-parameters</h2>

{% include chapter-illustration.html %}

To eliminate coordinate drift between layout and simulation, [`soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) stores **both the silicon polygon and the FDTD source/monitor planes** on dedicated GDSII layers:

| GDS layer `(layer, datatype)` | Role | Physical dimensions (`L = 8.0 µm` cell) | Imported FDTD object |
|---|---|---|---|
| `(1, 0)` | 220 nm Si waveguide core | Width $0.50\text{ }\mu\text{m}$, $x = -7.6 \to +7.6\text{ }\mu\text{m}$ (penetrates PML) | `mp.Prism(..., height=0.22)` / `fdtdx.ExtrudedPolygon` |
| `(10, 0)` | FDTD cell boundary | $14.0 \times 7.0\text{ }\mu\text{m}^2$ (contains $1.0\text{ }\mu\text{m}$ PML inside) | `cell_size` bounding box |
| `(15, 0)` | `EigenModeSource` plane | $x = -5.55\text{ }\mu\text{m}$, span $2.5\text{ }\mu\text{m}$ | Fundamental $\mathrm{TE}_0$ launch (`ODD_Y + EVEN_Z`) |
| `(11, 0)` | Port 1 reflection/ref plane | $x = -5.05\text{ }\mu\text{m}$, span $2.5\text{ }\mu\text{m}$ | Incident $a_1^+$ (reference) and backward $b_1^-$ |
| `(12, 0)` | Port 2 transmission plane | $x = +5.25\text{ }\mu\text{m}$, span $2.5\text{ }\mu\text{m}$ | Forward $\mathrm{TE}_0$ modal amplitude $b_2^+$ |

Projecting the DFT fields onto the fundamental $\mathrm{TE}_0$ eigenmode yields complex S-parameters free from unguided cladding light:

$$
S_{21}(\omega) = \frac{b_2^+(\omega)}{a_1^+(\omega)}, \qquad
S_{11}(\omega) = \frac{b_1^-(\omega)}{a_1^+(\omega)}, \qquad
\mathrm{IL}_{\mathrm{dB}} = -10\log_{10}|S_{21}|^2, \qquad
\mathrm{RL}_{\mathrm{dB}} = -10\log_{10}|S_{11}|^2.
$$

Why is eigenmode projection mandatory here? At $L = 2.0\text{ }\mu\text{m}$, **total Poynting flux** crossing the $2.5\text{ }\mu\text{m}$-wide Port 2 monitor is **$0.8488$**, whereas fundamental $\mathrm{TE}_0$ modal transmission **$|S_{21}|^2$ is only $0.6008$**! Nearly $25\%$ of the input power radiates out of the bend into the cladding and still intercepts the nearby output monitor plane without remaining guided in the output strip.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" alt="5-layer GDSII testbench schematic, 220 nm SOI cross-section mode effective indices, and 3D z=0 steady-state Re(Ey) DFT fields for radiating L = 2 µm versus guided L = 8 µm S-bends" loading="lazy"></a>
<figcaption>(a) 5-layer GDSII testbench with PML-penetrating silicon leads. (b) 220 nm SOI cross-section comparing 1D slab, 2D EIM, and 3D channel effective indices. (c, d) Steady-state 3D z = 0 mid-plane Re(Ey) at λ = 1.55 µm on a shared zero-centered RdBu scale.</figcaption>
</figure>

<h2 id="run">4. Run: generate the GDSII and cross-check in Meep & fdtdx</h2>

- **Downloads & Colab GPU Notebook:** [Canonical GDSII (`soi_sbend.gds`)]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [Meep 2D/3D Script (`soi_sbend_gds.py`)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [3D JAX `fdtdx` Script (`soi_sbend_fdtdx.py`)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [Colab GPU Notebook (`.ipynb`)]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [Verified Metrics (`result.json`)]({{ '/assets/meep/29/result.json' | relative_url }})

Run the full GDSII export, `sim.plot2D()` preflight gate, Meep 2D/3D sweeps, and 3D JAX `fdtdx 0.6.2` cross-verification from the repository root:

```bash
# 1) Export GDSII via gdsfactory + run Meep 1.33.0 preflight, 2D EIM sweep, and 3D 220 nm SOI verification
python code/soi_sbend_gds.py --mode all

# 2) Cross-check the exact same .gds files in 3D JAX fdtdx 0.6.2 (local CPU or Colab T4/A100 GPU)
python code/soi_sbend_fdtdx.py --spacing-nm 40 --lengths 2.0 4.0 8.0
```

When reading a `gdsfactory 9` `.gds` file with `gdstk` for Meep's `mp.Prism`, always filter out KLayout's `$$$CONTEXT_INFO$$$` metadata top cell and flatten hierarchy first:

```python
import gdstk
import meep as mp

def load_gds_layers(gds_path):
    lib = gdstk.read_gds(str(gds_path))
    # Avoid Trap 1: gdsfactory 9 / KLayout embeds a $$$CONTEXT_INFO$$$ metadata top cell!
    top = [c for c in lib.top_level() if not c.name.startswith("$$$")][0].copy()
    top.flatten()
    by_layer = {}
    for poly in top.polygons:
        by_layer.setdefault((poly.layer, poly.datatype), []).append(poly.points)
    return by_layer

layers = load_gds_layers("assets/gds/soi_sbend.gds")
si_mat = mp.Medium(index=3.48)
geometry = [
    mp.Prism(
        vertices=[mp.Vector3(float(x), float(y), 0.0) for x, y in pts],
        height=0.22,                  # Use mp.inf and n_slab = 2.8514 in 2D Slab-EIM
        axis=mp.Vector3(0, 0, 1),
        center=mp.Vector3(0, 0, 0),   # Sets extrusion z-center (NOT polygon xy centroid!)
        material=si_mat,
    )
    for pts in layers[(1, 0)]
]
```

<h2 id="interpret">5. Interpret: 2D EIM vs. 3D Meep vs. 3D fdtdx and three engineering traps</h2>

All three solvers evaluated the exact same `.gds` polygon files at $\lambda_0 = 1550\text{ nm}$ ($\Delta y = 2.0\text{ }\mu\text{m}$, $w = 500\text{ nm}$, $t_{\mathrm{Si}} = 220\text{ nm}$):

| Transition length $L$ ($\mu\text{m}$) | Min bend radius $R_{\min}$ ($\mu\text{m}$) | PDK DRC ($R_{\min} \ge 3.5\text{ }\mu\text{m}$) | Meep 2D EIM $|S_{21}|^2$ / IL (`res=32`) | Meep 3D SOI $|S_{21}|^2$ / IL (`res=24`) | `fdtdx` 3D JAX $|S_{21}|^2$ / IL ($\Delta x = 40\text{ nm}$) | Meep 2D / 3D Return Loss |
|---|---|---|---|---|---|---|
| `2.0` | `0.653` | Violation | `0.6008` (`2.213 dB`) | `0.7130` (`1.469 dB`) | `0.6847` (`1.645 dB`) | `53.5 dB` / `42.7 dB` |
| `3.0` | `1.305` | Violation | `0.8814` (`0.548 dB`) | — | — | `52.1 dB` / — |
| `4.0` | `2.087` | Violation | `0.9815` (`0.081 dB`) | `0.9914` (`0.038 dB`) | `0.9673` (`0.144 dB`) | `41.1 dB` / `32.5 dB` |
| `6.0` | `4.057` | **Pass** | `0.9975` (`0.011 dB`) | — | — | `46.9 dB` / — |
| **`8.0` (`soi_sbend.gds`)** | **`6.669`** | **Pass (Canonical)** | **`0.9986` (`0.0060 dB`)** | **`0.9997` (`0.0012 dB`)** | **`0.9681` (`0.1407 dB`)** | **`37.1 dB` / `41.6 dB`** |
| `12.0` | `13.976` | **Pass** | `0.9998` (`0.0011 dB`) | — | — | `59.5 dB` / — |

### Subpixel smoothing vs. binary voxelization (`0.0012 dB` vs. `0.1407 dB` at `40 nm` grids)

Notice two complementary lessons from cross-checking Meep 3D (`res = 24`, $\Delta x = 41.7\text{ nm}$) against `fdtdx` 3D ($\Delta x = 40\text{ nm}$):
1. **Radiation-dominated regime ($L = 2.0\text{ }\mu\text{m}$):** Both 3D vector solvers agree within **`0.175 dB`** (`1.469 dB` vs. `1.645 dB`) and confirm that 2D EIM (`2.213 dB`) over-predicts tight-bend radiation by $\sim 0.7\text{ dB}$.
2. **Ultra-low-loss regime ($L = 8.0\text{ }\mu\text{m}$):** An $x$-aligned straight reference waveguide in `fdtdx` achieves $|S_{21}|^2 = 0.99983$ ($0.0007\text{ dB}$), yet the curved S-bend measures `0.1407 dB` at $\Delta x = 40\text{ nm}$. Because `fdtdx.ExtrudedPolygon` assigns binary voxel permittivities on a Cartesian grid, shifting laterally by $\Delta y = 2.0\text{ }\mu\text{m}$ introduces 50 discrete $40\text{ nm}$ sidewall steps that scatter $\sim 3.1\%$ of guided power. Meep's anisotropic subpixel permittivity tensor smoothing (`eps_averaging=True`) suppresses sidewall staircasing at $\Delta x = 41.7\text{ nm}$ down to `0.0012 dB` (and 2D EIM converges across `res = 24 / 32 / 48` at `0.0045 / 0.0060 / 0.0050 dB`). When benchmarking $< 0.02\text{ dB}$ passive components in voxelized GPU FDTD (`fdtdx` on an A100), refine the grid to `--spacing-nm 20` or finer.

### Three practical GDSII-to-FDTD traps uncovered during verification

| Engineering trap | Observed symptom | Root cause & fix |
|---|---|---|
| **1. `$$$CONTEXT_INFO$$$` metadata top cell** | `gdstk.read_gds(f).top_level()[0]` contains zero polygons, simulating empty cladding | `gdsfactory 9` / KLayout stores PCell metadata in a second top-level cell named `$$$CONTEXT_INFO$$$`. Filter `[c for c in lib.top_level() if not c.name.startswith("$$$")][0]` and call `top.flatten()`. |
| **2. Truncating silicon leads at GDS port pins** | Return loss at $L = 8\text{ }\mu\text{m}$ collapses from `37.1 dB` to **`10.98 dB`** (~8% Fresnel reflection) with `-0.44 dB` to `+0.69 dB` Fabry–Pérot IL ripples | Stopping GDS polygons at the cell pins creates an abrupt silicon-to-oxide facet just inside PML. Always extend input/output straight leads all the way through the PML outer boundary. |
| **3. `fdtdx 0.6.2` + `tidy3d` scalar permeability crash** | `ValueError: A mode-solver material array must be 2D isotropic data or have shape (9, Nx, Ny)` during `apply_params` | `fdtdx 0.6.2` leaves non-magnetic `inv_permeabilities = 1.0` as a scalar, which newer `tidy3d` mode solvers reject. Broadcast `arrays.aset("inv_permeabilities", jnp.ones_like(arrays.inv_permittivities))` right after `init_sharded`. |

<h2 id="check">6. Check: what the GDSII benchmark establishes</h2>

<details markdown="1"><summary>1. Why can total transmitted flux read 85% while modal |S21|² is only 60% at L = 2 µm?</summary>

A $2.5\text{ }\mu\text{m}$-wide flux monitor placed just past a short bend intercepts unguided radiation escaping through the oxide cladding in addition to the guided core mode. Only `get_eigenmode_coefficients` isolates power remaining in the fundamental $\mathrm{TE}_0$ waveguide mode.

</details>

<details markdown="1"><summary>2. Why did the port-truncated GDS run show apparent negative insertion loss (-0.443 dB, |S21|² > 1) at certain wavelengths?</summary>

Passive waveguides never amplify light. The two-facet Fabry–Pérot cavity formed between the truncated input and output silicon ends modulates the input field phase relative to the straight reference run, producing artificial normalization ripples between `-0.443 dB` and `+0.692 dB`. Extending the leads through PML removes the cavity completely.

</details>

<details markdown="1"><summary>3. What transition length L is required to clear a 3.5 µm minimum bend-radius DRC rule for Δy = 2.0 µm?</summary>

For a cubic Bezier S-bend, $R_{\min}$ scales roughly as $L^2 / (3\sqrt{3}\,\Delta y)$, crossing $3.5\text{ }\mu\text{m}$ near $L \approx 5.2\text{ }\mu\text{m}$. In our sweep, $L = 6.0\text{ }\mu\text{m}$ ($R_{\min} = 4.06\text{ }\mu\text{m}$, IL `0.011 dB`) is the shortest DRC-clean point, and $L = 8.0\text{ }\mu\text{m}$ ($R_{\min} = 6.67\text{ }\mu\text{m}$, 3D IL `0.0012 dB`) provides generous fabrication margin.

</details>

<h2 id="reference">7. References and next steps</h2>

- **Prerequisites:** [04 · Straight waveguide & guided modes]({{ '/en/straight-waveguide/' | relative_url }}) · [05 · 90° waveguide bend & radius trade-off]({{ '/en/waveguide-bend-90/' | relative_url }}) · [27 · Mode decomposition & flux diagnostics]({{ '/en/mode-decomposition/' | relative_url }})
- **Documentation & upstream tools:** [Meep · GDSII Import tutorial](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · `coupler.py` GDS example](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/) · [gdstk repository](https://github.com/heitzmann/gdstk) · [fdtdx (JAX 3D FDTD)](https://github.com/ymahlau/fdtdx)
- **Reproducibility bundle:** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [`code/soi_sbend_gds.py`]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py`]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb`]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
