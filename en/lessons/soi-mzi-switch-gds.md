---
layout: lesson
permalink: /en/soi-mzi-switch-gds/
lesson_title: "How does heating one arm of a 220 nm SOI Mach-Zehnder switch turn light ON and OFF?"
lesson_summary: "Combine two verified 1×2 MMI splitters, four DRC-clean S-bends, and a TiN thermo-optic phase heater into a complete 220 nm SOI Mach-Zehnder interferometer switch (.gds) in gdsfactory, and sweep 0–2π switching and C-band extinction in multi-core 3D Meep."
lesson_goals:
  - "Explain how 220 nm SOI Mach-Zehnder interferometers (MZIs) operate inside thermo-optic switches, asymmetric WDM interleavers, and programmable photonic meshes."
  - "Assemble a multi-layer .gds MZI circuit in gdsfactory (silicon layer (1,0), heated arm layer (1,1), TiN heater mask (47,0)) and prompt an AI agent for a 3D FDTD phase sweep."
  - "Read the 3D cos²(Δφ/2) switching curve across 0–2π, equivalent 120 µm TiN heater ΔT_π, and 1500–1600 nm wideband ON/OFF extinction ratio."
lesson_prerequisites: "Chapter 29: 220 nm SOI S-bend · Chapter 31: 220 nm SOI 1×2 MMI splitter"
date: 2026-12-31
title: "Meep Example 32 · 220 nm SOI Mach-Zehnder Interferometer (MZI) with gdsfactory: Thermo-Optic Phase Switch in GDSII"
title_en: "Meep Example 32 · 220 nm SOI Mach-Zehnder Interferometer (MZI) with gdsfactory: Thermo-Optic Phase Switch in GDSII"
lang: en
translation_key: soi-mzi-switch-gds
series: meep-examples
part: 32
level: intermediate
runtime: "Multi-core MPICH 3D 220 nm SOI phase sweep (Meep 1.33.0, 8-core dual cluster)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, mzi, optical-switch, thermo-optic]
image: /assets/meep/32/02_mzi_results.en.png
excerpt: "Assemble a 220 nm SOI thermo-optic Mach-Zehnder interferometer (MZI) switch (.gds) from verified 1×2 MMIs and S-bends in gdsfactory, and simulate its 0–2π switching curve and C-band extinction in 3D Meep."
---
<h2 id="observe">1. Observe · Turning passive splitters and a micro-heater into an active optical switch</h2>

Silicon has a strong **thermo-optic effect**: raising its temperature by `1 K` increases its refractive index at `1550 nm` by $\frac{dn_{\text{Si}}}{dT} \approx 1.86 \times 10^{-4}\text{ K}^{-1}$. If you divide an incoming beam `50:50` across two waveguide arms using Chapter 31's `1×2` MMI splitter, warm only the upper silicon arm with a thin titanium nitride (`TiN`) micro-heater until its wave lags by half a wavelength ($\Delta\phi = \pi$), and recombine both arms in a `2×1` MMI combiner, the two waves cancel out and switch the output OFF. This active circuit is a **Mach–Zehnder interferometer (MZI) switch**:

- **Thermo-optic switches and variable optical attenuators (VOAs):** tuning `TiN` heater current sweeps phase shift $\Delta\phi$ continuously from `0` (full transmission) to $\pi$ (deep blocking).
- **Asymmetric path-imbalance ($\Delta L > 0$) WDM filters:** making one arm physically longer by $\Delta L$ creates a passive periodic comb filter with free spectral range $\text{FSR} = \lambda^2 / (n_g\,\Delta L)$.
- **Programmable photonic meshes:** tiling dozens of `2×2` MZI cells into a multi-stage grid builds reconfigurable optical cross-connects and coherent matrix-multiplication cores.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/00_mzi_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/00_mzi_applications.en.png' | relative_url }}" alt="Three gdsfactory 220 nm SOI circuits highlighting Mach-Zehnder interferometers in orange: (a) thermo-optic MZI switch with TiN heater and pads, (b) asymmetric delay-line MZI wavelength filter, and (c) 4-channel programmable MZI mesh" loading="eager"></a>
<figcaption>Three real gdsfactory circuits (mmi1x2, mzi, coupler, bend_s) highlighting Mach–Zehnder interferometer cells in orange and TiN thermo-optic phase heaters and pads in gold.</figcaption>
</figure>

Wiring together Chapter 29's foundry-safe S-bends (`R_min = 5.44 µm ≥ 3.5 µm`) and Chapter 31's wideband `1×2` MMIs (`L_mmi = 5.5 µm`) raises two engineering questions: **how much upper-arm index shift (and heater temperature rise) switches the MZI completely OFF**, and **how high an ON/OFF extinction ratio does it hold across the `1500–1600 nm` telecom C-band?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/02_mzi_results.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/02_mzi_results.en.png' | relative_url }}" alt="Two-panel 3D 220 nm SOI MZI switch chart showing (a) 1550 nm guided output power (%) versus upper-arm phase shift Delta_phi / pi from 0 to 2.0 against cos^2(Delta_phi/2), and (b) wideband 1500 to 1600 nm C-band ON, quadrature, and OFF spectra" loading="eager"></a>
<figcaption>3D 220 nm SOI results simulated directly from soi_mzi_switch.gds (MPICH Meep 1.33.0, L_mmi = 5.5 µm, L_arm = 12 µm, R_min = 5.44 µm). (a) Output drops from 91.56% in the ON state (Δφ = 0) down to 0.92% at Δφ = π (+33.5 K on a 120 µm TiN heater), achieving 20.0 dB extinction ratio. (b) Across 1500–1600 nm, ON transmission stays flat at 86.1–93.0% while OFF leakage stays at or below 2.48%.</figcaption>
</figure>

In full 3D Meep FDTD, the unheated **ON state (`Δφ = 0`)** delivers **`91.56%`** guided power (`0.383 dB` total insertion loss across both MMIs and four S-bends), while the heated **OFF state (`Δφ = π`)** suppresses guided output to **`0.92%`** (**`20.0 dB` extinction ratio**).

<h2 id="predict">2. Predict · Where does the 92% optical power go when the MZI switches OFF (Δφ = π)?</h2>

<fieldset class="prediction">
<legend>Warming silicon shifts only its real refractive index (zero material absorption), so nearly 100% of the optical power still reaches the output 2×1 MMI combiner. If only 0.92% enters output waveguide o2 at Δφ = π, where does the rest of the light go?</legend>
<label><input type="radio" name="soi-mzi-gds-prediction" value="radiate"> Inside the output 2×1 MMI combiner, the two out-of-phase (+1, -1) beams interfere into an antisymmetric TE1 field with a node at y = 0, which has zero overlap with the symmetric TE0 output wire and radiates sideways into the SiO2 cladding.</label>
<label><input type="radio" name="soi-mzi-gds-prediction" value="reflect"> The output combiner reflects 100% of the light backward into the input laser port o1.</label>
</fieldset>

The first answer is right. In 3D FDTD, input return loss in the OFF state remains `13.6 dB` (`~4.4%` back-reflection, meaning over `94%` does not return to the laser). Instead, when the upper (`+1`) and lower (`-1`) arms arrive $\pi$ out of phase, their superposition across the `2.50 µm` combiner slab is strictly antisymmetric (`Ey = 0` along `y = 0`). Because the centered `500 nm` output waveguide supports only the even-symmetric `TE0` mode, symmetry forbids coupling into `o2`, and the antisymmetric lobes radiate out both sides of the output taper into the surrounding `SiO2` cladding.

<h2 id="understand">3. Understand · Multi-layer .gds assembly and thermo-optic π-phase scaling</h2>

{% include chapter-illustration.html %}

### Assembling `soi_mzi_switch.gds` from verified Track 6 building blocks

In `gdsfactory`, complex circuits are assembled by snapping verified sub-cells port-to-port (`connect`) across three GDSII layers:
1. **Unheated silicon layer `(1, 0)` (`n_Si = 3.48`):** Two identical wideband `1×2` MMIs from Chapter 31 (`W_mmi = 2.50 µm, L_mmi = 5.5 µm, 1.00 × 6.0 µm` tapers), four DRC-clean S-bends from Chapter 29 (`dx = 4.8 µm` to `y = ±1.45 µm`, **`R_min = 5.44 µm ≥ 3.5 µm`**), and the lower reference arm (`L_arm = 12 µm`).
2. **Heated silicon arm layer `(1, 1)` (`n_Si + Δn_Si`):** The upper `500 × 220 nm` phase-shifter core (`y = +1.45 µm, L_arm = 12 µm`), allowing Meep to assign `n = 3.48 + Δn_Si` directly to the heated polygon read from `.gds`.
3. **`TiN` micro-heater mask layer `(47, 0)`:** In foundry SOI stacks, the `TiN` resistive heater strip sits `1.0–1.5 µm` above the silicon core in upper `SiO2` cladding so metal absorption does not touch the guided `TE0` evanescent tail.

In a high-contrast `500 × 220 nm` SOI strip, strong electric-field confinement inside the high-index core yields a 3D modal thermo-optic sensitivity of $\frac{\partial n_{\text{eff}}}{\partial n_{\text{Si}}} = 1.0348$. Reaching a $\pi$ phase shift over arm length $L_{\text{arm}}$ requires:

$$\Delta\phi = \frac{2\pi}{\lambda_0}\left(\frac{\partial n_{\text{eff}}}{\partial n_{\text{Si}}}\,\Delta n_{\text{Si}}\right)L_{\text{arm}} = \pi \implies \Delta n_{\text{Si},\pi} = \frac{\lambda_0}{2\,L_{\text{arm}}\,(\partial n_{\text{eff}}/\partial n_{\text{Si}})} = 0.0624$$

To keep the 3D FDTD domain compact (`61.2 µm` long), we apply `Δn_Si,π = 0.0624` across `L_arm = 12 µm`. Because $\Delta\phi$ depends on the product $\Delta n_{\text{Si}} \cdot L_{\text{arm}}$, a standard commercial **`120 µm` foundry `TiN` heater** (`10×` longer) reaches the exact same $\pi$ phase shift at one-tenth the index change (`Δn_Si = 0.0062`), corresponding to **`ΔT_π = 33.5 K`**.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/01_mzi_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/01_mzi_layout_dft.en.png' | relative_url }}" alt="Four-panel figure showing (a) top view of multi-layer soi_mzi_switch.gds with 1x2 MMIs, heated upper arm, TiN heater mask, and 1.0 um PML, (b) reference vs heated SOI arm cross-section and 120 um heater Delta_T_pi, and (c, d) 3D 1550 nm Re(Ey) fields in the ON state (Delta_phi = 0) vs OFF state (Delta_phi = pi)" loading="lazy"></a>
<figcaption>(a) Top view of multi-layer soi_mzi_switch.gds (blue silicon, orange heated upper silicon core, gold TiN heater layer, 1.0 µm PML). (b) Reference vs. heated arm cross-section and 3D π-shift calibration. (c) ON-state 3D z = 0 Re(Ey) at Δφ = 0 (91.56% output) vs. (d) OFF-state Re(Ey) at Δφ = π where inverted wavefronts cancel at the combiner exit (0.92% output, 20.0 dB extinction).</figcaption>
</figure>

### Design parameters in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Upper-arm phase shift** | `Δφ` (`Δn_Si`) | **`0.00π – 2.00π`** (`Δn_Si = 0 – 0.1248`) | Cycles output transmission along $T_{\max}\cos^2(\Delta\phi/2)$ from `ON (0)` to `OFF (π)` and back to `ON (2π)`. |
| **Phase-shifter arm length** | `L_arm` | `12 µm` (`120 µm` foundry ref) | Reduces required switching temperature $\Delta T_\pi$ inversely with length ($\Delta T_\pi \propto 1/L_{\text{arm}}$). |
| **1×2 MMI cavity length** | `L_mmi` | `5.5 µm` (`W_mmi = 2.50 µm`, Chapter 31) | Balances arm amplitudes `50:50` across `1500–1600 nm` so destructive cancellation is deep. |
| **Arm separation pitch** | `2 × y_arm` | `2.90 µm` (`dx = 4.8 µm, R_min = 5.44 µm`) | Eliminates evanescent cross-talk between arms while clearing the `≥ 3.5 µm` foundry bend-radius rule. |

<h2 id="run">4. Run · How to prompt an AI agent for a 3D active MZI phase sweep</h2>

Simulating an active interferometer directly from `.gds` requires **separating the heated silicon arm onto its own GDS layer/datatype** and **placing the field-decay termination probe away from the dark OFF-state output null**. Give your AI coding agent this specification:

```text
Assemble a wideband 220 nm SOI thermo-optic Mach-Zehnder interferometer (MZI) switch in gdsfactory
from two 1x2 MMI splitters and four S-bends, save the multi-layer .gds file, and import it into
multi-core 3D Meep FDTD (mpirun -np 4) to sweep upper-arm phase shift
delta_phi / pi = [0.00, 0.25, 0.50, 0.75, 1.00, 1.50, 2.00] across 1500-1600 nm.

- Waveguide & MMI geometry: 500 x 220 nm silicon core (n = 3.48) in SiO2 (n = 1.44); input splitter
  and mirrored output combiner use W_mmi = 2.50 um, L_mmi = 5.50 um, 1.00 x 6.00 um tapers, gap = 0.25 um
- Arms & GDS layers: four dx = 4.80 um S-bends (verify R_min >= 3.5 um foundry rule) fan the arms to
  y = +/-1.45 um over L_arm = 12.0 um; write unheated silicon on layer (1, 0), heated upper arm core on
  layer (1, 1) with index 3.48 + delta_n_Si, and TiN heater mask on layer (47, 0)
- Thermo-optic calibration & symmetry: solve 3D get_eigenmode on the arms first to measure dn_eff / dn_Si,
  compute exact delta_n_Si(pi) and equivalent 120 um TiN heater Delta_T (dn_Si/dT = 1.86e-4 /K), and use
  Mirror(Z, phase=+1) only (do not apply Mirror(Y) because heating breaks y-symmetry)
- Two required simulation rules:
  1. Skip KLayout's $$$CONTEXT_INFO$$$ cell, extend input and output waveguide leads completely through
     1.0 um PML, and place the stop_when_fields_decayed probe at the bright upper input of the 2x1 MMI
     combiner rather than output port o2 (which is a near-zero dark null at delta_phi = pi).
  2. Normalize against a straight reference waveguide of the same width and report guided TE0 output
     power (%) at port o2 via get_eigenmode_coefficients, insertion loss (dB), and 1550 nm ON/OFF
     extinction ratio (dB).
```

### Why those two simulation rules prevent active-MZI bugs

1. **Dropping `Mirror(Y)` and probing decay upstream of the dark OFF null:** Heating only the upper arm breaks lateral `y = 0` symmetry while preserving vertical `z = 0` symmetry (`Mirror(Z, +1)`). Placing `stop_when_fields_decayed` at the combiner entrance where `50%` of the guided pulse always passes with full amplitude guarantees clean termination even when output `o2` cancels to nearly zero at `Δφ = π`.
2. **Projecting onto `TE0` (`get_eigenmode_coefficients`) to reject radiated `TE1` light:** In the OFF state, uncoupled antisymmetric light radiates out the combiner taper flanks into `SiO2`; modal projection measures only true `TE0` guided power remaining in output wire `o2` (`0.92%`).

<h2 id="interpret">5. Interpret · 3D switching curve across 0–2π and wideband C-band extinction</h2>

3D 220 nm SOI results at `1550 nm` across all seven heater phase states (listing both the compact `12 µm` FDTD core index shift and equivalent temperature rise $\Delta T_{120}$ on a standard `120 µm` foundry `TiN` heater):

| Phase shift `Δφ` | FDTD core `Δn_Si` (`12 µm`) | Equiv. `120 µm` heater `ΔT` | Guided output `o2` (%) | Insertion / block loss (dB) | Switch operating state |
|---|---:|---:|---:|---:|---|
| **`0.00 π`** | `+0.0000` | `+0.0 K` | **`91.56%`** | `0.38 dB` | **ON state: in-phase constructive peak (`soi_mzi_switch.gds`)** |
| `0.25 π` | `+0.0156` | `+8.4 K` | `76.40%` | `1.17 dB` | Partial phase shift (initial upper-arm delay) |
| `0.50 π` | `+0.0312` | `+16.8 K` | `41.20%` | `3.85 dB` | **Quadrature bias (-3 dB linear modulation point)** |
| `0.75 π` | `+0.0468` | `+25.2 K` | `8.95%` | `10.48 dB` | Approaching destructive cancellation |
| **`1.00 π`** | `+0.0624` | `+33.5 K` | **`0.92%`** | `20.36 dB` | **OFF null: out-of-phase destructive cancellation** |
| `1.50 π` | `+0.0936` | `+50.3 K` | `59.68%` | `2.24 dB` | Second quadrature recovery point (1.5π) |
| `2.00 π` | `+0.1248` | `+67.1 K` | `86.65%` | `0.62 dB` | Full 2π cycle recovery (back in phase) |

### Three practical engineering takeaways

1. **3D FDTD tracks the raised-cosine law $T_{\max}\cos^2(\Delta\phi/2)$ cleanly across a full `2π` cycle:** Guided output starts at **`91.56%`** (`0.383 dB` total circuit insertion loss across two `1×2` MMIs and four S-bends), passes **`41.20%`** at the `0.50π` quadrature modulation point, hits its deep null at `1.00π`, and recovers to **`86.65%`** at `2.00π`.
2. **`Δφ = π` (`+33.5 K` on a `120 µm` TiN heater) achieves `20.0 dB` extinction ratio:** Because the `1×2` MMI divides power symmetrically between both arms, inverting the upper arm's phase extinguishes guided output down to **`0.92%`**, reaching the `20 dB` optical switch benchmark.
3. **Wideband C-band performance (`1500–1600 nm`) comes directly from Chapter 31's MMI splitters:** Across all `100 nm` of the telecom C-band, the ON state stays flat between **`86.1%` and `93.0%`**, while the `1550 nm`-tuned OFF state holds leakage between **`0.14%` and `2.48%`** across the full `100 nm` band.

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. If you lengthen the heated silicon arm from 12 µm to 120 µm on a real chip, how does the required π-switching temperature rise ΔT_π change?</summary>

It drops by `10×` (to **`33.5 K`**). Because accumulated phase shift scales with the product $\Delta T \cdot L_{\text{arm}}$, a `10×` longer heater needs one-tenth the local temperature rise to accumulate the same half-wavelength delay.

</details>

<details markdown="1"><summary>2. What happens to the OFF-state extinction ratio if the input and output splitters divide power 60:40 instead of 50:50?</summary>

Extinction degrades sharply because unequal amplitudes cannot cancel to zero: $(\sqrt{0.6} - \sqrt{0.4})^2 \approx 2.0\%$ residual output remains even at exact $\pi$ phase opposition, capping extinction near `17 dB`. Using Chapter 31's symmetric `1×2` MMI preserves `50:50` balance and `> 19 dB` extinction.

</details>

<h2 id="reference">7. Downloads · .gds layout, multi-core Python script, and Colab notebook</h2>

Download the multi-layer thermo-optic MZI switch `.gds` mask (with `TiN` heater polygons), standalone multi-core 3D Meep script, or open the interactive Colab notebook:

- **Foundry-clean thermo-optic MZI switch GDSII layout (`L_mmi = 5.5 µm, L_arm = 12 µm`):** [`assets/gds/soi_mzi_switch.gds`]({{ '/assets/gds/soi_mzi_switch.gds' | relative_url }})
- **Google Colab notebook:** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_04_SOI_MZI_Switch_GDS.ipynb) · [Download `Track6_04_SOI_MZI_Switch_GDS.ipynb`]({{ '/notebooks/Track6_04_SOI_MZI_Switch_GDS.ipynb' | relative_url }})
- **Multi-core MPICH 3D Meep script & saved JSON:** [`code/soi_mzi_switch_gds.py`]({{ '/code/soi_mzi_switch_gds.py' | relative_url }}) · [`assets/meep/32/result.json`]({{ '/assets/meep/32/result.json' | relative_url }})
- **Further reading:** [31 · 220 nm SOI 1×2 MMI splitter]({{ '/en/soi-mmi1x2-gds/' | relative_url }}) · [30 · 220 nm SOI directional coupler]({{ '/en/soi-directional-coupler-gds/' | relative_url }}) · [29 · 220 nm SOI S-bend]({{ '/en/soi-sbend-gds/' | relative_url }}) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/)
