---
layout: lesson
permalink: /en/soi-mmi1x2-gds/
lesson_title: "Why use a 220 nm SOI 1×2 MMI splitter for wideband 50:50 splitting?"
lesson_summary: "See where 1×2 multimode interference (MMI) splitters sit inside modulators, laser distribution trees, and balanced receivers, how gdsfactory generates a tapered .gds MMI mask, how to prompt an AI agent for a multi-core 3D Meep sweep, and why an MMI stays flat across 1500–1600 nm."
lesson_goals:
  - "Explain why 220 nm SOI circuits use 1×2 MMI splitters in wideband Mach-Zehnder modulators, 1×4 laser trees, and balanced receivers."
  - "Understand how gdsfactory draws an adiabatic-tapered 1×2 MMI .gds mask with DRC-clean S-bend fan-outs and how to specify symmetry and PML rules in an AI agent prompt."
  - "Read the 3D self-imaging curve across L_mmi = 2.0–11.5 µm and compare its 1500–1600 nm C-band 50:50 flatness directly against Chapter 30's directional coupler."
lesson_prerequisites: "Chapter 29: 220 nm SOI S-bend · Chapter 30: 220 nm SOI directional coupler"
date: 2026-12-30
title: "Meep Example 31 · 220 nm SOI 1x2 MMI Splitter with gdsfactory: Wideband 50:50 Splitting in GDSII"
title_en: "Meep Example 31 · 220 nm SOI 1x2 MMI Splitter with gdsfactory: Wideband 50:50 Splitting in GDSII"
lang: en
translation_key: soi-mmi1x2-gds
series: meep-examples
part: 31
level: intermediate
runtime: "Multi-core MPICH 3D 220 nm SOI single length ~2 min (Meep 1.33.0, 4 P-cores)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, mmi-splitter, optical-splitter]
image: /assets/meep/31/02_mmi_results.en.png
excerpt: "Design a 220 nm SOI 1×2 multimode interference (MMI) splitter in gdsfactory (.gds), sweep cavity length L_mmi in multi-core 3D Meep FDTD, and compare its 1500–1600 nm C-band flatness against a directional coupler."
---
<h2 id="observe">1. Observe · How do you keep a 50:50 split flat across the entire telecom C-band?</h2>

In Chapter 30, a **220 nm SOI directional coupler** (`150 nm` gap, `L_c = 9.7 µm`) split `1550 nm` light cleanly (`49.53%` Through, `49.55%` Cross) with just `0.040 dB` excess loss. Across the `1500–1600 nm` telecom C-band, however, its evanescent tail expanded with wavelength and tilted Cross output from `36.8%` to `65.5%`.

When a transceiver or wavelength-division multiplexed (WDM) chip needs a **rock-solid `50:50` split across `100 nm` of bandwidth**, silicon photonics designers replace the narrow parallel gap with a wide rectangular silicon slab (`W_mmi = 2.50 µm`). Inside that wide region, several guided slab modes travel together and interfere to form **two identical bright replicas** of the input beam (two-fold Talbot self-imaging), captured symmetrically by two tapered output waveguides. This three-port component is a **1×2 multimode interference (MMI) splitter**:

- **Wideband Mach–Zehnder modulators (MZMs):** pairing an input `1×2` MMI splitter with an output `2×1` MMI combiner keeps both phase-shifter arms balanced near `50:50` across wavelength and etch-width variations, preserving high extinction ratio.
- **1×4 and 1×8 laser distribution trees:** cascading three `1×2` MMIs divides one continuous-wave laser source into four equal `25%` wavelength channels without per-stage tuning heaters.
- **Balanced photodiode receivers:** feeding matched dual germanium (Ge) photodiodes through a wideband MMI cavity keeps common-mode intensity noise cancelled across the full C-band.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/31/00_mmi_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/31/00_mmi_applications.en.png' | relative_url }}" alt="Three gdsfactory 220 nm SOI circuits highlighting MMI splitters in orange: (a) wideband Mach-Zehnder modulator, (b) 1x4 cascaded laser distribution tree, and (c) balanced receiver feeding matched dual Ge photodiodes" loading="eager"></a>
<figcaption>Three real gdsfactory layouts (mmi1x2, mmi2x2, bend_s, taper) highlighting tapered multimode interference splitters in orange where self-imaging keeps 50:50 splitting flat across wavelength.</figcaption>
</figure>

Two practical questions drive the layout: in a `2.50 µm`-wide `220 nm SOI` multimode box, **what cavity length `L_mmi` maximizes guided `50:50` transmission**, and **how flat does its split stay across `1500–1600 nm` compared with Chapter 30's directional coupler?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/31/02_mmi_results.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/31/02_mmi_results.en.png' | relative_url }}" alt="Two-panel 3D 220 nm SOI 1x2 MMI chart showing (a) 1550 nm per-arm and total guided output power (%) versus multimode cavity length L_mmi from 2.0 to 11.5 um, and (b) broadband 1500 to 1600 nm C-band splitting flatness compared directly against Chapter 30's directional coupler" loading="eager"></a>
<figcaption>3D 220 nm SOI results simulated directly from gdsfactory .gds polygons (Meep 1.33.0, W_mmi = 2.50 µm, 1.00 µm tapers, 6.31 µm minimum fan-out radius). (a) At L_mmi = 5.5 µm, upper arm o2 and lower arm o3 each capture 48.97% (97.94% total guided), whereas doubling the box to 11.5 µm re-focuses light onto the central 250 nm gap (15.8% total). (b) Across 1500–1600 nm, each MMI arm stays flat between 47.7% and 49.3% while the directional coupler tilts from 36.8% to 65.5%.</figcaption>
</figure>

In full 3D Meep FDTD, **`L_mmi = 5.5 µm`** delivers **`48.97%`** to upper arm `o2` and **`48.97%`** to lower arm `o3` (**`97.94%`** total guided power, `0.090 dB` excess loss) and holds each arm flat within **`47.7%–49.3%`** across the entire `1500–1600 nm` C-band.

<h2 id="predict">2. Predict · Why does doubling the optimal box length to 11.5 µm make output power plunge?</h2>

<fieldset class="prediction">
<legend>At L_mmi = 5.5 µm, two bright self-images focus cleanly into the upper and lower output tapers at y = ±0.625 µm (97.9% total guided). What happens if you make the multimode box roughly twice as long (L_mmi = 11.5 µm)?</legend>
<label><input type="radio" name="soi-mmi-gds-prediction" value="refocus"> The wave splits into two images halfway down the box and then re-converges back into a single central spot at y = 0 right onto the 250 nm glass gap between the two output tapers, causing guided output to plunge.</label>
<label><input type="radio" name="soi-mmi-gds-prediction" value="longer"> A longer box separates the two beams even further and pushes total transmission closer to 100%.</label>
</fieldset>

The first answer is right. In a symmetric `1×2` MMI excited on-axis (`y = 0`), interference creates two symmetric images (`y = ±W_mmi / 4 = ±0.625 µm`) at the two-fold imaging distance ($L_{2\text{-fold}} \approx 5.53\text{ µm}$), and then **reconstructs a single on-axis image at `y = 0`** at twice that distance ($2 L_{2\text{-fold}} \approx 11.1\text{ µm}$). Because the two output tapers are separated by a `250 nm` oxide gap right at `y = 0`, that re-focused central beam slams directly into the dead gap instead of entering the tapers, dropping total guided transmission to **`15.84%`** (`7.92%` per arm).

<h2 id="understand">3. Understand · How gdsfactory draws the tapered MMI mask and how self-imaging works</h2>

{% include chapter-illustration.html %}

### Inside `gdsfactory`'s tapered `mmi1x2` + S-bend fan-out layout

`gdsfactory`'s `gf.components.mmi1x2(width, width_taper, length_taper, length_mmi, width_mmi, gap_mmi)` builds a three-stage symmetric `.gds` layout:
1. **Adiabatic input and output linear tapers (`0.50 µm -> 1.00 µm` over `6.0 µm`):** Launching a narrow `500 nm` wire straight into a `2.50 µm` slab excites steep high-order radiation modes that blur the self-image. Expanding smoothly to `1.00 µm` narrows the angular spread at the entrance and captures both output spots cleanly.
2. **Multimode interference cavity (`W_mmi = 2.50 µm`, length `L_mmi`):** Placing a `gap_mmi = 0.25 µm` gap between the two `1.00 µm`-wide output tapers positions their centers at `y = ±0.625 µm = ±W_mmi / 4`, matching the exact transverse coordinates of two-fold symmetric self-imaging.
3. **Foundry-clean S-bend output fan-out (`dx = 6.0 µm` to `y = ±1.75 µm`):** Two S-bends with minimum bend radius **`6.31 µm ≥ 3.5 µm`** separate the output waveguides to a `3.50 µm` pitch so evanescent cross-talk vanishes before the measurement planes.

Because the input `TE0` mode enters centered at `y = 0`, antisymmetric lateral slab modes (`TE1`, `TE3`) have zero overlap by symmetry. Almost all power couples into the first two **even-symmetric slab modes**: `TE0` (`n_TE0 = 2.7728`) and `TE2` (`n_TE2 = 2.6327`). When `TE0` and `TE2` accumulate a $\pi$ phase difference, their peaks cancel on-axis (`y = 0`) and add constructively at `y = ±W_mmi / 4`, giving the theoretical two-fold imaging length:

$$L_{2\text{-fold}} = \frac{\lambda_0}{2\,(n_{\text{TE0}} - n_{\text{TE2}})} = \frac{1.55\text{ µm}}{2 \times (2.7728 - 2.6327)} \approx 5.53\text{ µm}$$

<figure class="lesson-figure">
<a href="{{ '/assets/meep/31/01_mmi_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/31/01_mmi_layout_dft.en.png' | relative_url }}" alt="Four-panel figure showing (a) top view of soi_mmi1x2_5050.gds with L_mmi, W_mmi = 2.50 um, 250 nm taper gap, and 1.0 um PML, (b) 2.50 by 0.22 um SOI multimode cross-section and 3D TE0/TE2 symmetric modes, and (c, d) 3D 1550 nm Re(Ey) fields at L_mmi = 5.5 um and L_mmi = 11.5 um" loading="lazy"></a>
<figcaption>(a) Top view of soi_mmi1x2_5050.gds showing cavity length L_mmi, width W_mmi = 2.50 µm, 250 nm inter-taper gap, and 1.0 µm PML. (b) 2.50 × 0.22 µm multimode cross-section and 3D symmetric mode indices. (c, d) 3D z = 0 steady-state 1550 nm electric field Re(Ey) at L_mmi = 5.5 µm (two-fold 50:50 focus) vs. L_mmi = 11.5 µm (center gap re-focus).</figcaption>
</figure>

### Design parameters in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Multimode cavity length** | `L_mmi` | **`2.0, 3.5, 4.8, 5.5, 6.2, 7.5, 9.5, 11.5 µm`** | Focuses two symmetric `50:50` images near `~5.5 µm`, then re-converges onto the central `250 nm` gap near `11.5 µm`. |
| **Multimode cavity width** | `W_mmi` | `2.50 µm` fixed | Scales the self-imaging length roughly as $W_{\text{mmi}}^2$ while widening output taper spacing. |
| **Adiabatic tapers** | `W_t × L_t` | `1.00 × 6.0 µm` (`gap = 250 nm`) | Suppresses step-junction radiation into higher modes and captures the two images at `y = ±0.625 µm`. |
| **Output S-bend fan-out** | `dx_fan` | `6.0 µm` (`y = ±1.75 µm`, `R_min = 6.31 µm`) | Separates output arms to `3.50 µm` pitch while passing the `≥ 3.5 µm` foundry bend-radius rule. |

<h2 id="run">4. Run · How to prompt an AI agent for a multi-core 3D MMI sweep</h2>

Because a `1×2` MMI is completely symmetric across both the horizontal mid-plane (`z = 0`) and the lateral center line (`y = 0`), specifying both mirror symmetries alongside multi-core MPI cuts 3D FDTD runtime by roughly `8×`. Hand your AI coding agent this specification:

```text
Design a 3-port 220 nm SOI 1x2 multimode interference (MMI) splitter in gdsfactory (mmi1x2 plus
S-bend output fan-outs), save each layout to a .gds file, and import those exact .gds polygons into
multi-core 3D Meep FDTD (mpirun -np 4) to sweep cavity length L_mmi = [2.0, 3.5, 4.8, 5.5, 6.2, 7.5, 9.5, 11.5] um
across 1500-1600 nm.

- Waveguide stack: 500 nm wide x 220 nm thick silicon core (n = 3.48) inside SiO2 glass (n = 1.44)
- MMI & fan-out geometry: W_mmi = 2.50 um, input/output linear tapers 1.00 um wide x 6.0 um long,
  output taper gap_mmi = 0.25 um, followed by dx = 6.0 um S-bend fan-outs separating the two output
  ports to y = +/-1.75 um (verify minimum bend radius R_min >= 3.5 um foundry rule)
- Source & symmetries: fundamental TE0 EigenModeSource on centered input port o1 (1500-1600 nm),
  exploiting Mirror(Z, phase=+1) and Mirror(Y, phase=-1) symmetries; guard all file writes with mp.am_master()
- Two required simulation rules:
  1. Skip KLayout's empty $$$CONTEXT_INFO$$$ metadata cell, center the device x-span at x = 0, and
     extend all three straight input/output waveguide ends completely through the 1.0 um PML border
     (keep the 2.0 um x 1.4 um output mode windows at y = +/-1.75 um at least 0.3-0.5 um clear of PML).
  2. Normalize against a straight reference waveguide of the same width and report guided TE0 mode
     power (%) at upper port o2 and lower port o3 via get_eigenmode_coefficients, excess loss (dB),
     and min-to-max C-band splitting flatness across 1500-1600 nm.
```

### Why those prompt rules keep 3D MMI measurements clean

1. **Including S-bend fan-outs before the mode monitors:** Right at the end of the `2.50 µm` box, the two `1.00 µm` tapers sit only `250 nm` apart so their evanescent fields still overlap. Fanning both arms out to `y = ±1.75 µm` (`3.50 µm` pitch) and extending the silicon leads past `1.0 µm` PML isolates each output port cleanly without facet reflection.
2. **Exploiting `Mirror(Z, +1)` and `Mirror(Y, -1)` under 4-core MPI:** For an on-axis `TE0` input (`Ey`-polarized), mirror reflection across `y = 0` flips the `y`-vector sign so `phase = -1` enforces an even-symmetric physical `Ey` profile across `y = 0` (verified to `1.1e-4` relative power agreement against a full non-symmetric `y` cell), halving the grid along both `y` and `z`.

<h2 id="interpret">5. Interpret · Self-imaging across L_mmi and C-band flatness vs. a directional coupler</h2>

3D 220 nm SOI results at `1550 nm` (`W_mmi = 2.50 µm`, `1.00 × 6.0 µm` tapers, `Excess loss in dB = −10 log10(T_o2 + T_o3)`):

| Cavity length `L_mmi` (`µm`) | Upper arm `o2` (%) | Lower arm `o3` (%) | Total guided (%) | Excess loss (dB) | Self-imaging regime |
|---|---:|---:|---:|---:|---|
| `2.0` | `19.35%` | `19.35%` | `38.71%` | `4.122 dB` | Cavity too short; beam not yet split |
| `3.5` | `28.06%` | `28.06%` | `56.13%` | `2.508 dB` | Rising shoulder approaching 2-fold focus |
| `4.8` | `46.64%` | `46.64%` | `93.29%` | `0.302 dB` | Fabrication-tolerant 50:50 plateau |
| **`5.5` (`.gds`)** | **`48.97%`** | **`48.97%`** | **`97.94%`** | `0.090 dB` | **Optimal 2-fold 50:50 (`soi_mmi1x2_5050.gds`)** |
| `6.2` | `43.86%` | `43.86%` | `87.72%` | `0.569 dB` | Fabrication-tolerant 50:50 plateau |
| `7.5` | `30.23%` | `30.23%` | `60.45%` | `2.186 dB` | Past 2-fold focus; images converging inward |
| `9.5` | `16.62%` | `16.61%` | `33.23%` | `4.785 dB` | Approaching central 250 nm gap refocus |
| `11.5` | `7.92%` | `7.92%` | `15.84%` | `8.003 dB` | **1-fold center re-focus dip (hits 250 nm gap)** |

### Three practical engineering takeaways

1. **`L_mmi = 5.5 µm` hits the two-fold self-imaging focus with wide length tolerance:** Matching the 3D slab beat prediction (`5.53 µm`), **`L_mmi = 5.5 µm`** (`soi_mmi1x2_5050.gds`) delivers **`48.97%`** to `o2` and **`48.97%`** to `o3` (**`97.94%`** total guided, **`0.090 dB`** excess loss, `32.2 dB` return loss), while holding total transmission above `87.7%` across the broad `4.8–6.2 µm` plateau.
2. **Doubling to `L_mmi = 11.5 µm` triggers the 1-fold center re-imaging dip (`15.8%` total):** As seen in the steady-state `Re(Ey)` map, the two internal beams cross back into a single bright center spot right at the `250 nm` oxide gap between the output tapers, whereas `L_mmi = 2.0 µm` is too short to split the beam (`38.7%` total).
3. **When to pick a Directional Coupler (Part 2) vs. a `1×2` MMI (Part 3):** Across `1500–1600 nm`, Chapter 30's directional coupler (`L_c = 9.7 µm`) swings by `28.7` percentage points (`36.8% -> 65.5%`), whereas this **`1×2` MMI (`L_mmi = 5.5 µm`)** holds each output arm flat between **`47.7%` and `49.3%`** (`95.5%–98.6%` total). Choose a **directional coupler** when you need arbitrary tap ratios (`5:95`, `20:80`) or ultra-low single-wavelength loss (`0.04 dB`); choose an **MMI splitter** whenever your circuit demands rock-solid `50:50` balance across wide wavelength bands and foundry tolerances.

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. If you widen the multimode box W_mmi from 2.50 µm to 3.50 µm, how does the optimal 2-fold imaging length L_mmi scale?</summary>

It nearly doubles (`~1.96×`). Because the effective index spacing $(n_{\text{TE0}} - n_{\text{TE2}})$ between symmetric lateral modes scales inversely with the square of the effective slab width ($1 / W_e^2$), the self-imaging length $L_{2\text{-fold}}$ grows proportionally to $W_e^2$.

</details>

<details markdown="1"><summary>2. Why add 1.00 µm-wide linear tapers at the MMI input and outputs instead of connecting 500 nm wires directly to the 2.50 µm box?</summary>

An abrupt `0.50 -> 2.50 µm` step excites high-order radiation modes with larger phase errors and stronger step reflections. Tapering smoothly to `1.00 µm` concentrates power into the clean `TE0` and `TE2` symmetric modes and captures the two self-imaged spots with only `0.09 dB` excess loss.

</details>

<h2 id="reference">7. Downloads · .gds layout, multi-core Python script, and Colab notebook</h2>

Download the verified wideband `50:50` `1×2` MMI `.gds` mask, standalone multi-core 3D Meep script, or open the interactive Colab notebook:

- **Foundry-clean 1×2 MMI 50:50 GDSII layout (`L_mmi = 5.5 µm, W_mmi = 2.50 µm`):** [`assets/gds/soi_mmi1x2_5050.gds`]({{ '/assets/gds/soi_mmi1x2_5050.gds' | relative_url }})
- **Google Colab notebook:** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_03_SOI_MMI1x2_GDS.ipynb) · [Download `Track6_03_SOI_MMI1x2_GDS.ipynb`]({{ '/notebooks/Track6_03_SOI_MMI1x2_GDS.ipynb' | relative_url }})
- **Multi-core MPICH 3D Meep script & saved JSON:** [`code/soi_mmi1x2_gds.py`]({{ '/code/soi_mmi1x2_gds.py' | relative_url }}) · [`assets/meep/31/result.json`]({{ '/assets/meep/31/result.json' | relative_url }})
- **Further reading:** [30 · 220 nm SOI directional coupler]({{ '/en/soi-directional-coupler-gds/' | relative_url }}) · [29 · 220 nm SOI S-bend]({{ '/en/soi-sbend-gds/' | relative_url }}) · [Meep · GDSII Import](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/)
