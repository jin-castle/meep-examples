---
layout: lesson
permalink: /en/soi-wdm-switch-filter-pic-gds/
lesson_title: "How do five silicon photonics building blocks behave when wired into one 3D GDSII circuit?"
lesson_summary: "Assemble 1×2/2×1 MMIs, DRC-clean S-bends, a thermo-optic MZI gate switch (Heater 1), and a tunable 4-port microring add-drop filter (Heater 2) into a single 220 nm SOI photonic integrated circuit (soi_wdm_switch_filter_pic.gds), and simulate the entire 63.4 × 12.4 × 3.2 µm³ chip in multi-core 3D Meep FDTD to verify cascaded link budget, +FSR/2 channel swapping, and broadband gate shuttering."
lesson_goals:
  - "Explain why reconfigurable OADMs, WDM transmitters, and gated on-chip spectrum monitors combine broadband MZI switches with narrowband tunable microring filters on one die."
  - "Compose a multi-layer .gds circuit mask ((1,0) passive Si, (1,1) MZI arm, (1,2) tunable ring, (47,0) dual TiN heaters) in gdsfactory and prompt an AI agent for a PML-safe full-circuit 3D FDTD sweep."
  - "Verify end-to-end link budget inside a single 3D simulation via an inter-stage mode monitor (m_mid) and read dual-heater +FSR/2 channel swapping and broadband gate extinction."
lesson_prerequisites: "Chapter 31: 1×2 MMI · Chapter 32: Thermo-optic MZI switch · Chapter 33: Microring add-drop filter"
date: 2026-12-31
title: "Meep Example 34 · Full-Circuit 220 nm SOI WDM Switch-Filter PIC with gdsfactory: 3D FDTD Simulation of a Multi-Component GDSII Circuit"
title_en: "Meep Example 34 · Full-Circuit 220 nm SOI WDM Switch-Filter PIC with gdsfactory: 3D FDTD Simulation of a Multi-Component GDSII Circuit"
lang: en
translation_key: soi-wdm-switch-filter-pic-gds
series: meep-examples
part: 34
level: advanced
runtime: "Multi-core MPICH 3D 220 nm SOI full-circuit dual-heater sweep (Meep 1.33.0, 8-core dual cluster)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, photonic-integrated-circuit, pic, wdm, gdsii, gdsfactory, mzi, microring]
image: /assets/meep/34/02_wdm_pic_results.en.png
excerpt: "Integrate MMIs, S-bends, a thermo-optic MZI gate switch, and a tunable 4-port microring add-drop filter into one 220 nm SOI circuit (.gds) and simulate the entire 63.4 µm chip in 3D Meep FDTD."
---
<h2 id="observe">1. Observe · From isolated building blocks to a complete 3D photonic integrated circuit</h2>

In Chapters 29 through 33 we designed and tested five `220 nm SOI` building blocks one at a time: an `S-bend`, a directional coupler, a `1×2 MMI` splitter, a thermo-optic `MZI` switch, and a 4-port microring `add-drop` filter. On a real transceiver or optical networking die, those devices are wired port-to-port into one continuous **Photonic Integrated Circuit (`PIC`)** inside a single `.gds` mask, where upstream insertion loss, S-bend routing, and downstream cavity reflections interact directly:

- **Reconfigurable Optical Add-Drop Multiplexers (`ROADM`s):** an upstream broadband `MMI-MZI` gate switch (`TiN` Heater 1) enables or blocks the incoming WDM stream, while a downstream tunable microring filter (`TiN` Heater 2) selects which wavelength channel exits the `Drop` port.
- **Two-channel interleaved WDM routing engines:** independent switched paths merge onto a shared bus where tuned microrings sort wavelengths onto output fibers.
- **Gate-protected on-chip optical channel monitors:** an upstream `MZI` shutter protects downstream resonant `Ge` photodiode receivers during high-power bursts and provides dark-current calibration frames.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/00_wdm_pic_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/00_wdm_pic_applications.en.png' | relative_url }}" alt="Three multi-component gdsfactory 220 nm SOI photonic integrated circuits: (a) MZI-gated tunable WDM switch-filter PIC, (b) 2-channel MZI + dual-ring WDM router, and (c) gated on-chip Ge photodiode channel monitor" loading="eager"></a>
<figcaption>Three multi-component 220 nm SOI photonic integrated circuits assembled port-to-port in gdsfactory (mmi1x2, bend_s, ring_double): orange marks active switching and resonant cores, deep blue marks passive silicon routing buses, gold marks dual TiN micro-heaters, and teal marks Ge photodiodes.</figcaption>
</figure>

In this Track 6 capstone, we connect **Stage 1 (`MMI-MZI` thermo-optic gate switch, Heater 1) → Stage 2 (interconnect `S-bend`) → Stage 3 (tunable 4-port microring add-drop filter, Heater 2, `R = 3.565 µm, gap = 135 nm`)** inside one `63.4 × 12.4 × 3.2 µm³` 3D simulation domain (`soi_wdm_switch_filter_pic.gds`, 100% foundry DRC clean with `R_min = 3.56 µm ≥ 3.5 µm` and `gap ≥ 130 nm`). **How do the two heaters independently control end-to-end routing of Channel `A` (`1552.08 nm`) and Channel `B` (`1561.68 nm`) across the full circuit?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/02_wdm_pic_results.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/02_wdm_pic_results.en.png' | relative_url }}" alt="Two-panel full-circuit 3D 220 nm SOI WDM switch-filter PIC chart showing (a) dual-heater Channel A and B routing swap plus Stage 1 MZI gate shuttering, and (b) 1500 to 1600 nm C-band WDM comb, +FSR/2 swapped comb, and gate-off spectra" loading="eager"></a>
<figcaption>End-to-end 3D 220 nm SOI simulation of soi_wdm_switch_filter_pic.gds across 301 C-band wavelengths (MPICH Meep 1.33.0, 63.4 × 12.4 × 3.2 µm³). (a) With Gate ON (0 K), Stage 1 MZI + Stage 2 S-bend deliver 93.2% into the Stage 3 bus and the ring drops 84.8% of Channel A (1552.08 nm) out top-left Port o3 (Q = 601). Heating the ring by 1.0π (+123 K, +FSR/2) swaps Channel B (1561.68 nm) onto Drop o3 (83.0%) while passing Channel A to Through o2 (88.1%); switching Stage 1 MZI to π blocks all ports (23.1 dB extinction). (b) Full-circuit 1500–1600 nm WDM comb (FSR = 16.92 nm), +FSR/2 shifted comb, and Gate-OFF shutter spectra.</figcaption>
</figure>

Simulating the entire multi-component GDSII mask in one 3D FDTD grid shows that Stage 1 (`MMI-MZI` ON) and Stage 2 (`S-bend`) deliver **`93.18%`** into the resonator bus, combining with Stage 3's **`91.25%`** local extraction efficiency to route **`84.76%` (`0.70 dB` total circuit insertion loss)** of Channel `A` (`1552.08 nm`) out upper-left `Drop` port `o3`. Driving Ring Heater 2 to `1.0π` (`+123 K`) shifts the entire C-band comb by **`+FSR/2`**, swapping Channel `B` onto `Drop o3` (**`83.01%`**) and Channel `A` onto `Through o2` (**`88.08%`**), while driving MZI Heater 1 to `π` (`+34.8 K` on a `120 µm` reference heater) shutters every C-band channel below **`0.41%` (`23.1 dB` extinction)**.

<h2 id="predict">2. Predict · How do Stage 1+2 transmission and Stage 3 ring efficiency combine across the full chip?</h2>

<fieldset class="prediction">
<legend>Suppose Stage 1 (MMI-MZI in the ON state) plus Stage 2 (routing S-bend) deliver 93% of the input guided mode to the inter-stage bus (m_mid), and the Stage 3 microring has a local resonant Drop efficiency of 91%. With reflection-free interconnects, what end-to-end Drop power exits Port o3 relative to chip input Port o1?</legend>
<label><input type="radio" name="soi-wdm-pic-prediction" value="product"> The product of the cascaded stage transmissions (0.93 × 0.91 = 85.0%, or the sum of their insertion losses in dB).</label>
<label><input type="radio" name="soi-wdm-pic-prediction" value="ring-only"> 91%, because resonant buildup inside the microring restores power lost in the upstream MZI and S-bend.</label>
</fieldset>

**The product `85.0%` (sum of dB insertion losses)** is right. A passive silicon resonator builds circulating energy density but adds zero net optical power, so its output scales linearly with the guided power delivered by Stage 1 and Stage 2 (`m_mid = 93.18%`). Measuring `93.18% × 91.25% = 85.03%` directly against `84.76%` at Port `o3` inside one unified 3D run confirms reflection-free mode handoff between every component in the `.gds` mask.

<h2 id="understand">3. Understand · Multi-layer PIC GDSII architecture and orthogonal dual-heater control</h2>

{% include chapter-illustration.html %}

### Orthogonal amplitude gating and wavelength-comb tuning on one die

Assigning distinct GDSII layers to passive silicon (`(1, 0)`), the Stage 1 MZI heated phase arm (`(1, 1)`), and the Stage 3 tunable microring core (`(1, 2)`) under `TiN` heaters (`(47, 0)`) gives the circuit two independent physical controls:

1. **Stage 1 Broadband `MMI-MZI` Gate (`(1, 1)` + Heater 1):** Input `1×2` and output `2×1` MMIs bracket an upper heated arm of length $L_{\text{arm}} = 6.0\text{ }\mu\text{m}$ ($\Delta\phi_{\text{MZI}} = \frac{2\pi}{\lambda}\Delta n_{\text{eff},1} L_{\text{arm}}$). Output power follows $T_{\text{MZI}} \propto \cos^2(\Delta\phi_{\text{MZI}}/2)$, acting as a wavelength-insensitive master shutter across `1500–1600 nm`.
2. **Stage 2 Interconnect `S-Bend` (`y = -2.50 µm → -4.20 µm`):** Smoothly translates the MZI output down to the lower ring bus with minimum curvature radius $R_{\min} = 4.29\text{ }\mu\text{m} \ge 3.5\text{ }\mu\text{m}$, leaving `5.45 µm` of vertical `SiO2` isolation below the upper `Drop` return highway (`y = +4.20 µm`).
3. **Stage 3 Tunable 4-Port Microring Filter (`(1, 2)` + Heater 2):** Heating the closed racetrack loop ($L_{\text{rt}} = 2\pi R + 2L_x = 34.00\text{ }\mu\text{m}$) by $\Delta T_{\text{ring}}$ adds round-trip phase $\Delta\phi_{\text{ring}} = \frac{2\pi}{\lambda}\Delta n_{\text{eff},2} L_{\text{rt}}$, red-shifting every resonance peak in lockstep. Shifting the comb by half an `FSR` ($\Delta\phi_{\text{ring}} = \pi$) requires a temperature rise set purely by $L_{\text{rt}}$ and silicon's thermo-optic coefficient ($dn_{\text{Si}}/dT = 1.86\times 10^{-4}\text{ K}^{-1}$):

$$\Delta\lambda_{\text{ring}} = \frac{\Delta\phi_{\text{ring}}}{2\pi}\,\text{FSR}, \qquad \Delta T_{\text{ring},\pi}\left(+\frac{\text{FSR}}{2}\right) = \frac{\lambda_0}{2\,(dn_{\text{eff}}/dn_{\text{Si}})\,(dn_{\text{Si}}/dT)\,L_{\text{rt}}} = 122.9\text{ K}$$

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/01_wdm_pic_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/01_wdm_pic_layout_dft.en.png' | relative_url }}" alt="Four-panel full-circuit figure showing (a) multi-layer soi_wdm_switch_filter_pic.gds mask (63.4 x 12.4 um), (b) dual-heater 220 nm SOI cross-section and 3D FSR scaling, (c) active WDM Drop 3D z=0 Re(Ey), and (d) Stage 1 MZI Gate OFF shutter 3D z=0 Re(Ey)" loading="lazy"></a>
<figcaption>(a) Multi-layer soi_wdm_switch_filter_pic.gds layout (63.4 × 12.4 µm): blue (1,0) passive silicon, orange (1,1) MZI phase arm, emerald (1,2) tunable ring core, gold (47,0) dual TiN heaters, and 1.0 µm hatched PML. (b) Dual-heater cross-section and 3D group-index FSR check. (c) Active WDM Drop 3D z = 0 Re(Ey) at 1552.08 nm: light traverses Stage 1 MZI and Stage 2 S-bend (93.2%), builds inside Stage 3 Ring, cancels Through o2 (0.10%), and returns backward (-x) along the 53 µm upper highway out Drop o3 (84.8%). (d) Broadband Gate Shutter Re(Ey) (Δφ_MZI = π): destructive cancellation at the Stage 1 combiner (2.73%) leaves Stage 2 and Stage 3 dark (Drop 0.41%, 23.1 dB ER).</figcaption>
</figure>

### Circuit parameters controlled in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Stage 1 MZI gate phase** | `Δφ_MZI` | **`0` (ON) / `1.0π` (OFF, `+34.8 K` on `120 µm`)** | Switches the entire `1500–1600 nm` WDM bus ON or OFF upstream of the resonator. |
| **Stage 3 ring heater phase** | `Δφ_ring` | **`0.0π, 0.3π, 1.0π` (`0` to `+123 K`)** | Red-shifts the WDM Drop comb; at `1.0π` (`+FSR/2`), swaps Ch-A and Ch-B output ports. |
| **Ring radius, loop & gap** | `R, L_rt, gap` | `R = 3.565 µm`, `L_rt = 34.00 µm`, `gap = 135 nm` | Clears `≥ 3.5 µm` bend and `≥ 130 nm` gap DRC while setting `FSR = 16.92 nm` and `Q = 601`. |
| **Full-PIC 3D FDTD domain** | `S_x × S_y × S_z` | `63.4 × 12.4 × 3.2 µm³` (`20 px/µm`) | Encloses all 5 connected devices and the `53 µm` backward Drop return bus in one 3D grid. |

<h2 id="run">4. Run · How to prompt an AI agent for a full-circuit 3D GDSII simulation</h2>

Scaling 3D FDTD from a single component to a `63.4 µm` multi-component `.gds` circuit requires **PML-safe `Block + Prism` polygon ingestion** and **Yee-aligned `+x / -x` multi-port calibration**. Give your AI coding agent this specification:

```text
Assemble a full-circuit 220 nm SOI WDM switch-filter photonic integrated circuit in gdsfactory connecting
Stage 1 (thermo-optic 1x2/2x1 MMI-MZI gate switch), Stage 2 (routing S-bend), and Stage 3 (tunable 4-port
microring add-drop filter), export soi_wdm_switch_filter_pic.gds, and simulate 4 dual-heater states across
301 C-band wavelengths (1500-1600 nm) in multi-core 3D Meep FDTD (mpirun -np 4).

- Multi-layer GDSII spec (500 x 220 nm Si n = 3.48 in SiO2 n = 1.44; all bends R_min >= 3.5 um, ring gap = 135 nm >= 130 nm DRC):
  * Layer (1,0): passive silicon (MMIs, S-bends, lower Through bus y = -4.20 um, upper Drop highway y = +4.20 um)
  * Layer (1,1): Stage 1 MZI upper heated arm (L_arm = 6.0 um, n = 3.48 + dn_mzi)
  * Layer (1,2): Stage 3 racetrack ring (R = 3.565 um, L_x = 5.80 um, L_rt = 34.00 um, n = 3.48 + dn_ring)
  * Layer (47,0): TiN Heater 1 (MZI) and arcuate TiN Heater 2 (ring)
- Four operating states: (Δφ_MZI, Δφ_ring) = (0, 0), (0, 0.3π), (0, 1.0π [+FSR/2 channel swap]), and (1.0π [MZI Gate OFF], 0)
- Two required full-circuit FDTD rules:
  1. Boolean-union each silicon layer via gdstk.boolean(..., "or") and convert all 1.0 um PML-penetrating bus
     leads (Input o1, Through o2, upper Drop o3 / Add o4) and straight ring coupler arms into exact mp.Block
     objects while slicing only interior bends/tapers into mp.Prism objects (zero prism seams inside PML).
  2. Align bus y-coordinates (-2.50, -4.20, +4.20 um) to exact Yee pixels at 20 px/um, normalize forward ports
     (o2, inter-stage monitor m_mid) with a +x straight reference and backward Drop port o3 (-x) with a -x
     straight reference, and run 185 ct after ring decay so the final dropped wavepacket finishes traversing
     the 53 um upper return bus.
```

### Why those two full-circuit FDTD rules matter physically

1. **Boolean-unioned polygons and zero `Prism` seams inside `PML`:** Slicing an entire chip uniformly into `0.5 µm` prisms places slanted polygon facets inside the `1.0 µm` `PML` absorber; over `25,000+` resonant time steps, off-diagonal subpixel $\varepsilon^{-1}$ averaging at prism seams inside `PML` can trigger late-time numerical divergence. Keeping every `PML`-spanning bus and straight coupler arm as a continuous `mp.Block` makes long full-circuit runs rock-solid.
2. **Return-bus transit buffer (`185 ct`) and inter-stage diagnostic monitor (`m_mid`):** After light couples out of the top of Stage 3 (`x = +23.1 µm`), it still has to travel `~53 µm` left (`n_g × 53 µm ≈ 210 ct`) along the upper highway before crossing Port `o3` (`x = -29.8 µm`). Adding an inter-stage mode monitor `m_mid` between Stage 2 and Stage 3 verifies the cascaded link budget directly inside the same 3D run.

<h2 id="interpret">5. Interpret · Cascaded link budget, +FSR/2 channel swapping, and broadband gate extinction</h2>

End-to-end 3D 220 nm SOI measurements at **Channel `A` (`1552.08 nm`, baseline resonance)** and **Channel `B` (`1561.68 nm`, `+FSR/2` neighbor)** across all 4 dual-heater states (`Loss / Extinction in dB = −10 log10 T`):

| PIC operating state | Dual-heater bias (`Heater 1`, `Heater 2`) | Stage 1+2 bus `m_mid` | Ch-A (`1552.08 nm`) `Drop o3` / `Through o2` | Ch-B (`1561.68 nm`) `Drop o3` / `Through o2` | System routing action |
|---|---|---:|---:|---:|---|
| **State 1: Gate ON · Baseline Ch-A Drop** | `Δφ_MZI = 0`, `Δφ_ring = 0.0π` (`0 K`) | `93.18%` | `84.76%` / `0.47%` | `4.75%` / `84.51%` | **Baseline routing: Ch-A → `Drop o3`, Ch-B → `Through o2`** |
| State 2: Gate ON · Fine WDM Grid Trim | `Δφ_MZI = 0`, `Δφ_ring = 0.3π` (`+36.9 K`) | `92.56%` | `15.27%` / `77.51%` | `5.34%` / `83.78%` | Fine ITU grid trim: comb red-shifts, Ch-A moves to `Through o2` |
| **State 3: Gate ON · `+FSR/2` Channel Swap** | `Δφ_MZI = 0`, `Δφ_ring = 1.0π` (`+123 K`) | `92.76%` | `4.27%` / `88.08%` | `83.01%` / `1.45%` | **Full `+FSR/2` swap: Ch-B → `Drop o3`, Ch-A → `Through o2`** |
| **State 4: Stage 1 MZI Gate OFF (Shutter)** | `Δφ_MZI = 1.0π` (`+34.8 K`), `Δφ_ring = 0` | `2.73%` | `0.41%` / `0.30%` | `0.39%` / `1.97%` | **Broadband Stage 1 MZI shutter across `1500–1600 nm`** |

### Three system-level engineering takeaways

1. **The cascaded 3D link budget closes cleanly (`93.18% × 91.25% = 85.03%`):** In State 1 (`Gate ON, Ring 0 K`), Stage 1 (`MMI-MZI`) plus Stage 2 (`S-bend`) deliver **`93.18%`** into `m_mid` (`91.5%` C-band average), and Stage 3's **`91.25%`** local ring drop yields **`84.76%` (`0.70 dB` total PIC insertion loss)** out Port `o3` with **`0.10%` (`30.0 dB` extinction)** at `Through o2` (`Q = 601`, `FWHM = 2.58 nm`, `FSR = 16.92 nm`).
2. **Heater 2 (`Δφ_ring = 0 → 1.0π`, `+123 K`) swaps WDM channels cleanly without touching Stage 1:** Fine bias (`0.3π`, `+36.9 K`) trims the comb by `+2.86 nm` for ITU grid alignment, while `1.0π` (`+123 K`, `+FSR/2`) extinguishes Channel `A` on `Drop o3` (`84.76% → 4.27%`, **`13.0 dB` contrast**), routes Channel `A` to `Through o2` (**`88.08%`**), and captures **Channel `B` onto `Drop o3` (`83.01%`)**.
3. **Heater 1 (`Δφ_MZI = 1.0π`, `+34.8 K` on `120 µm`) acts as a broadband C-band master shutter:** Switching Stage 1 OFF cancels guided power at `m_mid` down to **`2.73%`**, suppressing Channel `A` `Drop` to **`0.41%` (`23.1 dB` extinction)** and Channel `B` `Through` to **`1.97%` (`16.3 dB` extinction)** across all `6` C-band channels simultaneously.

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. How would you scale this 1-ring switch-filter PIC into a 4-channel reconfigurable WDM demultiplexer?</summary>

Cascade **four Stage 3 microring add-drop filters in series along the shared lower `Through` bus**, staggering their circumferences (or individual `TiN` heater biases) by `FSR / 4` so each ring plucks its assigned channel (`λ1–λ4`) onto a dedicated `Drop` port while passing the remaining channels downstream.

</details>

<details markdown="1"><summary>2. Why is placing an inter-stage mode monitor (m_mid) between Stage 2 and Stage 3 valuable in full-circuit 3D FDTD?</summary>

It partitions end-to-end insertion loss (`o1 → o3`) into **upstream interferometric + bend routing loss (`o1 → m_mid`)** versus **downstream resonator extraction loss (`m_mid → o3`)** in a single run, while simultaneously checking for inter-stage back-reflections (`alpha[..., 1]`).

</details>

<h2 id="reference">7. Downloads · Full-circuit .gds mask, multi-core Python script, and Colab notebook</h2>

Download the complete multi-layer WDM switch-filter PIC `.gds` mask, standalone multi-core 3D Meep script, or launch the interactive Colab notebook:

- **Full-circuit WDM switch-filter PIC GDSII mask (`63.4 × 12.4 µm`, layers `(1,0)/(1,1)/(1,2)/(47,0)`):** [`assets/gds/soi_wdm_switch_filter_pic.gds`]({{ '/assets/gds/soi_wdm_switch_filter_pic.gds' | relative_url }})
- **Google Colab notebook:** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb) · [Download `Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb`]({{ '/notebooks/Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb' | relative_url }})
- **Multi-core MPICH 3D Meep script & saved JSON:** [`code/soi_wdm_switch_filter_pic_gds.py`]({{ '/code/soi_wdm_switch_filter_pic_gds.py' | relative_url }}) · [`assets/meep/34/result.json`]({{ '/assets/meep/34/result.json' | relative_url }})
- **Review earlier Track 6 building blocks:** [29 · S-Bend]({{ '/en/soi-sbend-gds/' | relative_url }}) · [30 · Directional coupler]({{ '/en/soi-directional-coupler-gds/' | relative_url }}) · [31 · 1×2 MMI]({{ '/en/soi-mmi1x2-gds/' | relative_url }}) · [32 · Thermo-optic MZI switch]({{ '/en/soi-mzi-switch-gds/' | relative_url }}) · [33 · Microring add-drop filter]({{ '/en/soi-microring-add-drop-gds/' | relative_url }})
