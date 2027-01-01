# meep-examples

Meep (FDTD) 공식 예제 해설 시리즈 — 입문자용. 사이트: https://jin-castle.github.io/meep-examples/ · 영문 블로그 시리즈 (31편): https://materialagenteer.tistory.com/category/Open-Source%20Simulations

A beginner-friendly walkthrough of the official [Meep](https://meep.readthedocs.io/) examples, ordered like a 10-week applied-electromagnetics course (post number = week − 1; weeks 2–10 → posts 01–09), followed by season 2 (posts 10–16: the journey of a point source, from a mirror to light extraction and the far field).
Full Korean and English editions, with shared scientific results and English code comments. Published numerical results retain their execution records; new lessons can reuse those saved runs with explicit source hashes. The current catalog has 30 numbered examples and two topic pages. Numbers reserved by earlier posts are retained.

| # | Post | Script | Key numbers (Meep 1.33.0) |
|---|------|--------|---------------------------|
| 01 | Point source와 line source — 파원 배치, 펄스 시각 t0, flux box로 보는 방향 분포 | `code/point_line_source.py` | point: 0.25 per side; 3 µm line: 0.92 through the two facing sides |
| 02 | 경계 조건과 PML — 반사 경계, PML, Absorber를 같은 잣대로 재기 | `code/boundary_pml.py` | reflection: no layer 1.0, Absorber 1 µm 1.9e-2, PML 1 µm 4.5e-4 |
| 03 | Reference run 빼기 — incident·total·scattered field, R·T·S 수지, 산란 단면적 | `code/reference_subtraction.py` | Fresnel to 1.6e-4; cylinder R+T+S = 0.999, Q_sca 2.515 vs 2D Mie 2.513 |
| 04 | Straight waveguide와 guided mode — MPB n_eff, EigenModeSource, modal transmission | `code/straight_waveguide.py` | T = 1.0000, R = 8e-6; three guided TE modes (n_eff 3.15 / 2.59 / 1.45) |
| 05 | Bent waveguide와 radius trade-off — 2-run flux 정규화, sharp bend 기준값, radius sweep | `code/bend90.py` | sharp: T = 0.20, R = 0.22, radiated = 0.58; T = 0.91 at R = 0.35 µm, 0.99 at 0.70 µm |
| 06 | Binary grating과 diffraction order — grating equation, 차수별 효율, duty cycle이 만드는 위상 | `code/binary_grating.py` | m=0 0.759, m=±1 0.088, T+R 0.999; duty-cycle phase span 0.09/0.23 × 2π; finite grating beam 35.2° (eq. 36.6°) |
| 07 | Metalens의 meta-atom과 phase library — 폭 하나로 위상을 돌리고, 4단계로 빛을 꺾고, 어디서 설계가 틀어지는가 | `code/meta_atom.py` | library span 1.10 × 2π; 4-level supercell +1 order 0.514 = 63 % of the blazed bound; 40-atom array peaks at 58.5° |
| 08 | Metagrating inverse design — forward, adjoint, gradient, 검증의 4단계 계약 | `code/metagrating_inverse.py` | gradient gate PASS (0.7 / 0.1 / 0.06 %); MMA x5: +1 order 0.496 → 0.623 in a fresh run (61 → 77 % of the bound) |
| 09 | Waveguide bend inverse design — 자유 설계 영역과 출력 포트 mode power | `code/bend_inverse.py` | gate PASS (0.00 / 0.00 / 0.01 %); MMA x5: output mode-1 transmission 0.015 → 0.780 in a fresh run (0.639 at twice the resolution); 119 / 121 pixels still grey |
| 10 | 점광원의 3D 방사 패턴 — Bloch 1D run 묶음과 PEC 거울의 image dipole | `code/dipole_pattern_3d.py` | x-dipole 3D pattern from 240 1D Bloch runs: 0.22 % vs analytic; dipole above a PEC mirror: image-dipole near2far 0.66 % (5 lobes), 1D Bloch 6.8 % below the glancing limit |
| 11 | 두 거울 사이의 점광원 — LDOS와 Purcell 인자 | `code/cavity_ldos.py` | planar cavity Purcell factor vs Abram Eq. 7: median 0.94 % away from the modal cutoffs (cyl), 3D check 2.3 / 0.9 %; metal box: dft_ldos = 0.81–0.89 of 2Q/(πωV), under-converged 0.72 when the run is capped |
| 12 | 빛을 가두는 고리 — Harminv, Q, FSR, solve_cw 교차검증 | `code/ring_resonator.py` | three Ez modes at 0.118 / 0.147 / 0.176 (Q 81 / 317 / 1675 at res 10, tutorial values); FSR 0.029 → n_g 3.69; m = 3 / 4 / 5; solve_cw vs time-domain DFT 0.40 % |
| 13 | 회전 대칭으로 3D를 계산하기 — cylindrical 좌표, m 급수, on/off-axis 쌍극자, 디스크 방사 | `code/cylindrical_dipole.py` | on-axis dipoles 0.43 / 0.46 % vs sin² / cos²; off-axis dipole as m = 0..8, 0.63 %; post-12 ring per m within 0.1 % in f; disc near/far gap 7.43 % → 6.41 % with a larger cell |
| 14 | 박막 속 점광원, 공기로 나오는 몫 — 광추출 효율, LDOS 정규화, kz 적분, CYL 대 3D | `code/extraction_efficiency.py` | layer on a mirror: 0.323 at mid-height (cyl, res 80), 0.52 → 0.09 with height; off-axis m series: official stop 0.632 vs 0.362 summed to m = 60; cleaved facet: 22.4 % from 76 kz runs |
| 16 | 셀 밖 초점 — cylindrical near2far와 이진 위상 영역판 | `code/zone_plate_near2far.py` | N=25/50/100 focus 199.8–199.9 µm; first-zero radius within 5% of scalar theory |
| 17 | 원하는 방향의 평면파 — 위상, Bloch 경계, 파수 검산 | `code/oblique_plane_wave.py` | four directions: max angle error 0.0614°, max wavevector-magnitude relative error 0.163%; no convergence claim |
| 18 | 입사각과 편광 — P 편광 Fresnel 반사, Brewster 각, 해상도 | `code/angular_reflectance.py` | max absolute R error 0.06350 → 0.01395 → 0.003398 (res 50/100/200); grazing power residual 1.45% |
| 20 | 분산 재료 — 석영 반사 검산과 Lorentz 모드 진단 | `code/dispersive_quartz.py`, `code/material_dispersion.py` | quartz max absolute R error 1.678e-4; simple real-frequency Lorentz estimate misses 1% target (max 37.2%) |
| 19 | 유한 폭 Gaussian 빔 — 계면의 위상과 굴절 방향 | `code/gaussian_beam.py` | archived phase-fit angle 50.66184° vs Snell 50.35389°; no normalized R/T or waist-convergence claim |
| 21 | 편광 격자 — 회전 광축과 차수별 전력 | `code/polarization_grating.py` | circular ±1 selected order 0.94294 of incident power; linear-sweep aggregate inconclusive |
| 25 | 흡수 전력 — 체적 적분과 안쪽 flux | `code/absorbed_power.py` | volume/boundary discrepancy 3.6556% → 0.9717% → 0.2494%; larger-box check misses 2% target |
| 26 | 광결정 결함 공진기 — Harminv와 좁은 투과 공진 | `code/photonic_crystal_cavity.py` | N=3 Q 372.408 vs Lorentz fit 370.395; dense T peak 0.92843; tutorial Q=8750 not reproduced |
| 27 | 모드 분해 — 기준장 차감과 flux 진단 | `code/mode_decomposition.py` | res-50 reflected flux becomes negative; refinement-gap test fails; no validated adiabatic-efficiency claim |
| 28 | 평행 도파로의 광력 — Maxwell 응력과 모드 미분 | `code/parallel_waveguide_force.py`, `code/parallel_waveguide_mpb.py` | fixed-k and fixed-ω curves compared separately; symmetric/antisymmetric modal forces |
| 29 | 220 nm SOI S-Bend와 GDSII 라운드트립 — gdsfactory 5-레이어 `.gds`, Meep 2D/3D · JAX `fdtdx` 교차검증 | `code/soi_sbend_gds.py`, `code/soi_sbend_fdtdx.py` | L = 8 µm (`soi_sbend.gds`, R_min = 6.67 µm): 2D IL 0.0060 dB, 3D Meep IL 0.0012 dB (RL 41.6 dB); L = 2 µm: 3D Meep 1.469 dB vs fdtdx 1.645 dB; port-truncated facet RL 10.98 dB |
| 30 | 220 nm SOI 방향성 결합기와 GDSII — gdsfactory 4-포트 `.gds` (`gap = 150 nm`), 3D `50:50` 분기 및 S-Bend 사전 결합 | `code/soi_directional_coupler_gds.py` | L_c = 9.7 µm (`soi_directional_coupler_5050.gds`, R_min = 7.67 µm): 3D Through 49.53% / Cross 49.55% (EL 0.040 dB); L_c = 0 µm S-bend pre-coupling 2.41%; L_c = 22.0 µm full crossover 98.97% |
| 31 | 220 nm SOI 1×2 MMI 분배기와 GDSII — gdsfactory 테이퍼·팬아웃 `.gds` (`W_mmi = 2.50 µm`), 3D 자기결상 및 C-band 평탄도 | `code/soi_mmi1x2_gds.py` | L_mmi = 5.5 µm (`soi_mmi1x2_5050.gds`, R_min = 6.31 µm): 3D o2 48.97% / o3 48.97% (EL 0.090 dB, 1500–1600 nm flat 47.7–49.3%); L_mmi = 11.5 µm center re-focus dip 15.84% |
| 32 | 220 nm SOI 열광학 MZI 스위치와 GDSII — gdsfactory 다층 `.gds` (`1×2` MMI + `TiN` 히터 팔), 3D `0–2π` 스위칭 및 광대역 소광비 | `code/soi_mzi_switch_gds.py` | `soi_mzi_switch.gds` (R_min = 5.44 µm): 3D ON (Δφ=0) 91.56% (IL 0.383 dB) -> OFF (Δφ=π, +33.5 K on 120 µm) 0.92% (ER 20.0 dB, C-band ON 86.1–93.0%) |
| 33 | 220 nm SOI 마이크로링 Add-Drop 필터와 GDSII — gdsfactory 4-포트 `.gds` (`R = 3.60 µm, L_x = 5.50 µm`), 3D 결합 간격 스윕·임계 결합·FSR·Q | `code/soi_microring_add_drop_gds.py` | gap = 135 nm (`soi_microring_add_drop.gds`): 3D Drop 91.44% / Through 0.40% (Ext 24.0 dB, FWHM 2.35 nm, Q = 658, FSR = 17.29 nm vs theory 18.05 nm); gap = 155 nm Q = 834 |
| 34 | 전체 회로 220 nm SOI WDM 스위치-필터 PIC와 GDSII — 다중 소자 `.gds` (`63.4 × 12.4 µm`, MZI 게이트 + S-Bend + 가변 링), 3D 전체 회로 링크 버짓·`+FSR/2` 스왑 | `code/soi_wdm_switch_filter_pic_gds.py` | `soi_wdm_switch_filter_pic.gds`: Stage 1+2 93.18% -> Full-PIC Ch-A Drop 84.76% (`Q = 601`, `FSR = 16.92 nm`); `+FSR/2` Swap (`+123 K`): Ch-B Drop 83.01% / Ch-A Through 88.08%; MZI Gate OFF: 0.41% (`23.1 dB` ER) |
| topic | Metalens 위상 지도와 PB 위상 — 이상적 렌즈 위상, 2π 접기, 격자 샘플링 (`/metalens/`) | `code/metalens_*.py` (numpy, no Meep) | 1D scalar check: sampled PB phase focuses with FWHM 499 nm vs 493 nm for the continuous ideal phase (peak 0.95); the opposite circular polarization diverges |

## Learning routes

- Incident-wave branch: 01–03 → **17 plane waves → 18 angular reflection**, then revisit 06–07 with angle and polarization in mind.
- Material branch: 03 → **20 dispersion** → 07 / 11 / 14, distinguishing validated quartz reflectance from an unresolved Lorentz-mode estimate.
- Emission branch: 10 → 11 → 12 → 13 → 14 → 16, from radiation and resonances to extraction and a far-field focus.
- Guided diagnostics: 04 → **27 modal power**; 12 → **26 defect cavity** → 28 optical force.
- Finite-beam branch: 17 / 18 → **19 Gaussian beam**; material/polarization branch: 06 / 18 / 20 → **21 polarization grating**.
- Absorption branch: 03 / 20 → **25 absorbed power**, with volume and boundary measurements kept separate.

17/18/19/20/21/25/26/27 use the same seven-step bilingual lesson structure, four illustration variants and pauseable, reduced-motion-aware intro loops. Their intros are explicitly labelled analytic concept animations; saved Meep plots and JSON/NPZ files remain separate.

## English Tutorial Blog Series (Track 1–6 · 31 Tutorials)

Step-by-step English walkthroughs with top time-domain wave animations (GIFs), simulation layout schematics, standalone Meep 1.33.0 Python scripts, and verified benchmark charts are published on [Material Agenteer — Open-Source Simulations](https://materialagenteer.tistory.com/category/Open-Source%20Simulations):

| Track & Part | English Tutorial (Material Agenteer Blog) | Repo Lesson & Script |
|---|---|---|
| **Track 1 · 01** | [Silicon Waveguide FDTD in Meep: A First Python Simulation](https://materialagenteer.tistory.com/entry/Silicon-Waveguide-FDTD-in-Meep-A-First-Python-Simulation) | `#04` · `code/straight_waveguide.py` |
| **Track 1 · 02** | [Simulate a 90° Silicon Waveguide Bend in Meep FDTD](https://materialagenteer.tistory.com/entry/Simulate-a-90%C2%B0-Silicon-Waveguide-Bend-in-Meep-FDTD) | `#05` · `code/bend90.py` |
| **Track 1 · 03** | [Mode Decomposition vs. Flux in Meep: Where Did the Power Go?](https://materialagenteer.tistory.com/entry/Mode-Decomposition-vs-Flux-in-Meep-Where-Did-the-Power-Go) | `#27` · `code/mode_decomposition.py` |
| **Track 1 · 04** | [Simulate a Ring Resonator in Meep: Resonance, Q, and FSR](https://materialagenteer.tistory.com/entry/Simulate-a-Ring-Resonator-in-Meep-Resonance-Q-and-FSR) | `#12` · `code/ring_resonator.py` |
| **Track 1 · 05** | [Photonic Crystal Cavity in Meep: How to Measure a High Q](https://materialagenteer.tistory.com/entry/Photonic-Crystal-Cavity-in-Meep-How-to-Measure-a-High-Q) | `#26` · `code/photonic_crystal_cavity.py` |
| **Track 1 · 06** | [Optical Force Between Parallel Waveguides in Meep: When Light Pulls or Pushes](https://materialagenteer.tistory.com/entry/Optical-Force-Between-Parallel-Waveguides-in-Meep-When-Light-Pulls-or-Pushes) | `#28` · `code/parallel_waveguide_force.py` |
| **Track 2 · 01** | [Point and Line Sources in Meep FDTD: Where Does the Light Go?](https://materialagenteer.tistory.com/entry/Point-and-Line-Sources-in-Meep-FDTD-Where-Does-the-Light-Go) | `#01` · `code/point_line_source.py` |
| **Track 2 · 02** | [PML in Meep FDTD: How to Spot Boundary Reflections](https://materialagenteer.tistory.com/entry/PML-in-Meep-FDTD-How-to-Spot-Boundary-Reflections) | `#02` · `code/boundary_pml.py` |
| **Track 2 · 03** | [Reflection and Scattering in Meep: The Two-Run Method](https://materialagenteer.tistory.com/entry/Reflection-and-Scattering-in-Meep-The-Two-Run-Method) | `#03` · `code/reference_subtraction.py` |
| **Track 2 · 04** | [Brewster Angle in Meep FDTD: Check It with Fresnel Reflection](https://materialagenteer.tistory.com/entry/Brewster-Angle-in-Meep-FDTD-Check-It-with-Fresnel-Reflection) | `#18` · `code/angular_reflectance.py` |
| **Track 2 · 05** | [Material Dispersion in Meep: From Refractive Index to Reflectance](https://materialagenteer.tistory.com/entry/Material-Dispersion-in-Meep-From-Refractive-Index-to-Reflectance) | `#20` · `code/dispersive_quartz.py` |
| **Track 2 · 06** | [How to Measure Absorbed Power in Meep FDTD](https://materialagenteer.tistory.com/entry/How-to-Measure-Absorbed-Power-in-Meep-FDTD) | `#25` · `code/absorbed_power.py` |
| **Track 2 · 07** | [Launch an Oblique Plane Wave in Meep: Check Its Angle](https://materialagenteer.tistory.com/entry/Launch-an-Oblique-Plane-Wave-in-Meep-Check-Its-Angle) | `#17` · `code/oblique_plane_wave.py` |
| **Track 2 · 08** | [Gaussian Beams in Meep: Refraction at the Critical Angle](https://materialagenteer.tistory.com/entry/Gaussian-Beams-in-Meep-Refraction-at-the-Critical-Angle) | `#19` · `code/gaussian_beam.py` |
| **Track 2 · 09** | [Beam Lab in Meep: Compare Gaussian, Vortex and Airy Beams](https://materialagenteer.tistory.com/entry/Beam-Lab-in-Meep-Compare-Gaussian-Vortex-and-Airy-Beams) | `Beam Lab` · `code/beam_lab/run.py` |
| **Track 3 · 01** | [Binary Grating FDTD in Meep: Diffraction Orders and Duty Cycle](https://materialagenteer.tistory.com/entry/Binary-Grating-FDTD-in-Meep-Diffraction-Orders-and-Duty-Cycle) | `#06` · `code/binary_grating.py` |
| **Track 3 · 02** | [Near-to-Far Field in Meep: Find a Focus Outside the FDTD Cell](https://materialagenteer.tistory.com/entry/Near-to-Far-Field-in-Meep-Find-a-Focus-Outside-the-FDTD-Cell) | `#16` · `code/zone_plate_near2far.py` |
| **Track 3 · 03** | [Build a Meta-Atom Phase Library in Meep](https://materialagenteer.tistory.com/entry/Build-a-Meta-Atom-Phase-Library-in-Meep) | `#07` · `code/meta_atom.py` |
| **Track 3 · 04** | [Polarization Grating in Meep FDTD: Switch the Diffraction Direction](https://materialagenteer.tistory.com/entry/Polarization-Grating-in-Meep-FDTD-Switch-the-Diffraction-Direction) | `#21` · `code/polarization_grating.py` |
| **Track 4 · 01** | [Inverse Design a 90° Waveguide Bend in Meep](https://materialagenteer.tistory.com/entry/Inverse-Design-a-90%C2%B0-Waveguide-Bend-in-Meep) | `#09` · `code/bend_inverse.py` |
| **Track 4 · 02** | [Inverse Design a Metagrating in Meep: Target One Diffraction Order](https://materialagenteer.tistory.com/entry/Inverse-Design-a-Metagrating-in-Meep-Target-One-Diffraction-Order) | `#08` · `code/metagrating_inverse.py` |
| **Track 5 · 01** | [Dipole Radiation Patterns in Meep: From Angle Sweeps to Near-to-Far Fields](https://materialagenteer.tistory.com/entry/Dipole-Radiation-Patterns-in-Meep-From-Angle-Sweeps-to-Near-to-Far-Fields) | `#10` · `code/dipole_pattern_3d.py` |
| **Track 5 · 02** | [LDOS and the Purcell Factor in Meep: How a Cavity Changes Emission](https://materialagenteer.tistory.com/entry/LDOS-and-the-Purcell-Factor-in-Meep-How-a-Cavity-Changes-Emission) | `#11` · `code/cavity_ldos.py` |
| **Track 5 · 03** | [Cylindrical Coordinates in Meep: Model On-Axis and Off-Axis Dipoles](https://materialagenteer.tistory.com/entry/Cylindrical-Coordinates-in-Meep-Model-On-Axis-and-Off-Axis-Dipoles) | `#13` · `code/cylindrical_dipole.py` |
| **Track 5 · 04** | [Light Extraction Efficiency in Meep: How Much Dipole Power Reaches Air?](https://materialagenteer.tistory.com/entry/Light-Extraction-Efficiency-in-Meep-How-Much-Dipole-Power-Reaches-Air) | `#14` · `code/extraction_efficiency.py` |
| **Track 6 · 01** | [220 nm SOI S-Bend in Meep and gdsfactory: From GDSII Layout to 3D S-Parameters](https://materialagenteer.tistory.com/entry/220-nm-SOI-S-Bend-in-Meep-and-gdsfactory-From-GDSII-Layout-to-3D-S-Parameters) | `#29` · `code/soi_sbend_gds.py` · `assets/gds/soi_sbend.gds` |
| **Track 6 · 02** | [220 nm SOI Directional Coupler in Meep and gdsfactory: Design a 50:50 Splitter in GDSII](https://materialagenteer.tistory.com/entry/220-nm-SOI-Directional-Coupler-in-Meep-and-gdsfactory-Design-a-5050-Splitter-in-GDSII) | `#30` · `code/soi_directional_coupler_gds.py` · `assets/gds/soi_directional_coupler_5050.gds` |
| **Track 6 · 03** | [220 nm SOI 1x2 MMI Splitter in Meep and gdsfactory: Wideband 50:50 Splitting in GDSII](https://materialagenteer.tistory.com/entry/220-nm-SOI-1x2-MMI-Splitter-in-Meep-and-gdsfactory-Wideband-5050-Splitting-in-GDSII) | `#31` · `code/soi_mmi1x2_gds.py` · `assets/gds/soi_mmi1x2_5050.gds` |
| **Track 6 · 04** | [220 nm SOI Mach-Zehnder Switch in Meep and gdsfactory: Thermo-Optic Phase Switching in GDSII](https://materialagenteer.tistory.com/entry/220-nm-SOI-Mach-Zehnder-Switch-in-Meep-and-gdsfactory-Thermo-Optic-Phase-Switching-in-GDSII) | `#32` · `code/soi_mzi_switch_gds.py` · `assets/gds/soi_mzi_switch.gds` |
| **Track 6 · 05** | [220 nm SOI Microring Add-Drop Filter in Meep and gdsfactory: Critical Coupling, FSR, and Q in GDSII](https://materialagenteer.tistory.com/entry/220-nm-SOI-Microring-Add-Drop-Filter-in-Meep-and-gdsfactory-Critical-Coupling-FSR-and-Q-in-GDSII) | `#33` · `code/soi_microring_add_drop_gds.py` · `assets/gds/soi_microring_add_drop.gds` |
| **Track 6 · 06** | [Full-Circuit 220 nm SOI WDM Switch-Filter PIC in Meep and gdsfactory: 3D FDTD Simulation of a Multi-Component GDSII Circuit](https://materialagenteer.tistory.com/entry/Full-Circuit-220-nm-SOI-WDM-Switch-Filter-PIC-in-Meep-and-gdsfactory-3D-FDTD-Simulation-of-a-Multi-Component-GDSII-Circuit) | `#34` · `code/soi_wdm_switch_filter_pic_gds.py` · `assets/gds/soi_wdm_switch_filter_pic.gds` |

## Beam Lab

The [Beam Lab lesson](https://jin-castle.github.io/meep-examples/optical-beams/)
uses newly written source profiles, Meep controls and analysis in
[`code/beam_lab/`](code/beam_lab/). Its parameter studies compare Gaussian beams
at interfaces with curvature 0 and ±0.1, Laguerre–Gaussian charges +2 and −2,
and finite-energy Airy profiles with apodization 0.08 and 0.2. The new experiment
data and figures come from this implementation, which does not import the
vendored `optbeam` package or the earlier reproduction wrappers.
Daniel Kotik and Jörg Götte's
[Optical-beams-MEEP](https://danielkotik.github.io/Optical-beams-MEEP/) is a
reference for visual presentation and beam topics; the
[Meep Python interface](https://meep.readthedocs.io/en/latest/Python_User_Interface/)
documents the simulation API.

The earlier original-code runs, native-grid Blender scene and moving 3D vortex
remain available in the [reproduction archive](https://jin-castle.github.io/meep-examples/optical-beams/archive/)
([English](https://jin-castle.github.io/meep-examples/en/optical-beams/archive/)).
Those results retain their original provenance and are not relabeled as Beam Lab
calculations. Their sources, MIT notice, execution commands and wrappers remain in
[`code/optical_beams/`](code/optical_beams/), with results and provenance under
`assets/meep/optical-beams/`. The archive comparison's left panel is an attributed
upstream image. Archived software citation: Optical-beams-MEEP v2.1.2,
[doi:10.5281/zenodo.5211251](https://doi.org/10.5281/zenodo.5211251).

The inverse-bend DFT scene, phase playback and captures use opaque RdBu fields
with black waveguide outlines. Metalens intensity panels use a black-to-hot map;
its model remains the original 1D scalar angular-spectrum calculation.

## Run a script

```bash
conda install -c conda-forge pymeep
cd code
python point_line_source.py    # ~20 s, writes ../assets/01/ (incl. 2 GIFs)
python boundary_pml.py         # ~10 s, writes ../assets/02/
python reference_subtraction.py # ~30 s, writes ../assets/03/
python straight_waveguide.py   # ~3 min (incl. GIF) (baseline + convergence), writes ../assets/04/
python bend90.py               # ~2 min (incl. GIFs) (sharp + radius sweep + convergence), writes ../assets/05/
python binary_grating.py       # ~30 s, writes ../assets/06/
python meta_atom.py            # ~35 s, writes ../assets/07/
python metagrating_inverse.py  # ~50 s (meep.adjoint + nlopt), writes ../assets/08/
python bend_inverse.py         # ~30 s (meep.adjoint + nlopt), writes ../assets/09/
python dipole_pattern_3d.py    # ~4.5 min (240 1D runs + 2D near2far), writes ../assets/10/
python cavity_ldos.py          # ~7 min (cyl sweep + 3D + Harminv/dft_ldos), writes ../assets/11/
mpirun -np 4 python ring_resonator.py   # ~4 min (Harminv x3 res, mode images, solve_cw), writes ../assets/12/
mpirun -np 4 python cylindrical_dipole.py   # ~8 min (cylindrical m runs, disc), writes ../assets/13/
mpirun -np 4 python extraction_efficiency.py   # ~77 min (m series to 60 dominates), writes ../assets/14/
```

`code/blogfig.py` holds the shared figure helpers (annotated layout with code-step badges, field maps with the structure outlined, source waveform/spectrum, spectra in nm, snapshot grids, and GIF animations via `record_frames` + `animate_fields`).

Additional standalone commands (saved-run reproduction; these are not required to build the site):

```bash
python code/oblique_plane_wave.py --help
python code/angular_reflectance.py --help
python code/dispersive_quartz.py --help
python code/material_dispersion.py --help
python code/gaussian_beam.py --help
python code/polarization_grating.py --help
python code/absorbed_power.py --help
python code/photonic_crystal_cavity.py --help
python code/mode_decomposition.py --help
python _tools/draw-curriculum.py 19 21 25 26 27 --videos  # analytic concept PNGs and MP4s; Matplotlib + FFmpeg
```

## Sources, contributions and reuse

Maintained and edited by [jin-castle](https://github.com/jin-castle), with AI-assisted
code, translation and illustration workflows. The bilingual
[권리 및 라이선스](https://jin-castle.github.io/meep-examples/rights-and-licenses/) /
[Rights & Licenses](https://jin-castle.github.io/meep-examples/en/rights-and-licenses/)
pages distinguish upstream examples, project additions, computed figures and AI
illustrations. Each lesson/topic also links its sources and added experiments.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream notices and the
chapter-to-source inventory; `_data/sources.json` drives the bilingual site inventory.
No new repository-wide code license is granted. Upstream/file-specific licenses
take precedence. Reorganizing or modifying upstream code does not remove its
license obligations. Original protectable editorial contributions are reserved
unless separately licensed; this does not restrict third-party permissions or
statutory exceptions, or assert exclusive copyright over entire AI outputs.

## Site configuration

Private visitor and Google Search reports are described in [ANALYTICS.md](ANALYTICS.md).
GA4 loads only after visitor consent; bilingual privacy pages and footer settings
explain the choice. The public site does not publish dashboard data.

Jekyll + minima, built by GitHub Pages. Math via MathJax. Korean posts are in `_posts/`; English lessons and topics are in `en/`. Use [한국어](https://jin-castle.github.io/meep-examples/) or [English](https://jin-castle.github.io/meep-examples/en/) and select System, Light or Dark in the header. Language switches preserve the corresponding page and section; theme choices persist when browser storage is available.

Each chapter concept illustration (01–14, 16 and 28 generated/edited as recorded in the manifest; 17/18/19/20/21/25/26/27 drawn by `_tools/draw-curriculum.py`) has four explicit PNG exports in `assets/illustrations/`: `XX.ko.light.png`, `XX.ko.dark.png`, `XX.en.light.png`, and `XX.en.dark.png`. The catalog and “Understand the principle” sections share these assets. `manifest.json` records prompts, dimensions and hashes. Numerical figures remain in `assets/meep/NN/` with their original pixels and color scales; theme changes do not invert or generatively edit them.
