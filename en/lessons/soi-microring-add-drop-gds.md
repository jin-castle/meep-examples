---
layout: lesson
permalink: /en/soi-microring-add-drop-gds/
lesson_title: "How does a 220 nm SOI microring add-drop filter pluck one resonant wavelength off a bus?"
lesson_summary: "Author a 4-port 220 nm SOI microring add-drop wavelength filter (.gds) in gdsfactory, and sweep bus-to-ring coupling gap (80–155 nm) across 301 C-band wavelengths in multi-core 3D Meep to measure Drop efficiency, Through extinction, FSR, and loaded Q."
lesson_goals:
  - "Explain how 220 nm SOI microring add-drop filters operate inside multi-channel WDM demultiplexers, thermo-optically locked filters, and coupled dual-ring Vernier filters."
  - "Generate a 4-port ring_double .gds mask in gdsfactory and prompt an AI agent for a 3D FDTD gap sweep with direction-matched backward (-x) Drop-port calibration and sub-nanometer spectral sampling."
  - "Read how widening bus-to-ring gap from 80 nm to 155 nm trades channel linewidth (FWHM) against loaded quality factor (Q), Drop peak efficiency, and the >= 130 nm foundry min-gap rule."
lesson_prerequisites: "Chapter 12: Ring resonator Q & FSR · Chapter 30: 220 nm SOI directional coupler"
date: 2026-12-31
title: "Meep Example 33 · 220 nm SOI Microring Add-Drop Filter with gdsfactory: Critical Coupling, FSR & Q in GDSII"
title_en: "Meep Example 33 · 220 nm SOI Microring Add-Drop Filter with gdsfactory: Critical Coupling, FSR & Q in GDSII"
lang: en
translation_key: soi-microring-add-drop-gds
series: meep-examples
part: 33
level: intermediate
runtime: "Multi-core MPICH 3D 220 nm SOI coupling-gap sweep (Meep 1.33.0, 8-core dual cluster)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, microring, ring-resonator, add-drop-filter, wdm]
image: /assets/meep/33/02_microring_results.en.png
excerpt: "Design a 4-port 220 nm SOI microring add-drop filter (.gds) in gdsfactory and sweep bus-to-ring coupling gap (80–155 nm) in 3D Meep to quantify Drop transfer, Through extinction, FSR, and loaded Q."
---
<h2 id="observe">1. Observe · Plucking a single wavelength channel off a crowded silicon bus</h2>

Chapters 30 through 32 split or switched broad `100 nm` telecom bands together. In **wavelength-division multiplexed (WDM)** transceivers, dozens of distinct laser wavelengths (`λ1, λ2, λ3, λ4`) share a single `500 × 220 nm` silicon bus waveguide, and the chip needs a compact wavelength-selective filter that extracts one target channel while letting every other wavelength pass undisturbed. Wrapping a waveguide into a closed loop of circumference $L_{\text{rt}}$ between two parallel buses creates a **4-port microring add-drop filter** that resonates whenever an integer number of wavelengths fits around the loop ($m\lambda = n_{\text{eff}} L_{\text{rt}}$):

- **Multi-channel WDM demultiplexer (Demux) receiver banks:** cascading rings of slightly staggered radii along one input bus drops `λ1–λ4` sequentially into dedicated high-speed `Ge` photodiodes.
- **Thermo-optically wavelength-locked filters and ring modulators:** an integrated `TiN` micro-heater trims ring temperature so the resonance stays locked onto its ITU laser grid despite wafer thickness variations.
- **Series-coupled dual-ring Vernier filters:** coupling two rings of different radii suppresses intermediate resonances to expand free spectral range (`FSR`) and flatten the channel passband.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/00_microring_applications.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/00_microring_applications.en.png' | relative_url }}" alt="Three gdsfactory 220 nm SOI circuits highlighting microring add-drop filters in orange: (a) 4-channel WDM demultiplexer bank feeding Ge photodiodes, (b) TiN heater tunable add-drop ring, and (c) series-coupled dual-ring Vernier filter" loading="eager"></a>
<figcaption>Three real gdsfactory circuits (ring_double, ring_single) highlighting microring add-drop resonators in orange, silicon bus waveguides in deep blue, TiN tuning heaters in gold, and Ge photodiodes in teal.</figcaption>
</figure>

For a foundry-clean `220 nm SOI` racetrack add-drop ring (`R = 3.60 µm ≥ 3.5 µm` bend DRC, `L_x = 5.50 µm`, circumference `L_rt = 33.62 µm`), **how does widening the symmetric bus-to-ring coupling gap `gap` from `80 nm` to `155 nm` control resonant `Drop` efficiency, `Through` notch depth, channel bandwidth (`FWHM`), and loaded quality factor (`Q`)?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/02_microring_results.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/02_microring_results.en.png' | relative_url }}" alt="Two-panel 3D 220 nm SOI microring add-drop chart showing (a) resonant Drop peak and Through residual (%) plus loaded Q versus coupling gap from 80 to 155 nm across the 130 nm foundry DRC boundary, and (b) 1500 to 1600 nm C-band resonant comb spectra" loading="eager"></a>
<figcaption>3D 220 nm SOI results across 301 C-band wavelengths (0.33 nm step, MPICH Meep 1.33.0, R = 3.60 µm, L_x = 5.50 µm). (a) At foundry-safe gap = 135 nm (soi_microring_add_drop.gds, >= 130 nm min-gap rule), the 1542.47 nm resonance routes 91.4% to Drop port o3 and extinguishes Through port o2 to 0.40% (24.0 dB extinction) at Q = 658 (FWHM = 2.35 nm). (b) Across 1500–1600 nm, 6 periodic WDM channels appear spaced by FSR = 17.29 nm.</figcaption>
</figure>

In full 3D Meep FDTD, the foundry-safe **`gap = 135 nm` (`soi_microring_add_drop.gds`)** design routes **`91.44%`** of on-resonance light (`1542.47 nm`) into the upper-left `Drop` port while suppressing the lower-right `Through` port to **`0.40%` (`24.0 dB` extinction)**, and passes **`96.5%`** straight to `Through` half an `FSR` away (`1551.1 nm`).

<h2 id="predict">2. Predict · Which upper port receives the dropped wavelength when you launch +x from bottom-left o1?</h2>

<fieldset class="prediction">
<legend>You inject a +x wave (traveling left to right) into bottom-left Input port o1. At a resonant wavelength, light couples up into the bottom of the ring and circulates around to the top bus waveguide. Does the dropped beam exit top-left port o3 or top-right port o4?</legend>
<label><input type="radio" name="soi-ring-gds-prediction" value="top-left"> Top-left port o3 (traveling -x backward): coupling +x along the bottom of the ring launches a counter-clockwise (CCW) mode whose top straight segment travels right-to-left (-x), phase-matching into the -x mode of the upper bus.</label>
<label><input type="radio" name="soi-ring-gds-prediction" value="top-right"> Top-right port o4 (traveling +x forward), matching the +x launch direction of the input bus.</label>
</fieldset>

**Top-left port `o3` (`-x` backward)** is right. A `+x` wave on the bottom bus couples into the **counter-clockwise (CCW)** circulating mode of the ring (`+x` along the bottom straight, upward around the right arc, and `-x` along the top straight). When that CCW wave couples into the upper bus, momentum conservation (`k_x` phase matching) launches it **right-to-left (`-x`)** out top-left **`Drop` port `o3`**, leaving top-right **`Add` port `o4`** isolated below `0.1%`.

<h2 id="understand">3. Understand · Group-index FSR, symmetric load matching, and loaded Q</h2>

{% include chapter-illustration.html %}

### Why symmetric Add-Drop coupling extinguishes the Through port on resonance

Our `gf.components.ring_double` cell combines two circular `180°` arcs of constant radius $R = 3.60\text{ }\mu\text{m}$ with two straight coupling sections of length $L_x = 5.50\text{ }\mu\text{m}$, giving exact round-trip circumference $L_{\text{rt}} = 2\pi R + 2L_x = 33.62\text{ }\mu\text{m}$. Because effective index varies strongly with wavelength in high-contrast `500 × 220 nm` SOI, channel spacing (**Free Spectral Range, `FSR`**) is governed by the 3D **group index** $n_g = n_{\text{eff}} - \lambda\frac{dn_{\text{eff}}}{d\lambda} = 3.960$ rather than phase index $n_{\text{eff}} = 2.3326$:

$$\text{FSR} = \frac{\lambda_0^2}{n_g\,L_{\text{rt}}} = \frac{(1.55\text{ }\mu\text{m})^2}{3.960 \times 33.62\text{ }\mu\text{m}} = 18.05\text{ nm} \quad (\text{3D Meep measured mean FSR} = 17.29\text{ nm})$$

In a symmetric two-bus Add-Drop ring ($g_{\text{bot}} = g_{\text{top}} = \text{gap}$, so $\kappa_1 = \kappa_2 = \kappa$) with low intrinsic round-trip bending loss ($1 - a^2 \ll \kappa^2$), the upper `Drop` bus acts as a matched load for the lower input bus: on resonance, the wave leaking back into the lower bus interferes $\pi$ out of phase with the direct transmitted wave, cancelling `Through` port `o2` near zero (**critical load coupling**) and transferring power into `Drop` port `o3`. Widening `gap` reduces per-pass power coupling $\kappa^2(\text{gap})$ exponentially, storing light for more round trips and raising the **loaded quality factor $Q_L$**:

$$Q_L = \frac{\lambda_{\text{res}}}{\text{FWHM}} \approx \frac{\pi\,n_g\,L_{\text{rt}}}{\lambda_0\,\kappa^2(\text{gap})}$$

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/01_microring_layout_dft.en.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/01_microring_layout_dft.en.png' | relative_url }}" alt="Four-panel figure showing (a) top view of 4-port soi_microring_add_drop.gds with 1.0 um PML, (b) bus-to-ring coupler cross-section and 3D group-index FSR formula, (c) on-resonance 3D z=0 steady-state Re(Ey), and (d) off-resonance 3D z=0 steady-state Re(Ey)" loading="lazy"></a>
<figcaption>(a) Top view of 4-port soi_microring_add_drop.gds (R = 3.60 µm, L_x = 5.50 µm, gap = 135 nm, 1.0 µm PML). (b) Bus-to-ring coupler cross-section and 3D group-index FSR check. (c) On-resonance 3D z = 0 Re(Ey) at 1542.47 nm showing cavity buildup, 91.4% routing out top-left Drop o3 (-x), and Through cancellation (0.40%). (d) Off-resonance Re(Ey) at 1551.06 nm (+FSR/2) bypassing straight to Through o2 (96.5%).</figcaption>
</figure>

### Design parameters in this study

| Parameter | Symbol | Values tested | What increasing it does |
|---|---|---|---|
| **Bus-to-ring coupling gap** | `gap` | **`80, 105, 135, 155 nm`** | Reduces $\kappa^2$ exponentially, narrowing linewidth (`FWHM`) and raising loaded `Q` and channel selectivity. |
| **Ring bend radius** | `R` | `3.60 µm` (`≥ 3.5 µm` bend DRC) | Lengthens circumference $L_{\text{rt}}$ (shrinking `FSR`) while keeping radiative bend loss negligible. |
| **Straight coupling length** | `L_x` | `5.50 µm` (`L_rt = 33.62 µm`) | Provides strong single-pass coupling even at foundry-safe gaps (`≥ 130 nm`). |
| **SOI core cross-section** | `w × t` | `500 × 220 nm` in `SiO2` | Tightly confines the `TE0` mode (`n_g = 3.960`) around `3.60 µm` bends without higher-order modes. |

<h2 id="run">4. Run · How to prompt an AI agent for a 3D microring gap sweep</h2>

Simulating a 4-port resonator from `.gds` requires **direction-matched normalization for the counter-propagating `-x` Drop port** and **sub-nanometer wavelength sampling plus ring-down decay probing**. Give your AI coding agent this specification:

```text
Author a 4-port 220 nm SOI microring add-drop wavelength filter in gdsfactory (gf.components.ring_double
with circular bends), save each .gds layout, and import it into multi-core 3D Meep FDTD (mpirun -np 4)
to sweep symmetric bus-to-ring coupling gap = [0.080, 0.105, 0.135, 0.155] um across 1500-1600 nm.

- Geometry: 500 x 220 nm silicon core (n = 3.48) in SiO2 (n = 1.44); circular bend radius R = 3.60 um
  (>= 3.5 um foundry bend DRC), straight coupling length L_x = 5.50 um (circumference L_rt = 33.62 um);
  flag the >= 0.130 um (130 nm) foundry min-gap DRC boundary and export gap = 0.135 um as
  soi_microring_add_drop.gds
- Two required simulation rules:
  1. Skip KLayout's $$$CONTEXT_INFO$$$ cell and extend both bottom (Input o1 / Through o2) and top
     (Drop o3 / Add o4) bus waveguides completely through 1.0 um PML. Because a +x input on o1 exits
     top-left Drop port o3 traveling backward (-x), run both +x and -x straight reference waveguides
     so backward eigenmode coefficients alpha[..., 1] at o3 have zero staggered-Yee-grid scale error.
  2. Sample at least 301 wavelengths across 1500-1600 nm (<= 0.33 nm step) to resolve sub-nanometer
     high-Q Lorentzian peaks, and place the stop_when_fields_decayed probe inside the silicon ring core
     (0, +R, 0) rather than at the bus exit so circulating resonant energy rings down completely before
     computing Through/Drop spectra, FWHM, loaded Q, and FSR.
```

### Why those two simulation rules prevent resonator FDTD errors

1. **Direction-matched `-x` reference calibration for Drop port `o3`:** Because the dropped wave travels `-x` (`alpha[..., 1]`), dividing `|alpha_o3_bwd|^2` by a `+x` forward reference (`|alpha_ref_fwd|^2`) on Meep's staggered Yee grid at `20 px/µm` under-reports Drop power by `~22%`. Normalizing `-x` ports against a `-x` straight reference waveguide eliminates the staggered-grid offset completely and agrees with signed Poynting flux (`-get_fluxes`) to `< 0.5%`.
2. **Sub-nanometer spectral grid (`301` points) and in-ring decay probing:** Coarse `5 nm` grids step right over `0.5–1.5 nm` microring resonances, while probing decay on the input bus stops the run after one transit before the cavity has finished ringing out into the `Drop` and `Through` ports.

<h2 id="interpret">5. Interpret · How coupling gap trades passband width against loaded Q</h2>

3D 220 nm SOI measurements on the central resonance nearest `1550 nm` across all `4` coupling gaps (`Loss / Extinction in dB = −10 log10 T`):

| Coupling `gap` | Center `λ_res` | `Drop` peak `o3` (%) | `Through` min `o2` (% / Extinction) | Linewidth `FWHM` | Loaded `Q` | Foundry DRC (`≥ 130 nm`) & regime |
|---:|---:|---:|---:|---:|---:|---|
| `80 nm` | `1543.73 nm` | `97.05%` | `0.02%` (`37.9 dB`) | `7.54 nm` | `205` | Over-coupled wide passband; fails `< 130 nm` min-gap DRC |
| `105 nm` | `1542.95 nm` | `95.26%` | `0.54%` (`22.7 dB`) | `3.72 nm` | `414` | Strong-coupling transition; fails `< 130 nm` min-gap DRC |
| **`135 nm`** | `1542.47 nm` | **`91.44%`** | **`0.40%`** (`24.0 dB`) | `2.35 nm` | **`658`** | **Optimal WDM channel drop (`soi_microring_add_drop.gds`, DRC clean)** |
| `155 nm` | `1542.22 nm` | `73.27%` | `4.26%` (`13.7 dB`) | `1.85 nm` | `834` | High-Q narrowband WDM resonator filter (DRC clean) |

### Three practical engineering takeaways

1. **Tight gaps (`80–105 nm`) violate the `130 nm` foundry min-gap rule and over-broaden the channel:** At `gap = 80 nm`, heavy bus coupling widens the passband to **`7.54 nm` (`Q = 205`)**, spanning `43%` of the `17.29 nm` `FSR` and degrading adjacent-channel WDM isolation.
2. **`gap = 135 nm` (`soi_microring_add_drop.gds`) balances foundry DRC safety with high Drop transfer and deep Through extinction:** Clearing `≥ 130 nm` lithography rules, it delivers **`91.44%`** (`0.389 dB` drop insertion loss) at `1542.47 nm`, suppresses `Through` to **`0.40%` (`24.0 dB` extinction)**, and achieves **`FWHM = 2.35 nm` (`Q = 658`, finesse `7.4`)**.
3. **Widening the gap to `155 nm` enters the high-Q narrowband regime (`Q = 658 -> 834`):** At `gap = 155 nm`, linewidth sharpens to **`1.85 nm`**, while longer cavity dwell time makes small round-trip bend/grid loss slightly more visible (`73.27%` Drop peak). Measured mean **`FSR = 17.29 nm`** matches 3D group-index theory (`18.05 nm` from `n_g = 3.960`) cleanly across all `6` C-band channels.

<h2 id="check">6. Check · Quick review questions</h2>

<details markdown="1"><summary>1. How would you halve the Free Spectral Range (from 17.3 nm to ~8.6 nm) to pack twice as many WDM channels into the C-band?</summary>

**Double the ring round-trip circumference $L_{\text{rt}}$** (for example by increasing radius $R$ or straight section $L_x$), since $\text{FSR} = \lambda^2 / (n_g L_{\text{rt}})$ scales inversely with optical path length.

</details>

<details markdown="1"><summary>2. If you remove the upper Drop bus waveguide (leaving a 1-bus All-Pass ring at the same gap = 135 nm), will Through transmission still dip near 0% on resonance?</summary>

No. In our two-bus Add-Drop filter, out-coupling into the upper `Drop` bus ($\kappa_2^2$) balances input coupling ($\kappa_1^2$) to extinguish `Through`. Removing the `Drop` bus leaves an over-coupled low-loss All-Pass ring ($\kappa_1^2 \gg 1 - a^2$), where nearly `100%` of the light exits `Through` with a steep $2\pi$ resonant phase shift.

</details>

<h2 id="reference">7. Downloads · .gds layout, multi-core Python script, and Colab notebook</h2>

Download the foundry-clean 4-port microring add-drop `.gds` mask, standalone multi-core 3D Meep script, or open the Colab notebook:

- **Foundry-clean microring add-drop GDSII layout (`R = 3.60 µm, L_x = 5.50 µm, gap = 135 nm`):** [`assets/gds/soi_microring_add_drop.gds`]({{ '/assets/gds/soi_microring_add_drop.gds' | relative_url }})
- **Google Colab notebook:** [Open in Google Colab ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_05_SOI_Microring_Add_Drop_GDS.ipynb) · [Download `Track6_05_SOI_Microring_Add_Drop_GDS.ipynb`]({{ '/notebooks/Track6_05_SOI_Microring_Add_Drop_GDS.ipynb' | relative_url }})
- **Multi-core MPICH 3D Meep script & saved JSON:** [`code/soi_microring_add_drop_gds.py`]({{ '/code/soi_microring_add_drop_gds.py' | relative_url }}) · [`assets/meep/33/result.json`]({{ '/assets/meep/33/result.json' | relative_url }})
- **Further reading:** [32 · 220 nm SOI thermo-optic MZI switch]({{ '/en/soi-mzi-switch-gds/' | relative_url }}) · [30 · 220 nm SOI directional coupler]({{ '/en/soi-directional-coupler-gds/' | relative_url }}) · [12 · Ring resonator Harminv, Q & FSR]({{ '/en/ring-resonator/' | relative_url }}) · [gdsfactory documentation](https://gdsfactory.github.io/gdsfactory/)
