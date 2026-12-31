"""Meep Example 32 (Track 6 · Part 04): 220 nm SOI Thermo-Optic MZI Phase Switch from GDSII.

Multi-Core MPICH Execution (Mandatory Default):
  Single 4-core P-core job:
    MEEP_CORES=0-3 /home/bgs43/.local/bin/meep-mpi4 code/soi_mzi_switch_gds.py

Workflow:
1. Author a wideband 220 nm SOI Mach-Zehnder Interferometer (MZI) thermo-optic switch in `gdsfactory`
   by combining:
   - Input 1x2 MMI splitter & output 2x1 MMI combiner from Part 03 (`W_mmi = 2.50 um, L_mmi = 5.50 um,
     W_taper = 1.00 um, L_taper = 6.00 um, gap_mmi = 0.25 um`),
   - Four foundry DRC-clean S-bends from Part 01 (`dx = 4.80 um` fanning to `y = +/-1.45 um`,
     `R_min = 5.44 um >= 3.50 um` foundry rule, `2.40 um` edge-to-edge arm isolation gap),
   - Two `L_arm = 12.00 um` parallel `500 x 220 nm` silicon phase-shifter arms: lower reference arm on
     GDS layer `(1, 0)` (`n_Si = 3.48`) and upper heated arm on GDS layer `(1, 1)` (`n_Si + delta_n_Si`)
     overlaid with a `TiN` thermo-optic micro-heater & contact pads on GDS layer `(47, 0)`.
2. Ingest exact `.gds` polygons via `gdstk` (`0.5 um` x-slicing) into 4-core MPICH 3D Meep 1.33.0
   (`resolution = 20`, `Mirror(Z, +1)` + `Mirror(Y, -1)` on unheated symmetric states), solve exact 3D
   `dn_eff / dn_Si` to calibrate `delta_n_Si(pi)`, and sweep phase shift
   `delta_phi / pi = [0.00, 0.25, 0.50, 0.75, 1.00, 1.50, 2.00]` across 1500-1600 nm.
3. Export the verified layout to `assets/gds/soi_mzi_switch.gds` and save 3D S-parameters, extinction ratio,
   C-band switching spectra, 3D `z = 0` steady-state `Re(Ey)` maps, and 3D `z = 0` time-domain pulse frames
   contrasting the ON state (`delta_phi = 0`) against the OFF state (`delta_phi = pi`).
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import time

import gdsfactory as gf
import gdstk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import meep as mp
import numpy as np

gf.gpdk.PDK.activate()

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GDS_DIR = os.path.join(REPO_ROOT, "assets", "gds")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "32")
CACHE_DIR = os.path.join(OUT_DIR, "_mpi_cache")

W_WG = 0.50
T_SI = 0.22
W_MMI = 2.50
L_MMI = 5.50
W_TAPER = 1.00
L_TAPER = 6.00
GAP_MMI = 0.25

DX_FAN = 4.80
Y_ARM = 1.45          # dy_fan = 0.825 um -> R_min = 5.44 um (>= 3.5 um DRC clean), 2.90 um pitch (2.40 um gap)
L_ARM = 12.00
DN_SI_DT = 1.86e-4    # Silicon thermo-optic coefficient dn_Si/dT (K^-1) at 1550 nm
L_HEATER_REF = 120.0  # Standard foundry TiN heater reference length (um) for equivalent Delta_T scaling

RESOLUTION = 20
DPML = 1.0
LEAD = 1.3
SY_CELL = 6.2         # Inner y-PML at +/-2.10 um -> +0.40 um clearance outside +/-1.70 um outer Si arm edge
SZ_3D = 3.4           # Inner z-PML at +/-0.70 um -> +0.125 um clearance outside [-0.575, +0.575] um z-monitors
PORT_SPAN_Y = 2.2
Z_MON_SPAN = 1.15

N_SI = 3.48
N_SIO2 = 1.44
WVL0 = 1.55
WVL_MIN, WVL_MAX = 1.50, 1.60
NFREQ = 21

FCEN = 1.0 / WVL0
FMIN, FMAX = 1.0 / WVL_MAX, 1.0 / WVL_MIN
FCEN_MON = 0.5 * (FMIN + FMAX)
DF_MON = FMAX - FMIN
DF_SRC = 0.25 * FCEN
SRC_CUTOFF = 3.4

LAYER_SI = (1, 0)       # Unheated 220 nm SOI silicon core (n = 3.48)
LAYER_SI_HEAT = (1, 1)  # Thermo-optically heated upper MZI silicon arm (n = 3.48 + delta_n_Si)
LAYER_CELL = (10, 0)    # 3D FDTD xy simulation boundary
LAYER_P1 = (11, 0)      # Input & reflection mode monitor (Port o1)
LAYER_P2 = (12, 0)      # Output mode monitor (Port o2)
LAYER_SRC = (15, 0)     # Fundamental TE0 EigenModeSource plane
LAYER_HEATER = (47, 0)  # TiN micro-heater & contact pads visual mask layer

SWEEP_PHASE_PI = [0.00, 0.25, 0.50, 0.75, 1.00, 1.50, 2.00]
DFT_PHASES = {0.00, 0.50, 1.00}
FRAME_PHASES = {0.00, 1.00}
N_WAVE_FRAMES = 38


def mpi_bcast(val):
    try:
        from mpi4py import MPI
        if MPI.COMM_WORLD.Get_size() > 1:
            return MPI.COMM_WORLD.bcast(val, root=0)
    except Exception:
        pass
    return val


def mpi_barrier():
    try:
        from mpi4py import MPI
        if MPI.COMM_WORLD.Get_size() > 1:
            MPI.COMM_WORLD.Barrier()
    except Exception:
        pass


def build_mzi_gds(gds_path: str, straight_ref_only: bool = False) -> dict:
    """Author the 220 nm SOI wideband MMI-MZI thermo-optic switch (or straight ref) in gdsfactory."""
    tag = "ref" if straight_ref_only else "mzi_switch"
    c = gf.Component(f"soi_{tag}_{abs(hash(gds_path)) % 100000}")
    xs_si = gf.cross_section.strip(width=W_WG, layer=LAYER_SI, radius_min=3.5)
    xs_heat = gf.cross_section.strip(width=W_WG, layer=LAYER_SI_HEAT, radius_min=3.5)

    y_mmi_p = 0.5 * (W_TAPER + GAP_MMI)  # 0.625 um
    dy_fan = Y_ARM - y_mmi_p             # 0.825 um
    bend_up = gf.components.bend_s(size=(DX_FAN, +dy_fan), cross_section=xs_si, npoints=65)
    bend_dn = gf.components.bend_s(size=(DX_FAN, -dy_fan), cross_section=xs_si, npoints=65)
    r_min = float(bend_up.info["min_bend_radius"])

    dev_span = 2.0 * (2.0 * L_TAPER + L_MMI) + 2.0 * DX_FAN + L_ARM  # 35.0 + 9.6 + 12.0 = 56.6 um
    sx = round(dev_span + 2.0 * (LEAD + DPML), 6)                    # 61.2 um
    x_left_end, x_right_end = -0.5 * sx - 0.6, +0.5 * sx + 0.6

    if straight_ref_only:
        c.add_polygon(
            [(x_left_end, -0.5 * W_WG), (x_right_end, -0.5 * W_WG),
             (x_right_end, +0.5 * W_WG), (x_left_end, +0.5 * W_WG)],
            layer=LAYER_SI,
        )
    else:
        m_in = c << gf.components.mmi1x2(
            width=W_WG, width_taper=W_TAPER, length_taper=L_TAPER,
            length_mmi=L_MMI, width_mmi=W_MMI, gap_mmi=GAP_MMI, cross_section=xs_si,
        )
        b_ul = c << bend_up
        b_dl = c << bend_dn
        b_ul.connect("o1", m_in.ports["o2"])
        b_dl.connect("o1", m_in.ports["o3"])

        arm_up = c << gf.components.straight(length=L_ARM, cross_section=xs_heat)
        arm_dn = c << gf.components.straight(length=L_ARM, cross_section=xs_si)
        arm_up.connect("o1", b_ul.ports["o2"], allow_layer_mismatch=True)
        arm_dn.connect("o1", b_dl.ports["o2"])

        b_ur = c << bend_dn
        b_dr = c << bend_up
        b_ur.connect("o1", arm_up.ports["o2"], allow_layer_mismatch=True)
        b_dr.connect("o1", arm_dn.ports["o2"])

        m_out = c << gf.components.mmi1x2(
            width=W_WG, width_taper=W_TAPER, length_taper=L_TAPER,
            length_mmi=L_MMI, width_mmi=W_MMI, gap_mmi=GAP_MMI, cross_section=xs_si,
        )
        m_out.dmirror_x()
        m_out.connect("o2", b_ur.ports["o2"])

        bb = c.dbbox()
        c.dmove((-0.5 * (bb.left + bb.right), 0.0))

        x_o1 = float(m_in.ports["o1"].center[0])
        x_o2 = float(m_out.ports["o1"].center[0])
        c.add_polygon(
            [(x_left_end, -0.5 * W_WG), (x_o1 + 0.02, -0.5 * W_WG),
             (x_o1 + 0.02, +0.5 * W_WG), (x_left_end, +0.5 * W_WG)],
            layer=LAYER_SI,
        )
        c.add_polygon(
            [(x_o2 - 0.02, -0.5 * W_WG), (x_right_end, -0.5 * W_WG),
             (x_right_end, +0.5 * W_WG), (x_o2 - 0.02, +0.5 * W_WG)],
            layer=LAYER_SI,
        )

        # TiN micro-heater stripe + contact tabs on visual mask layer (47, 0)
        xh0 = float(arm_up.ports["o1"].center[0])
        xh1 = float(arm_up.ports["o2"].center[0])
        c.add_polygon([(xh0, Y_ARM - 0.55), (xh1, Y_ARM - 0.55), (xh1, Y_ARM + 0.55), (xh0, Y_ARM + 0.55)], layer=LAYER_HEATER)
        c.add_polygon([(xh0 - 0.4, Y_ARM + 0.55), (xh0 + 1.8, Y_ARM + 0.55), (xh0 + 1.8, Y_ARM + 1.35), (xh0 - 0.4, Y_ARM + 1.35)], layer=LAYER_HEATER)
        c.add_polygon([(xh1 - 1.8, Y_ARM + 0.55), (xh1 + 0.4, Y_ARM + 0.55), (xh1 + 0.4, Y_ARM + 1.35), (xh1 - 1.8, Y_ARM + 1.35)], layer=LAYER_HEATER)

    c.add_polygon(
        [(-0.5 * sx, -0.5 * SY_CELL), (0.5 * sx, -0.5 * SY_CELL),
         (0.5 * sx, 0.5 * SY_CELL), (-0.5 * sx, 0.5 * SY_CELL)],
        layer=LAYER_CELL,
    )

    x_src = -0.5 * sx + DPML + 0.45
    x_in = -0.5 * sx + DPML + 0.95
    x_out = +0.5 * sx - DPML - 0.75
    eps_x = 0.005
    for xm, lyr in [(x_src, LAYER_SRC), (x_in, LAYER_P1), (x_out, LAYER_P2)]:
        c.add_polygon(
            [(xm - eps_x, -0.5 * PORT_SPAN_Y), (xm + eps_x, -0.5 * PORT_SPAN_Y),
             (xm + eps_x, +0.5 * PORT_SPAN_Y), (xm - eps_x, +0.5 * PORT_SPAN_Y)],
            layer=lyr,
        )

    c.write_gds(gds_path)
    return {
        "gds_path": gds_path,
        "sx_um": sx,
        "sy_um": SY_CELL,
        "sz_um": SZ_3D,
        "dpml_um": DPML,
        "dev_span_um": dev_span,
        "length_arm_um": L_ARM,
        "arm_y_um": Y_ARM,
        "arm_pitch_um": round(2.0 * Y_ARM, 4),
        "fanout_dx_um": DX_FAN,
        "sbend_min_radius_um": round(r_min, 4),
        "pdk_drc_clean_3p5um": bool(r_min >= 3.5),
    }


def load_gds_into_meep(gds_path: str, delta_n_si: float = 0.0, dx_slice: float = 0.5):
    """Ingest flattened GDSII polygons via gdstk, assigning n_Si + delta_n_Si to the heated upper arm."""
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

    mat_base = mp.Medium(index=N_SI)
    mat_heat = mp.Medium(index=N_SI + delta_n_si)
    prisms = []
    for poly in top.polygons:
        key = (poly.layer, poly.datatype)
        if key in (LAYER_SI, LAYER_SI_HEAT):
            mat = mat_heat if (key == LAYER_SI_HEAT and abs(delta_n_si) > 1e-12) else mat_base
            (xmin, _), (xmax, _) = poly.bounding_box()
            if xmax - xmin <= dx_slice * 1.5:
                groups = [[poly]]
            else:
                cuts = list(np.arange(xmin + dx_slice, xmax - 0.1 * dx_slice, dx_slice))
                groups = gdstk.slice(poly, cuts, "x")
            for grp in groups:
                for sp in grp:
                    if sp.area() > 1e-8 and len(sp.points) >= 3:
                        verts = [mp.Vector3(float(x), float(y), -0.5 * T_SI) for x, y in sp.points]
                        prisms.append(mp.Prism(vertices=verts, height=T_SI, axis=mp.Vector3(0, 0, 1), material=mat))

    def layer_vol(lyr, collapse_x: bool = False, z_span: float = 0.0) -> mp.Volume:
        polys = [p for p in top.polygons if (p.layer, p.datatype) == lyr]
        xs_l = [float(x) for p in polys for x, y in p.points]
        ys_l = [float(y) for p in polys for x, y in p.points]
        return mp.Volume(
            center=mp.Vector3(0.5 * (min(xs_l) + max(xs_l)), 0.5 * (min(ys_l) + max(ys_l)), 0.0),
            size=mp.Vector3(
                0.0 if collapse_x else round(max(xs_l) - min(xs_l), 6),
                round(max(ys_l) - min(ys_l), 6),
                z_span,
            ),
        )

    return (
        prisms,
        layer_vol(LAYER_CELL, collapse_x=False, z_span=SZ_3D),
        layer_vol(LAYER_SRC, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P1, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P2, collapse_x=True, z_span=Z_MON_SPAN),
    )


def run_preflight_and_thermo_calibration(mzi_meta: dict, preflight_copy_path: str | None = None) -> dict:
    """Export native Meep 3D sim.plot2D() preflight and calibrate exact 3D dn_eff/dn_Si -> delta_n_Si(pi)."""
    probe_dn = 0.05
    prisms, cell_v, src_v, p1_v, p2_v = load_gds_into_meep(mzi_meta["gds_path"], delta_n_si=probe_dn)
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=DF_SRC, cutoff=SRC_CUTOFF),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    for pv in (p1_v, p2_v):
        sim.add_mode_monitor(FCEN, 0, 1, mp.ModeRegion(center=pv.center, size=pv.size))
    sim.init_sim()

    vol_dn = mp.Volume(center=mp.Vector3(0, -Y_ARM, 0), size=mp.Vector3(0, 1.9, 1.3))
    vol_up = mp.Volume(center=mp.Vector3(0, +Y_ARM, 0), size=mp.Vector3(0, 1.9, 1.3))
    em_dn = sim.get_eigenmode(FCEN, mp.X, vol_dn, 1, mp.Vector3(2.35 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em_up = sim.get_eigenmode(FCEN, mp.X, vol_up, 1, mp.Vector3(2.40 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    neff_base = float(em_dn.k.x / FCEN)
    neff_heat = float(em_up.k.x / FCEN)
    dneff_dnsi = (neff_heat - neff_base) / probe_dn
    dneff_pi = WVL0 / (2.0 * L_ARM)
    dnsi_pi = dneff_pi / dneff_dnsi
    dt_120um_pi = (dnsi_pi * (L_ARM / L_HEATER_REF)) / DN_SI_DT

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.45), gridspec_kw={"width_ratios": [1.9, 1.0]}, layout="constrained")
    sim.plot2D(ax=ax1, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell_v.size.x, cell_v.size.y, 0)))
    ax1.set_title(
        f"Meep 3D sim.plot2D (xy @ z=0): 220 nm SOI MMI-MZI Switch (L_arm={L_ARM:.0f} µm, R_min={mzi_meta['sbend_min_radius_um']:.2f} µm)",
        fontsize=10.1,
    )
    sim.plot2D(ax=ax2, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(0, cell_v.size.y, cell_v.size.z)))
    ax2.set_title(
        f"3D MZI Arms (yz @ x=0): dn_eff/dn_Si = {dneff_dnsi:.4f}\nΔn_Si(π) = {dnsi_pi:.4f} (ΔT_π = {dt_120um_pi:.1f} K on 120 µm heater)",
        fontsize=9.6,
    )
    out_native = os.path.join(OUT_DIR, "00_native_layout.png")
    if mp.am_master():
        fig.savefig(out_native, dpi=155, facecolor="white")
        if preflight_copy_path:
            os.makedirs(os.path.dirname(preflight_copy_path), exist_ok=True)
            shutil.copy2(out_native, preflight_copy_path)
    plt.close(fig)
    sim.reset_meep()

    info = {
        "resolution_px_per_um": RESOLUTION,
        "neff_arm_3d": round(neff_base, 5),
        "dneff_dnsi_3d": round(dneff_dnsi, 5),
        "dneff_pi_1550nm": round(dneff_pi, 5),
        "dnsi_pi_1550nm": round(dnsi_pi, 6),
        "delta_T_pi_120um_heater_K": round(dt_120um_pi, 2),
        "mpi_ranks": int(mp.count_processors()),
    }
    if mp.am_master():
        with open(os.path.join(CACHE_DIR, "thermo_calib.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(
            f"[PREFLIGHT] MPI={info['mpi_ranks']} ranks | res={RESOLUTION} | sx={mzi_meta['sx_um']:.1f} um | R_min={mzi_meta['sbend_min_radius_um']:.2f} um | "
            f"neff={neff_base:.5f}, dn_eff/dn_Si={dneff_dnsi:.5f} -> delta_n_Si(pi)={dnsi_pi:.5f} (120um heater dT_pi={dt_120um_pi:.1f} K)",
            flush=True,
        )
    return info


def run_single_3d_mzi(
    gds_path: str,
    phase_pi: float,
    delta_n_si: float,
    is_ref: bool,
    capture_dft: bool,
    record_frames: bool = False,
) -> dict:
    """Run one 3D 220 nm SOI FDTD MZI simulation across active MPICH ranks."""
    t0 = time.perf_counter()
    dn_eff_used = 0.0 if is_ref else delta_n_si
    prisms, cell_v, src_v, p1_v, p2_v = load_gds_into_meep(gds_path, delta_n_si=dn_eff_used)

    # Unheated MZI (delta_n_si == 0) and straight reference preserve exact lateral y = 0 symmetry!
    y_sym = is_ref or (abs(dn_eff_used) < 1e-12)
    syms = [mp.Mirror(mp.Z, phase=+1)]
    if y_sym:
        syms.append(mp.Mirror(mp.Y, phase=-1))
    src_parity = (mp.EVEN_Z + mp.ODD_Y) if y_sym else mp.EVEN_Z

    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=syms,
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=DF_SRC, cutoff=SRC_CUTOFF),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=src_parity,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))

    interior = mp.Volume(
        center=mp.Vector3(0, 0, 0),
        size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0),
    )
    dft_mon = sim.add_dft_fields([mp.Ey], FCEN, 0.0, 1, where=interior) if capture_dft else None

    frames, times, eps_holder = [], [], []
    step_funcs = []
    if record_frames:
        t_tot_f = 255.0
        dt_f = t_tot_f / (N_WAVE_FRAMES - 1)
        next_t = [0.0]

        def step_recorder(s):
            if not eps_holder:
                eps_holder.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))
            t_now = float(s.meep_time())
            if len(frames) < N_WAVE_FRAMES and t_now + 1e-6 >= next_t[0]:
                frames.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Ey))).astype(np.float32))
                times.append(t_now)
                next_t[0] += dt_f

        step_funcs.append(step_recorder)

    # Probe decay at x_comb_in = +10.80 um (upper entrance of the 2x1 MMI combiner where 50% of the guided
    # pulse always passes brightly, even when output o2 cancels to 0 at delta_phi = pi!), then continue for
    # 82.0 Meep time units (~20.2 um silicon group propagation) so the pulse finishes traversing the 18.05 um
    # output 2x1 MMI combiner + output monitor m2 into the right PML without truncation!
    x_comb_in = 0.5 * L_ARM + DX_FAN
    decay_pt = mp.Vector3(x_comb_in, 0.0 if is_ref else +0.625, 0.0)
    sim.run(*step_funcs, until_after_sources=mp.stop_when_fields_decayed(20.0, mp.Ey, decay_pt, 2e-5))
    sim.run(*step_funcs, until=82.0)

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=src_parity)
    c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=src_parity)
    idx_c = int(np.argmin(np.abs(1.0 / freqs - WVL0)))
    neff_single = float(np.real(c2.kdom[idx_c].x) / freqs[idx_c])

    out = {
        "phase_pi": phase_pi,
        "delta_n_si": dn_eff_used,
        "is_ref": is_ref,
        "freqs": freqs,
        "wvls_um": 1.0 / freqs,
        "a1_fwd": c1.alpha[0, :, 0],
        "a1_bwd": c1.alpha[0, :, 1],
        "a2_fwd": c2.alpha[0, :, 0],
        "neff_single_3d": np.array(neff_single, dtype=np.float64),
        "elapsed_s": np.array(round(time.perf_counter() - t0, 2), dtype=np.float64),
    }
    if capture_dft and dft_mon is not None:
        out["ey_dft"] = np.asarray(sim.get_dft_array(dft_mon, mp.Ey, 0), dtype=np.complex64)
        out["eps_xy"] = (
            eps_holder[0]
            if eps_holder
            else np.real(np.asarray(sim.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32)
        )
        out["dft_size"] = np.array([interior.size.x, interior.size.y], dtype=np.float32)
    if record_frames and frames:
        while len(frames) < N_WAVE_FRAMES:
            frames.append(frames[-1])
            times.append(times[-1] + (255.0 / (N_WAVE_FRAMES - 1)))
        out["wave_frames"] = np.stack(frames[:N_WAVE_FRAMES], axis=0)
        out["wave_times"] = np.array(times[:N_WAVE_FRAMES], dtype=np.float32)
        out["wave_eps"] = eps_holder[0]
        out["wave_size"] = np.array([interior.size.x, interior.size.y], dtype=np.float32)

    sim.reset_meep()
    return out


def phase_tag(ph_pi: float) -> str:
    return f"{ph_pi:.2f}".replace(".", "p")


def cache_path_for(tag: str) -> str:
    return os.path.join(CACHE_DIR, f"point_{tag}.npz")


def main():
    parser = argparse.ArgumentParser(description="Multi-core 3D 220 nm SOI Thermo-Optic MZI Switch FDTD + GDSII")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--preflight-copy", type=str, default="")
    parser.add_argument("--subset", type=str, default="all", help="e.g. '0.50,0.75,1.00,2.00' or 'ref,0.00,0.25,1.50'")
    parser.add_argument("--skip-finalize", action="store_true")
    parser.add_argument("--finalize-only", action="store_true")
    args = parser.parse_args()

    t_start = time.perf_counter()
    gds_work_dir = os.path.join(CACHE_DIR, "gds_tmp")
    if mp.am_master():
        os.makedirs(GDS_DIR, exist_ok=True)
        os.makedirs(OUT_DIR, exist_ok=True)
        os.makedirs(CACHE_DIR, exist_ok=True)
        os.makedirs(gds_work_dir, exist_ok=True)
    mpi_barrier()

    if mp.am_master():
        ref_meta = build_mzi_gds(os.path.join(gds_work_dir, "mzi_ref.gds"), straight_ref_only=True)
        mzi_meta = build_mzi_gds(os.path.join(gds_work_dir, "soi_mzi_switch.gds"), straight_ref_only=False)
    else:
        ref_meta, mzi_meta = None, None
    ref_meta, mzi_meta = mpi_bcast((ref_meta, mzi_meta))
    mpi_barrier()

    if args.preflight_only:
        run_preflight_and_thermo_calibration(mzi_meta, preflight_copy_path=args.preflight_copy or None)
        return

    cal_json_path = os.path.join(CACHE_DIR, "thermo_calib.json")
    if os.path.exists(cal_json_path):
        cal_info = json.loads(open(cal_json_path, "r", encoding="utf-8").read()) if mp.am_master() else {}
        cal_info = mpi_bcast(cal_info)
    else:
        cal_info = run_preflight_and_thermo_calibration(mzi_meta, preflight_copy_path=args.preflight_copy or None)
    dnsi_pi = float(cal_info["dnsi_pi_1550nm"])

    if not args.finalize_only:
        if args.subset == "all":
            wanted = ["ref"] + [f"{p:.2f}" for p in SWEEP_PHASE_PI]
        else:
            wanted = [tok.strip() for tok in args.subset.split(",") if tok.strip()]

        for tok in wanted:
            if tok == "ref":
                r = run_single_3d_mzi(ref_meta["gds_path"], phase_pi=-1.0, delta_n_si=0.0, is_ref=True, capture_dft=False)
                if mp.am_master():
                    np.savez_compressed(
                        cache_path_for("ref"),
                        freqs=r["freqs"], wvls_um=r["wvls_um"],
                        a1_fwd=r["a1_fwd"], a1_bwd=r["a1_bwd"], a2_fwd=r["a2_fwd"],
                        neff_single_3d=r["neff_single_3d"], elapsed_s=r["elapsed_s"],
                    )
                    print(f"  [DONE MPI={mp.count_processors()}] 3D Straight Ref ({float(r['elapsed_s']):.1f} s), n_eff={float(r['neff_single_3d']):.5f}", flush=True)
            else:
                ph = round(float(tok), 2)
                dn_val = ph * dnsi_pi
                want_dft = any(abs(ph - d) < 1e-6 for d in DFT_PHASES)
                want_frames = any(abs(ph - d) < 1e-6 for d in FRAME_PHASES)
                r = run_single_3d_mzi(
                    mzi_meta["gds_path"],
                    phase_pi=ph,
                    delta_n_si=dn_val,
                    is_ref=False,
                    capture_dft=want_dft,
                    record_frames=want_frames,
                )
                if mp.am_master():
                    save_kw = dict(
                        phase_pi=np.array(ph),
                        delta_n_si=np.array(dn_val),
                        freqs=r["freqs"], wvls_um=r["wvls_um"],
                        a1_fwd=r["a1_fwd"], a1_bwd=r["a1_bwd"], a2_fwd=r["a2_fwd"],
                        neff_single_3d=r["neff_single_3d"], elapsed_s=r["elapsed_s"],
                    )
                    if "ey_dft" in r:
                        save_kw["ey_dft"] = r["ey_dft"]
                        save_kw["eps_xy"] = r["eps_xy"]
                        save_kw["dft_size"] = r["dft_size"]
                    if "wave_frames" in r:
                        save_kw["wave_frames"] = r["wave_frames"]
                        save_kw["wave_times"] = r["wave_times"]
                        save_kw["wave_eps"] = r["wave_eps"]
                        save_kw["wave_size"] = r["wave_size"]
                    np.savez_compressed(cache_path_for(phase_tag(ph)), **save_kw)
                    print(f"  [DONE MPI={mp.count_processors()}] 3D MZI phase = {ph:4.2f}*pi (dn_Si={dn_val:.5f}, {float(r['elapsed_s']):.1f} s)", flush=True)
            mpi_barrier()

    if args.skip_finalize:
        return

    if mp.am_master():
        ref_d = np.load(cache_path_for("ref"))
        p_in = np.abs(ref_d["a1_fwd"]) ** 2
        wvls = np.array(ref_d["wvls_um"], dtype=float)
        idx_1550 = int(np.argmin(np.abs(wvls - WVL0)))

        d_on = np.load(cache_path_for(phase_tag(0.00)))
        d_off = np.load(cache_path_for(phase_tag(1.00)))

        sweep_summary = {}
        npz_payload = {
            "frames_on": d_on["wave_frames"],
            "times_on": d_on["wave_times"],
            "eps_3d_on": d_on["wave_eps"],
            "size_3d_on": d_on["wave_size"],
            "frames_off": d_off["wave_frames"],
            "times_off": d_off["wave_times"],
            "eps_3d_off": d_off["wave_eps"],
            "size_3d_off": d_off["wave_size"],
        }
        for ph in SWEEP_PHASE_PI:
            key_str = f"{ph:.2f}"
            d = np.load(cache_path_for(phase_tag(ph)))
            t_out = (np.abs(d["a2_fwd"]) ** 2) / p_in
            r_in = (np.abs(d["a1_bwd"]) ** 2) / p_in
            il_db_arr = -10.0 * np.log10(np.maximum(t_out, 1e-12))

            t_0 = float(t_out[idx_1550])
            il_0 = max(0.0, float(il_db_arr[idx_1550]))
            rl_0 = -10.0 * np.log10(max(float(r_in[idx_1550]), 1e-12))
            dn_val = float(d["delta_n_si"])
            dt_120 = (dn_val * (L_ARM / L_HEATER_REF)) / DN_SI_DT

            sweep_summary[key_str] = {
                "phase_pi": ph,
                "phase_rad": round(ph * math.pi, 5),
                "delta_n_si": round(dn_val, 6),
                "equiv_dT_120um_heater_K": round(dt_120, 2),
                "wvls_um": [round(float(w), 5) for w in wvls],
                "guided_out_pct": [round(float(v * 100.0), 3) for v in t_out],
                "insertion_loss_db_band": [round(max(0.0, float(v)), 4) for v in il_db_arr],
                "cband_out_min_max_pct": [round(float(np.min(t_out) * 100.0), 2), round(float(np.max(t_out) * 100.0), 2)],
                "at_1550nm": {
                    "guided_out_pct": round(t_0 * 100.0, 2),
                    "insertion_loss_db": round(il_0, 4),
                    "return_loss_db": round(rl_0, 1),
                },
                "elapsed_s": round(float(d["elapsed_s"]), 1),
            }
            print(
                f"  SUMMARY dphi={ph:4.2f}*pi (dn_Si={dn_val:.5f}, dT_120={dt_120:5.1f} K) -> "
                f"Out={t_0*100:5.2f}% (IL={il_0:.3f} dB, C-band=[{np.min(t_out)*100:.2f}%, {np.max(t_out)*100:.2f}%])",
                flush=True,
            )
            if "ey_dft" in d:
                tk = phase_tag(ph)
                npz_payload[f"ey_dft_3d_ph{tk}"] = d["ey_dft"]
                npz_payload[f"eps_xy_ph{tk}"] = d["eps_xy"]
                npz_payload[f"dft_size_ph{tk}"] = d["dft_size"]

        t_on_0 = sweep_summary["0.00"]["at_1550nm"]["guided_out_pct"]
        t_off_0 = max(sweep_summary["1.00"]["at_1550nm"]["guided_out_pct"], 1e-6)
        er_db_1550 = round(10.0 * math.log10(t_on_0 / t_off_0), 2)

        canon_gds = os.path.join(GDS_DIR, "soi_mzi_switch.gds")
        shutil.copy2(mzi_meta["gds_path"], canon_gds)
        gds_sha = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()

        result_json = {
            "lesson": 32,
            "slug": "soi-mzi-switch-gds",
            "meep_version": mp.__version__,
            "mpi_ranks_per_job": int(mp.count_processors()),
            "resolution_px_per_um": RESOLUTION,
            "gdsfactory_version": gf.__version__,
            "gdstk_version": gdstk.__version__,
            "platform": {
                "stack": "Symmetric SiO2-clad 220 nm SOI Wideband MMI-MZI Thermo-Optic Switch",
                "w_core_um": W_WG,
                "t_si_um": T_SI,
                "w_mmi_um": W_MMI,
                "l_mmi_um": L_MMI,
                "w_taper_um": W_TAPER,
                "l_taper_um": L_TAPER,
                "gap_mmi_um": GAP_MMI,
                "fanout_dx_um": DX_FAN,
                "arm_y_um": Y_ARM,
                "arm_pitch_um": mzi_meta["arm_pitch_um"],
                "l_arm_um": L_ARM,
                "sbend_min_radius_um": mzi_meta["sbend_min_radius_um"],
                "n_si": N_SI,
                "n_sio2": N_SIO2,
                "dn_si_dT_per_K": DN_SI_DT,
                "ref_foundry_heater_length_um": L_HEATER_REF,
                "wvl_center_um": WVL0,
                "wvl_band_um": [WVL_MIN, WVL_MAX],
                "neff_single_3d": round(float(ref_d["neff_single_3d"]), 5),
                "dneff_dnsi_3d": cal_info["dneff_dnsi_3d"],
                "dnsi_pi_1550nm": cal_info["dnsi_pi_1550nm"],
                "delta_T_pi_120um_heater_K": cal_info["delta_T_pi_120um_heater_K"],
                "extinction_ratio_1550nm_db": er_db_1550,
            },
            "canonical_gds": {
                "path": "assets/gds/soi_mzi_switch.gds",
                "sha256": gds_sha,
                "sx_um": mzi_meta["sx_um"],
                "sy_um": mzi_meta["sy_um"],
                "sz_um": mzi_meta["sz_um"],
                "dpml_um": mzi_meta["dpml_um"],
                "dev_span_um": mzi_meta["dev_span_um"],
                "l_mmi_um": L_MMI,
                "l_arm_um": L_ARM,
                "sbend_min_radius_um": mzi_meta["sbend_min_radius_um"],
                "pdk_drc_clean_3p5um": True,
            },
            "sweep_3d_soi": sweep_summary,
            "finalize_runtime_s": round(time.perf_counter() - t_start, 2),
        }
        with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result_json, f, indent=2)
        np.savez_compressed(os.path.join(OUT_DIR, "fields_and_frames.npz"), **npz_payload)
        print(
            f"ALL DONE -> saved assets/meep/32/result.json (ON={t_on_0:.2f}%, OFF={t_off_0:.2f}%, ER={er_db_1550:.1f} dB) & soi_mzi_switch.gds!",
            flush=True,
        )


if __name__ == "__main__":
    main()
