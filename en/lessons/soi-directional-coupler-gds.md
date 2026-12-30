---
layout: lesson
permalink: /en/soi-directional-coupler-gds/
lesson_title: "How long should a 220 nm SOI directional coupler be for a 50:50 split?"
lesson_summary: "See where directional couplers are used on a silicon photonics chip, how gdsfactory builds a 4-port .gds coupler mask, how to prompt an AI agent to simulate it in 3D Meep, and how coupling length L_c controls Through and Cross splitting."
lesson_goals:
  - "Explain how 220 nm SOI directional couplers work inside Mach-Zehnder switches, power tap monitors, and ring filters."
  - "Understand how gdsfactory generates a 4-port .gds coupler mask and which boundary and eigenmode rules an AI agent prompt needs."
  - "Read the 3D Through and Cross splitting curves across L_c = 0–23 µm, accounting for S-bend pre-coupling to pick a balanced 50:50 length."
lesson_prerequisites: "Chapter 04: guided waveguide modes · Chapter 29: 220 nm SOI S-bend with gdsfactory"
date: 2026-12-30
title: "Meep Example 30 · 220 nm SOI Directional Coupler with gdsfactory: Design a 50:50 Splitter in GDSII"
title_en: "Meep Example 30 · 220 nm SOI Directional Coupler with gdsfactory: Design a 50:50 Splitter in GDSII"
lang: en
translation_key: soi-directional-coupler-gds
series: meep-examples
part: 30
level: intermediate
runtime: "3D 220 nm SOI single length ~10 min (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, directional-coupler, splitter]
image: /assets/meep/30/02_coupler_results.en.png
excerpt: "Design a 220 nm SOI directional coupler (150 nm gap) in gdsfactory (.gds), import the polygons into 3D Meep FDTD, and sweep coupling length L_c to find the exact 50:50 splitter design."
---
<h2 id="observe">1. Observe · Why silicon photonics chips rely on directional couplers</h2>

On a standard **220 nm silicon-on-insulator (SOI)** chip, `1550 nm` infrared light travels inside a `500 nm`-wide, `220 nm`-thick silicon wire (`n = 3.48`) surrounded by `SiO2` glass (`n = 1.44`). Although most of the wave stays inside the silicon core, a thin evanescent tail extends `100–200 nm` into the surrounding glass. When two waveguides run parallel across a `150 nm` gap, that tail overlaps the neighboring core and transfers light smoothly across the gap without any sharp junction. This four-port component is a **directional coupler**.

By choosing the parallel coupling length `L_c`, one layout building block serves three everyday roles on a chip:
- **2×2 Mach–Zehnder switches and modulators:** an input `50:50` coupler divides light equally between two phase-shifter arms, and a second `50:50` coupler recombines the waves to route traffic between outputs.
- **Inline 5–10% power tap monitors:** a short coupler taps a small fraction of the signal into an on-chip germanium photodiode so control loops can monitor laser power without interrupting data transmission.
- **Bus-to-ring wavelength filters:** a narrow coupling gap between a straight bus waveguide and a microring transfers resonant wavelengths selectively into the ring.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/00_coupler_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/00_coupler_applications.en.png' | relative_url }}" alt="Three gdsfactory 220 nm SOI circuits highlighting directional couplers in orange: (a) 2x2 Mach-Zehnder switch, (b) inline 5-10% power tap monitor with Ge photodiode, and (c) bus-to-ring wavelength filter" loading="eager"></a>
<figcaption>Three real gdsfactory circuits (coupler, mzi, coupler_ring, ge_detector_straight_si_contacts) highlighting directional couplers in orange where parallel waveguides split or tap light across a narrow gap.</figcaption>
</figure>

The core design question is straightforward: at a fixed `150 nm` foundry coupling gap, **what straight parallel length `L_c` gives a balanced `50:50` split?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/02_coupler_results.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/02_coupler_results.en.png' | relative_url }}" alt="3D 220 nm SOI directional coupler Through and Cross guided output power (%) versus straight coupling length L_c from 0 to 23 um at 1550 nm, alongside broadband 1500 to 1600 nm splitting spectra at L_c = 9.7 um" loading="eager"></a>
<figcaption>3D 220 nm SOI results simulated directly from gdsfactory .gds polygons (Meep 1.33.0, 150 nm gap, 7.67 µm minimum S-bend radius). (a) Light splits 49.5% Through and 49.5% Cross at L_c = 9.7 µm, and reaches 99.0% Cross transfer at L_c = 22.0 µm. (b) Broadband 1500–1600 nm splitting spectrum at L_c = 9.7 µm.</figcaption>
</figure>

In full 3D Meep FDTD, setting **`L_c = 9.7 µm`** divides `1550 nm` light into **`49.53%`** Through (bottom port `o4`) and **`49.55%`** Cross (top port `o3`), keeping **`99.08%`** total guided power (`0.040 dB` excess loss).

<h2 id="predict">2. Predict · Why does 50:50 splitting happen at 9.7 µm instead of the bare straight formula (12.2 µm)?</h2>

<fieldset class="prediction">
<legend>Across a 150 nm gap, two straight 500 × 220 nm silicon cores have a 3D crossover beat length of L_π = 24.42 µm, so the bare straight-waveguide formula predicts 50:50 splitting at 0.5 L_π = 12.2 µm. Why does the actual .gds coupler reach 50:50 about 2.5 µm earlier, at L_c = 9.7 µm?</legend>
<label><input type="radio" name="soi-dc-gds-prediction" value="sbend"> Light already begins coupling inside the incoming and outgoing S-bends as the waveguides narrow toward 150 nm and separate again (2.41% Cross transfer at L_c = 0 µm, equivalent to ~2.4 µm of extra coupling length).</label>
<label><input type="radio" name="soi-dc-gds-prediction" value="loss"> Silicon absorbs optical power inside the coupling gap.</label>
</fieldset>

The first answer is right. On a real chip mask, two waveguides cannot appear suddenly at a `150 nm` gap; smooth S-bends (`dx = 8.0 µm`, minimum bend radius `7.67 µm`) bring them together from a `4.0 µm` port pitch and separate them afterward. Even when the straight section shrinks to `L_c = 0.0 µm`, those approaching and departing bends transfer **`2.41%`** into the upper waveguide (equivalent to `~2.4 µm` of straight coupling bar). Simulating the complete `.gds` polygon layout in 3D FDTD captures that S-bend pre-coupling automatically, whereas ignoring S-bend coupling over-couples the split (`40.0%` Through and `59.0%` Cross already at `11.2 µm`).

<h2 id="understand">3. Understand · How gdsfactory draws the .gds mask and how supermodes beat</h2>

{% include chapter-illustration.html %}

### How `gdsfactory` builds a 4-port coupler mask

`gdsfactory`'s built-in `gf.components.coupler(gap, length, dy, dx)` cell generates a symmetric four-port `.gds` mask (`o1` bottom-left input, `o2` top-left isolated port, `o3` top-right Cross output, `o4` bottom-right Through output). Using the foundry-safe S-bend principle from Chapter 29, its `dx = 8.0 µm` transition arms curve gently with a minimum radius of **`7.67 µm`**, clearing the `3.5 µm` foundry design rule with low radiation loss.

Inside the `150 nm`-gap coupled cross-section, the structure supports two coupled supermodes: a symmetric even mode (`n_even = 2.3939`) and an antisymmetric odd mode (`n_odd = 2.3621`). Because the two supermodes travel at slightly different phase speeds, power beats back and forth between the lower and upper cores over a straight crossover beat length $L_\pi = \lambda_0 / (2\,\Delta n_{\text{eff}}) = 24.42\text{ µm}$, shifted forward by the effective coupling contributed by the S-bend transitions.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/01_coupler_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/01_coupler_layout_dft.en.png' | relative_url }}" alt="Top view of soi_directional_coupler_5050.gds showing L_c, gap g = 150 nm, ports o1 to o4, and 1.0 um PML, coupled 220 nm SOI cross-section with supermode beat length, and 3D 1550 nm Re(Ey) fields at L_c = 9.7 um and L_c = 22.0 um" loading="lazy"></a>
<figcaption>(a) Top view of soi_directional_coupler_5050.gds showing straight length L_c, gap g = 150 nm, four ports, and the hatched 1.0 µm PML border. (b) Coupled 500 × 220 nm SOI cross-section and 3D supermode indices. (c, d) 3D z = 0 continuous-wave electric field Re(Ey) at 1550 nm.</figcaption>
</figure>

### Design parameters in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Straight coupling length** | `L_c` | **`0, 4, 8, 9.7, 11.2, 15, 19, 22, 23 µm`** | Shifts the phase difference between even and odd supermodes, trading power between Through and Cross ports. |
| **Coupling gap** | `g` | `150 nm` (`0.15 µm`) fixed | A wider gap weakens evanescent overlap exponentially and requires a longer `L_c` for the same split. |
| **S-bend transition arms** | `dx × dy` | `8.0 × 4.0 µm` (`R_min = 7.67 µm`) | Separates outer ports to `4.0 µm` pitch while passing the `≥ 3.5 µm` foundry bend-radius check. |
| **Silicon core width × thickness** | `w × t` | `500 × 220 nm` in `SiO2` | Standard single-mode `220 nm` SOI cross-section for `1550 nm` `TE0` light. |

<h2 id="run">4. Run · How to prompt an AI agent for a 4-port .gds coupler sweep</h2>

A four-port coupler has four waveguide leads near the simulation boundaries and two adjacent output ports on the right. Give your AI coding agent (Claude Code, Codex, Antigravity, Cursor) a complete physical specification so every port lead and mode monitor is placed cleanly:

```text
Design a 4-port 220 nm SOI directional coupler in gdsfactory (coupler), save each layout to a .gds
file, and import those exact .gds polygons into 3D Meep FDTD to sweep straight coupling length
L_c = [0, 4, 8, 9.7, 11.2, 15, 19, 22, 23] um.

- Waveguide stack: 500 nm wide x 220 nm thick silicon cores (n = 3.48) inside SiO2 glass (n = 1.44)
- Coupler geometry: fixed gap = 0.15 um, S-bend transitions dx = 8.0 um, outer port pitch dy = 4.0 um
  (verify minimum bend radius R_min >= 3.5 um foundry rule)
- Source & band: fundamental TE0 EigenModeSource on bottom-left port o1 across 1500-1600 nm (center 1550 nm)
- Two required simulation rules:
  1. Skip KLayout's empty $$$CONTEXT_INFO$$$ metadata cell, center the coupler bbox at (0, 0), and
     extend all four straight input/output waveguide ends completely through the 1.0 um PML border
     (keep each 2.0 um-wide port monitor window at least 0.5 um clear of the inner PML edge).
  2. Normalize against a straight reference waveguide of the same width and report guided TE0 mode
     power (%) at Through port o4 and Cross port o3 via get_eigenmode_coefficients plus excess loss (dB).
```

### Why those two simulation rules matter in a 4-port coupler

1. **Extending all four ports through PML with `0.5 µm` monitor clearance:** Truncating any of the four silicon arms before PML reflects `~11%` back into the coupler and distorts the splitting ratio. Keeping the `2.0 µm` port windows centered at `y = ±2.0 µm` inside a `9.0 µm`-tall cell (`±3.5 µm` interior outside `1.0 µm` PML) also prevents monitor windows from touching PML or overlapping the neighboring arm.
2. **Extracting guided `TE0` mode power on each output arm:** Projecting onto `get_eigenmode_coefficients` at Through (`o4`) and Cross (`o3`) and normalizing by an identical straight waveguide isolates true guided output power from any unguided cladding scatter.

<h2 id="interpret">5. Interpret · What happens as you change coupling length L_c?</h2>

3D 220 nm SOI results (`1550 nm`, `150 nm` gap) across all nine coupling lengths (`Excess loss in dB = −10 log10(T_through + T_cross)`, where `0 dB` means `100%` of the input light stays guided across the two outputs):

| Straight length `L_c` (`µm`) | Through port `o4` (%) | Cross port `o3` (%) | Total guided (%) | Excess loss (dB) | Operating regime |
|---|---:|---:|---:|---:|---|
| `0.0` | `97.12%` | `2.41%` | `99.53%` | `0.021 dB` | S-bend lead pre-coupling only |
| `4.0` | `83.13%` | `16.06%` | `99.20%` | `0.035 dB` | Inline power tap / asymmetric split |
| `8.0` | `60.53%` | `38.49%` | `99.01%` | `0.043 dB` | Through-dominant split |
| **`9.7` (`.gds`)** | **`49.53%`** | **`49.55%`** | `99.08%` | `0.040 dB` | **Balanced 50:50 splitter (`soi_directional_coupler_5050.gds`)** |
| `11.2` | `40.01%` | `59.04%` | `99.05%` | `0.041 dB` | Over-coupled past 50:50 |
| `15.0` | `18.26%` | `80.65%` | `98.91%` | `0.048 dB` | Cross-dominant transition |
| `19.0` | `3.39%` | `95.64%` | `99.03%` | `0.042 dB` | Approaching full crossover |
| `22.0` | `0.01%` | `98.97%` | `98.98%` | `0.044 dB` | **Full crossover peak** |
| `23.0` | `0.52%` | `98.36%` | `98.88%` | `0.049 dB` | Slightly past crossover peak |

### Three practical takeaways

1. **S-bend leads pre-couple `2.41%` (`~2.4 µm` equivalent length) even at `L_c = 0 µm`:** As the `dx = 8.0 µm` S-bends glide into and out of the `150 nm` gap, evanescent coupling begins before the straight section starts.
2. **`L_c = 9.7 µm` hits the true `.gds` `50:50` split:** Subtracting the `~2.4 µm` S-bend contribution from half the straight beat length (`0.5 L_π = 12.2 µm`) places balanced splitting right at **`L_c = 9.7 µm`** (`soi_directional_coupler_5050.gds`), delivering **`49.53%` Through and `49.55%` Cross**, while **`L_c = 22.0 µm`** achieves **`98.97%`** full crossover.
3. **Wavelength slope across `1500–1600 nm`:** Longer wavelengths spread slightly wider into the `150 nm` glass gap and couple faster, moving Cross output smoothly from **`36.8%`** at `1500 nm` to **`49.5%`** at `1550 nm` and **`65.5%`** at `1600 nm`. When a circuit needs a flatter `50:50` split across the entire C-band, designers switch to a `1×2` multimode interference (MMI) splitter (Part 3 of Track 6).

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. If you widen the coupling gap from 150 nm to 200 nm, does the 50:50 coupling length L_c get shorter or longer?</summary>

It gets longer. Widening the gap reduces evanescent tail overlap exponentially, shrinking the index difference $\Delta n_{\text{eff}}$ between the even and odd supermodes and stretching the straight beat length $L_\pi$ by roughly `1.5×`.

</details>

<details markdown="1"><summary>2. Why does plugging the bare straight-bar formula 0.5 L_π directly into a .gds mask overshoot 50% Cross power?</summary>

The formula $0.5 L_\pi$ counts only the straight parallel bar, whereas the approaching and departing S-bends in a real `.gds` mask already add `~2.4 µm` of effective coupling (`2.41%` Cross transfer at `L_c = 0 µm`).

</details>

<h2 id="reference">7. Downloads · .gds layout, Python script, and Colab notebook</h2>

Download the verified `50:50` directional coupler `.gds` mask, standalone 3D Meep script, or open the interactive Colab notebook:

- **Foundry-clean 50:50 coupler GDSII layout (`L_c = 9.7 µm, g = 150 nm`):** [`assets/gds/soi_directional_coupler_5050.gds`]({{ '/assets/gds/soi_directional_coupler_5050.gds' | relative_url }})
- **Google Colab notebook:** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_02_SOI_Directional_Coupler_GDS.ipynb) · [Download `Track6_02_SOI_Directional_Coupler_GDS.ipynb`]({{ '/notebooks/Track6_02_SOI_Directional_Coupler_GDS.ipynb' | relative_url }})
- **Standalone 3D Meep script & saved JSON:** [`code/soi_directional_coupler_gds.py`]({{ '/code/soi_directional_coupler_gds.py' | relative_url }}) · [`assets/meep/30/result.json`]({{ '/assets/meep/30/result.json' | relative_url }})
- **Further reading:** [29 · 220 nm SOI S-bend with gdsfactory]({{ '/en/soi-sbend-gds/' | relative_url }}) · [Meep · GDSII Import](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · coupler.py](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/)
