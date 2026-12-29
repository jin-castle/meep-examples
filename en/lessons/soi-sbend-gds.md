---
layout: lesson
permalink: /en/soi-sbend-gds/
lesson_title: "How long does a 220 nm SOI silicon S-bend need to be?"
lesson_summary: "See why every silicon photonics chip uses S-bends, how gdsfactory turns geometric parameters into a .gds chip mask, how to specify the simulation cleanly to an AI agent, and how changing bend length L controls 3D guided transmission."
lesson_goals:
  - "Explain where 220 nm SOI S-bends are used on a photonic chip and why bend length L trades footprint against radiation loss."
  - "Understand how gdsfactory generates a .gds mask from design parameters and what boundary conditions an AI agent prompt must include."
  - "Read the 3D 1500–1600 nm transmission results across L = 2–12 µm to pick a compact, foundry-safe S-bend length."
lesson_prerequisites: "Chapter 04: guided waveguide modes · Chapter 05: 90° waveguide bend loss"
date: 2026-12-29
title: "Meep Example 29 · 220 nm SOI S-Bend with gdsfactory — Why It Matters, Design Parameters, and 3D Results"
title_en: "Meep Example 29 · 220 nm SOI S-Bend with gdsfactory — Why It Matters, Design Parameters, and 3D Results"
lang: en
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "3D 220 nm SOI single length ~3 min (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, sbend]
image: /assets/meep/29/02_sparam_benchmark.en.png
excerpt: "Design a 220 nm SOI silicon S-bend in gdsfactory (.gds), load the mask polygons directly into 3D Meep FDTD, and see how horizontal length L controls bend radius and 1500–1600 nm guided transmission."
---
<h2 id="observe">1. Observe · Why every silicon photonics chip uses S-bends</h2>

On a silicon photonics chip, waveguides route infrared laser light the way copper traces route electricity. Most commercial foundries fabricate chips on a **220 nm silicon-on-insulator (SOI)** wafer: a `500 nm`-wide, `220 nm`-thick silicon wire (`n = 3.48`) encased in `SiO2` glass (`n = 1.44`) to carry `1550 nm` telecom light.

Whenever two components sit at different vertical positions on a chip, an **S-bend** shifts the waveguide sideways smoothly without sharp corners:
- Bringing two waveguides within `100–220 nm` inside a **directional coupler** and separating them afterward,
- Splitting one input into two widely spaced arms in a **Mach–Zehnder modulator** so metal electrodes fit cleanly without optical loss,
- Fanning tightly packed on-chip waveguides out to **`127 µm`-pitch optical fiber arrays**.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/00_sbend_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/00_sbend_applications.en.png' | relative_url }}" alt="Three gdsfactory 220 nm SOI photonic circuits highlighting S-bend transitions in orange: (a) directional coupler, (b) Mach-Zehnder modulator and switch, and (c) 4-channel chip-to-fiber array fan-out" loading="eager"></a>
<figcaption>Three real gdsfactory layouts (bend_s, mmi1x2, straight, taper) showing S-bend transitions highlighted in orange wherever waveguides change vertical spacing.</figcaption>
</figure>

The key design trade-off is **horizontal length `L`**: make `L` too short and light leaks out at the sharp turns; make `L` too long and hundreds of bends waste chip area.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.en.png' | relative_url }}" alt="3D 220 nm SOI S-bend guided mode transmission (%) versus horizontal length L from 2 to 12 um at 1550 nm, alongside broadband 1500 to 1600 nm transmission spectra" loading="eager"></a>
<figcaption>3D 220 nm SOI results simulated directly from gdsfactory .gds polygons (Meep 1.33.0, Δy = 2.0 µm offset). (a) Once L reaches 6 µm or more, the bend clears the 3.5 µm foundry minimum-radius rule and transmits over 99.8%. (b) At L = 8 µm, guided transmission stays flat above 99.9% across the entire 1500–1600 nm telecom band.</figcaption>
</figure>

Across a `2.0 µm` sideways shift, a short `L = 2.0 µm` bend curves as tightly as `0.65 µm` in radius and loses `28.7%` of the light into the glass (**71.3%** guided). Stretching the length to **`L = 8.0 µm`** widens the tightest radius to `6.67 µm` and delivers **99.97% (0.0012 dB loss)** cleanly into the output waveguide.

<h2 id="predict">2. Predict · If L = 4 µm already transmits 99.1%, why pick L = 6–8 µm?</h2>

<fieldset class="prediction">
<legend>At L = 4 µm, 3D guided transmission is already 99.1%. Why do chip designers still lengthen a 2 µm-offset S-bend to 6–8 µm before tape-out?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="drc"> At L = 4 µm, the tightest part of the S-curve has a 2.09 µm radius, which violates typical foundry minimum bend-radius rules (3.5–5 µm).</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="absorption"> Silicon absorbs 1550 nm light whenever L is shorter than 5 µm.</label>
</fieldset>

The first answer is right. Silicon is transparent at `1550 nm`, so loss here comes from radiation at tight curves rather than material absorption. Foundries enforce a **minimum bend-radius design rule (DRC, here `R_min ≥ 3.5 µm`)** for reliable etching and low polarization crosstalk. For a `2.0 µm` offset, `R_min` crosses `3.5 µm` at `L ≈ 5.2 µm`, making `L = 6–8 µm` the safe design window.

<h2 id="understand">3. Understand · What gdsfactory does and which parameters you control</h2>

{% include chapter-illustration.html %}

### What is `gdsfactory`?

Chip foundries do not etch Python formulas; they fabricate chips from **GDSII (`.gds`)** polygon mask files. **`gdsfactory`** is an open-source Python layout tool for photonics that generates foundry-ready `.gds` masks from a handful of geometric parameters (`length L`, `offset Δy`, `width w`), automatically computing the minimum bend radius and checking design rules.

Loading the `gdsfactory`-generated `.gds` file directly into 3D Meep FDTD ensures your simulation tests the exact polygon shape that will be etched on the wafer.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.en.png' | relative_url }}" alt="Top view of soi_sbend.gds showing parameters L and dy with PML border, 500 by 220 nm SOI cross-section, and 3D 1550 nm Re(Ey) fields at L = 2 um and L = 8 um" loading="lazy"></a>
<figcaption>(a) Top view of soi_sbend.gds showing tunable parameters L and Δy, with straight ends extending past the hatched 1.0 µm PML border. (b) Standard 500 × 220 nm SOI cross-section. (c, d) 3D z = 0 electric field Re(Ey) at 1550 nm.</figcaption>
</figure>

### Design parameters in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Horizontal bend length** | `L` | **`2, 3, 4, 6, 8, 12 µm` sweep** | Makes the curve gentler (`R_min` grows), cutting radiation loss at the cost of length. |
| **Sideways offset** | `Δy` | `2.0 µm` fixed | A larger offset at fixed `L` sharpens the curve and requires a longer `L`. |
| **Silicon core width × thickness** | `w × t` | `500 × 220 nm` in `SiO2` | Standard single-mode `220 nm` SOI cross-section for `1550 nm` `TE0` light. |
| **Minimum bend-radius rule** | `R_min` | `≥ 3.5 µm` foundry threshold | Computed automatically along the S-curve by `gdsfactory`. |

<h2 id="run">4. Run · How to prompt an AI agent for this simulation</h2>

In an AI-assisted workflow, you do not need to write boilerplate polygon-extrusion code by hand—you need to give your AI coding agent (Claude Code, Codex, Antigravity, Cursor) an unambiguous physical specification so it does not fall into boundary or measurement traps:

```text
Design a 220 nm SOI S-bend in gdsfactory (bend_s), export each layout to a .gds file, and import
those exact .gds polygons into 3D Meep FDTD to sweep horizontal length L = [2, 3, 4, 6, 8, 12] um.

- Waveguide stack: 500 nm wide x 220 nm thick silicon core (n = 3.48) buried in SiO2 glass (n = 1.44)
- S-bend geometry: fixed sideways offset dy = 2.0 um; record minimum bend radius R_min and 3.5 um DRC pass/fail
- Source & band: fundamental TE0 EigenModeSource across 1500-1600 nm (center 1550 nm)
- Two required simulation rules:
  1. Skip KLayout's empty $$$CONTEXT_INFO$$$ metadata cell when reading .gds polygons, and extend
     straight input/output waveguide leads completely through the 1.0 um PML absorbing border.
  2. Normalize against a straight reference waveguide of the same width and report guided TE0 mode
     transmission (get_eigenmode_coefficients) rather than raw total output flux.
```

### Why those last two rules in the prompt are essential

1. **Extending waveguides through PML:** If an AI agent stops the `.gds` silicon strip at the component ports before PML, that flat silicon-to-glass end face reflects **~11% of the light** (`9.6 dB` return loss) and drops apparent transmission to `~92%`.
2. **Measuring guided `TE0` mode power instead of raw flux:** Behind a short bend (`L = 2 µm`), leaked light flying through the glass cladding still crosses a nearby output monitor—making raw flux look `15–20%` higher than the light actually captured in the output waveguide.

<h2 id="interpret">5. Interpret · What happens as you change length L?</h2>

3D 220 nm SOI results (`500 × 220 nm` silicon in `SiO2`) across all six S-bend lengths (`Loss in dB = −10 log10 T`, where `0 dB` means `100%` transmission):

| Length `L` (`µm`) | Min bend radius `R_min` (`µm`) | Foundry rule (`≥ 3.5 µm`) | `1550 nm` Guided transmission | Insertion loss (dB) | `1500–1600 nm` C-band range |
|---|---|---|---|---|---|
| `2.0` | `0.65` | Fail | **`71.30%`** | `1.47 dB` | `69.9% – 72.7%` |
| `3.0` | `1.31` | Fail | **`93.85%`** | `0.28 dB` | `92.6% – 94.5%` |
| `4.0` | `2.09` | Fail | **`99.14%`** | `0.038 dB` | `99.0% – 99.3%` |
| `6.0` | `4.06` | **Pass** | **`99.82%`** | `0.008 dB` | `99.8% – 99.9%` |
| **`8.0` (`soi_sbend.gds`)** | **`6.67`** | **Pass (Recommended)** | **`99.97%`** | **`0.0012 dB`** | **`99.9% – 100.0%`** |
| `12.0` | `13.98` | **Pass** | **`99.84%`** | `0.007 dB` | `99.8% – 100.0%` |

### Three practical takeaways

1. **`L = 2–3 µm` (Too sharp):** Bend radii below `1.3 µm` cannot hold the `1550 nm` mode inside the silicon wire (`28.7%` radiates into the glass at `L = 2 µm`).
2. **`L = 4 µm` (Low loss, but fails foundry DRC):** Optical transmission reaches `99.1%`, yet its `2.09 µm` tightest radius still fails a `3.5 µm` foundry design rule.
3. **`L = 6–8 µm` (Sweet spot for chip layout):** Clears the `3.5 µm` foundry rule and delivers **`> 99.8%` (`< 0.01 dB` loss, `< 0.01%` back-reflection)** across the full `1500–1600 nm` telecom C-band. Stretching further to `12 µm` adds `50%` more length for no meaningful gain, so **`L = 8.0 µm`** (`soi_sbend.gds`) is a clean default.

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. If sideways offset Δy doubles from 2 µm to 4 µm, how must length L change to keep the same bend radius?</summary>

Length `L` must increase. Because an S-bend's minimum radius scales roughly as $R_{\min} \propto L^2 / \Delta y$, doubling $\Delta y$ requires multiplying $L$ by about $\sqrt{2} \approx 1.41$ to maintain the same minimum bend radius.

</details>

<details markdown="1"><summary>2. Why must you instruct an AI agent to extend .gds waveguides all the way through the PML border?</summary>

If the silicon polygon stops inside the simulation box before entering PML, that flat silicon-to-glass end face acts like a window and reflects `~11%` of the light back toward the input.

</details>

<h2 id="reference">7. Downloads · .gds layout, Python scripts, and Colab notebook</h2>

Download the generated `.gds` mask file, standalone scripts, or open the interactive GPU notebook directly:

- **Foundry-clean GDSII layout (`L = 8.0 µm, Δy = 2.0 µm`):** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }})
- **Google Colab GPU notebook (T4 / A100):** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [Download `Track6_01_SOI_SBend_GDS_FDTDX.ipynb`]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }})
- **Standalone Python scripts & saved JSON:** [`code/soi_sbend_gds.py` (Meep)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py` (3D JAX GPU)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
- **Further reading:** [Meep · GDSII Import](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/) · [04 · Straight waveguide]({{ '/en/straight-waveguide/' | relative_url }}) · [05 · 90° waveguide bend]({{ '/en/waveguide-bend-90/' | relative_url }})
