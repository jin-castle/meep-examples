"""Meep Example 29 (Track 6 · 01) — 220 nm SOI S-Bend Waveguide: gdsfactory -> GDSII -> gdstk -> Meep FDTD.

End-to-end silicon photonics tape-out verification loop:
  1. Solve vertical 1D symmetric slab TE0 dispersion (SiO2 / 220 nm Si / SiO2) -> n_slab(1.55 um) = 2.8514.
  2. Author parametric Bezier S-bend cells in `gdsfactory` (with PML-penetrating port leads on Layer 1/0
     and FDTD cell/source/monitor markers on Layers 10/0, 11/0, 12/0, 15/0) and export real `.gds` files,
     including the DRC-clean `assets/gds/soi_sbend.gds` (L = 8.0 um, dy = 2.0 um, R_min > 3.5 um).
  3. Re-import the exact `.gds` polygons via `gdstk` (skipping KLayout's `$$$CONTEXT_INFO$$$` metadata cell
     and flattening cell hierarchy) into Meep `mp.Prism` geometry.
  4. Benchmark:
     - PML-extended leads vs truncated-at-port-pin GDS cell (spurious Fresnel facet reflection check)
     - 2D Effective-Index S-bend length sweep L in {2, 3, 4, 6, 8, 12} um across 1.50-1.60 um (complex S21, S11)
     - 2D resolution convergence ladder (res = 24, 32, 48 px/um)
     - Full 3D 220 nm SOI (500 x 220 nm Si core in SiO2, Mirror(Z, +1)) cross-check at L in {2, 4, 8} um
     - Time-domain Re(Ey) wave frames and steady-state complex Ey DFT slices (L = 2 um vs L = 8 um).
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import brentq

import gdsfactory as gf
import gdstk
import meep as mp

gf.gpdk.PDK.activate()
mp.verbosity(0)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "29")
GDS_DIR = os.path.join(REPO_ROOT, "assets", "gds")

# --- Series-wide Track 6 GDSII Layer Map ---
LAYER_SI = (1, 0)       # 220 nm Silicon core
LAYER_CELL = (10, 0)    # FDTD simulation cell boundary (including PML)
LAYER_PORT1 = (11, 0)   # Port 1 mode monitor (input / reflection)
LAYER_PORT2 = (12, 0)   # Port 2 mode monitor (output / transmission)
LAYER_SRC = (15, 0)     # EigenModeSource plane

# --- 220 nm SOI Platform Constants (1 length unit = 1 um) ---
WVL0 = 1.55
FCEN = 1.0 / WVL0
DF_SRC = 0.18 * FCEN
WVL_MIN, WVL_MAX, NFREQ = 1.50, 1.60, 21
F_MIN, F_MAX = 1.0 / WVL_MAX, 1.0 / WVL_MIN
FCEN_MON = 0.5 * (F_MIN + F_MAX)
DF_MON = F_MAX - F_MIN

N_SI = 3.48
N_SIO2 = 1.44
T_SI = 0.22
W_WG = 0.50
OFFSET_Y = 2.0
DPML = 1.0


def solve_symmetric_slab_te0(wvl: float = WVL0, t_core: float = T_SI, n_core: float = N_SI, n_clad: float = N_SIO2) -> float:
    """Exact 1D symmetric slab TE0 effective index for SiO2 / 220 nm Si / SiO2."""
    k0 = 2.0 * math.pi / wvl

    def disp(neff: float) -> float:
        kz = k0 * math.sqrt(max(n_core**2 - neff**2, 0.0))
        gamma = k0 * math.sqrt(max(neff**2 - n_clad**2, 0.0))
        return kz * math.tan(0.5 * kz * t_core) - gamma

    kz_max = min(k0 * math.sqrt(n_core**2 - n_clad**2), (math.pi - 1e-6) / t_core)
    neff_min = max(n_clad + 1e-7, math.sqrt(n_core**2 - (kz_max / k0) ** 2))
    return float(brentq(disp, neff_min, n_core - 1e-7))


def build_sbend_gds(
    gds_path: str,
    length_x: float,
    offset_y: float = OFFSET_Y,
    width: float = W_WG,
    lead_in: float = 1.5,
    dpml: float = DPML,
    extend_through_pml: bool = True,
    enforce_pdk_drc: bool = False,
    sy: float = 7.0,
    port_span_y: float = 2.5,
) -> dict:
    """Author S-bend + FDTD testbench layers in gdsfactory and write `.gds`."""
    tag = f"L{str(length_x).replace('.', 'p')}_dy{str(offset_y).replace('.', 'p')}"
    if not extend_through_pml:
        tag += "_trunc"
    c = gf.Component(f"soi_sbend_{tag}")

    r_min_rule = 3.5 if enforce_pdk_drc else 0.1
    xs_si = gf.cross_section.strip(width=width, layer=LAYER_SI, radius_min=r_min_rule)

    if abs(offset_y) < 1e-9:
        # Straight reference waveguide through the exact same gdsfactory -> GDSII -> gdstk pipeline
        min_radius_um = float("inf")
        y_in, y_out = -1.0, -1.0
    else:
        # npoints=65 gives <1 nm Bezier chord error while keeping 3D Prism subpixel averaging fast
        sb = gf.components.bend_s(
            size=(length_x, offset_y),
            npoints=65,
            cross_section=xs_si,
            allow_min_radius_violation=not enforce_pdk_drc,
        )
        min_radius_um = float(sb.info.get("min_bend_radius", float("nan")))
        sb_ref = c << sb
        p_in = sb_ref.ports["o1"]
        sb_ref.move((-p_in.center[0] - 0.5 * length_x, -p_in.center[1] - 0.5 * offset_y))
        y_in = float(sb_ref.ports["o1"].center[1])
        y_out = float(sb_ref.ports["o2"].center[1])

    sx = round(length_x + 2.0 * (lead_in + dpml), 6)
    x_bend_start = -0.5 * length_x
    x_bend_end = +0.5 * length_x

    # If extend_through_pml=True, leads run past [-sx/2, +sx/2]; if False, leads stop before PML (facet trap!)
    x_left_end = (-0.5 * sx - 0.6) if extend_through_pml else (-0.5 * sx + dpml + 0.15)
    x_right_end = (+0.5 * sx + 0.6) if extend_through_pml else (+0.5 * sx - dpml - 0.15)

    if abs(offset_y) < 1e-9:
        c.add_polygon(
            [(x_left_end, y_in - 0.5 * width), (x_right_end, y_in - 0.5 * width),
             (x_right_end, y_in + 0.5 * width), (x_left_end, y_in + 0.5 * width)],
            layer=LAYER_SI,
        )
    else:
        c.add_polygon(
            [(x_left_end, y_in - 0.5 * width), (x_bend_start + 0.02, y_in - 0.5 * width),
             (x_bend_start + 0.02, y_in + 0.5 * width), (x_left_end, y_in + 0.5 * width)],
            layer=LAYER_SI,
        )
        c.add_polygon(
            [(x_bend_end - 0.02, y_out - 0.5 * width), (x_right_end, y_out - 0.5 * width),
             (x_right_end, y_out + 0.5 * width), (x_bend_end - 0.02, y_out + 0.5 * width)],
            layer=LAYER_SI,
        )

    c.add_polygon(
        [(-0.5 * sx, -0.5 * sy), (0.5 * sx, -0.5 * sy), (0.5 * sx, 0.5 * sy), (-0.5 * sx, 0.5 * sy)],
        layer=LAYER_CELL,
    )

    x_src = -0.5 * sx + dpml + 0.45
    x_p1 = -0.5 * sx + dpml + 0.95
    x_p2 = +0.5 * sx - dpml - 0.75
    eps_x = 0.005

    for x_m, y_m, lyr in [
        (x_src, y_in, LAYER_SRC),
        (x_p1, y_in, LAYER_PORT1),
        (x_p2, y_out, LAYER_PORT2),
    ]:
        c.add_polygon(
            [(x_m - eps_x, y_m - 0.5 * port_span_y), (x_m + eps_x, y_m - 0.5 * port_span_y),
             (x_m + eps_x, y_m + 0.5 * port_span_y), (x_m - eps_x, y_m + 0.5 * port_span_y)],
            layer=lyr,
        )

    c.write_gds(gds_path)
    return {
        "gds_path": gds_path,
        "length_x": length_x,
        "offset_y": offset_y,
        "min_bend_radius_um": min_radius_um,
        "pdk_drc_clean_3p5um": bool(min_radius_um >= 3.5),
        "sx": sx,
        "sy": sy,
        "y_in": y_in,
        "y_out": y_out,
        "x_src": x_src,
        "x_p1": x_p1,
        "x_p2": x_p2,
    }


def load_gds_into_meep(gds_path: str, core_material: mp.Medium, three_d: bool = False, sz_3d: float = 3.5):
    """Ingest `.gds` polygons & FDTD monitor volumes via gdstk."""
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

    z_si_min, z_si_max = (-0.5 * T_SI, 0.5 * T_SI) if three_d else (-10.0, 10.0)
    sz = sz_3d if three_d else 0.0
    z_mon_size = 1.5 if three_d else 0.0

    prisms = []
    for poly in top.polygons:
        if (poly.layer, poly.datatype) == LAYER_SI:
            verts = [mp.Vector3(float(x), float(y), z_si_min) for x, y in poly.points]
            prisms.append(
                mp.Prism(
                    vertices=verts,
                    height=z_si_max - z_si_min,
                    axis=mp.Vector3(0, 0, 1),
                    material=core_material,
                )
            )

    def layer_vol(lyr, collapse_x: bool = False, z_span: float = 0.0) -> mp.Volume:
        polys = [p for p in top.polygons if (p.layer, p.datatype) == lyr]
        xs = [float(x) for p in polys for x, y in p.points]
        ys = [float(y) for p in polys for x, y in p.points]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        dx = 0.0 if collapse_x else round(max(xs) - min(xs), 6)
        dy = round(max(ys) - min(ys), 6)
        return mp.Volume(center=mp.Vector3(cx, cy, 0.0), size=mp.Vector3(dx, dy, z_span))

    return (
        prisms,
        layer_vol(LAYER_CELL, collapse_x=False, z_span=sz),
        layer_vol(LAYER_SRC, collapse_x=True, z_span=z_mon_size),
        layer_vol(LAYER_PORT1, collapse_x=True, z_span=z_mon_size),
        layer_vol(LAYER_PORT2, collapse_x=True, z_span=z_mon_size),
        len([p for p in top.polygons if (p.layer, p.datatype) == LAYER_SI]),
    )


def run_gds_sparam(
    gds_path: str,
    core_index: float,
    resolution: int,
    three_d: bool = False,
    ref_p1_data=None,
    decay_thresh: float = 1e-7,
    capture_dft: bool = False,
):
    """Run Meep FDTD on an imported `.gds` file and return modal coefficients, fluxes, and optional z=0 Ey DFT."""
    t0 = time.time()
    prisms, cell_vol, src_vol, p1_vol, p2_vol, n_polys = load_gds_into_meep(
        gds_path, core_material=mp.Medium(index=core_index), three_d=three_d
    )
    syms = [mp.Mirror(mp.Z, phase=+1)] if three_d else []
    sources = [
        mp.EigenModeSource(
            src=mp.GaussianSource(FCEN, fwidth=DF_SRC),
            center=src_vol.center,
            size=src_vol.size,
            eig_band=1,
            eig_parity=mp.EVEN_Z,
            eig_match_freq=True,
        )
    ]
    sim = mp.Simulation(
        cell_size=cell_vol.size,
        resolution=resolution,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=syms,
        sources=sources,
        subpixel_tol=1e-2 if three_d else 1e-4,
        subpixel_maxeval=800 if three_d else 100000,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_vol.center, size=p1_vol.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_vol.center, size=p2_vol.size))

    dft_mon = None
    dft_vol = None
    if capture_dft:
        dft_vol = mp.Volume(
            center=mp.Vector3(0, 0, 0),
            size=mp.Vector3(cell_vol.size.x - 2.0 * DPML, cell_vol.size.y - 2.0 * DPML, 0.0),
        )
        dft_mon = sim.add_dft_fields([mp.Ey], FCEN, 0.0, 1, where=dft_vol)

    if ref_p1_data is not None:
        sim.load_minus_flux_data(m1, ref_p1_data)

    decay_pt = mp.Vector3(p2_vol.center.x, p2_vol.center.y, 0.0)
    sim.run(until_after_sources=mp.stop_when_fields_decayed(20.0, mp.Ey, decay_pt, decay_thresh))

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=mp.EVEN_Z)
    c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=mp.EVEN_Z)

    a1_fwd = np.array(c1.alpha[0, :, 0], dtype=np.complex128)
    a1_bwd = np.array(c1.alpha[0, :, 1], dtype=np.complex128)
    a2_fwd = np.array(c2.alpha[0, :, 0], dtype=np.complex128)
    idx_c = int(np.argmin(np.abs(1.0 / freqs - WVL0)))
    neff_mpb = float(np.real(c2.kdom[idx_c].x) / freqs[idx_c])

    flux1 = np.array(mp.get_fluxes(m1), dtype=float)
    flux2 = np.array(mp.get_fluxes(m2), dtype=float)
    p1_data = sim.get_flux_data(m1) if ref_p1_data is None else None

    ey_dft = None
    if capture_dft and dft_mon is not None:
        ey_dft = np.asarray(sim.get_dft_array(dft_mon, mp.Ey, 0), dtype=np.complex64)

    elapsed = time.time() - t0
    sim.reset_meep()
    return {
        "freqs": freqs,
        "wvls": 1.0 / freqs,
        "a1_fwd": a1_fwd,
        "a1_bwd": a1_bwd,
        "a2_fwd": a2_fwd,
        "flux1": flux1,
        "flux2": flux2,
        "p1_data": p1_data,
        "neff_mpb": neff_mpb,
        "n_polys": n_polys,
        "ey_dft": ey_dft,
        "dft_size": (dft_vol.size.x, dft_vol.size.y) if dft_vol is not None else None,
        "elapsed_s": elapsed,
    }


def capture_wave_frames(gds_path: str, core_index: float, resolution: int = 32, n_frames: int = 36):
    """Capture 2D time-domain Re(Ey) wave pulse propagation frames for animation."""
    prisms, cell_vol, src_vol, _, _, _ = load_gds_into_meep(
        gds_path, core_material=mp.Medium(index=core_index), three_d=False
    )
    sim = mp.Simulation(
        cell_size=cell_vol.size,
        resolution=resolution,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=0.25 * FCEN, cutoff=3.2),
                center=src_vol.center,
                size=src_vol.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
    )
    interior = mp.Volume(
        center=mp.Vector3(0, 0, 0),
        size=mp.Vector3(cell_vol.size.x - 2.0 * DPML, cell_vol.size.y - 2.0 * DPML, 0.0),
    )
    frames, times = [], []
    eps_arr = []

    def grab_eps(s):
        eps_arr.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))

    dt_frame = 1.35
    t_total = dt_frame * (n_frames - 1)

    def grab_ey(s):
        frames.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Ey))).astype(np.float32))
        times.append(float(s.meep_time()))

    sim.run(mp.at_beginning(grab_eps), mp.at_beginning(grab_ey), mp.at_every(dt_frame, grab_ey), until=t_total)
    sim.reset_meep()
    return (
        np.stack(frames[:n_frames], axis=0),
        np.array(times[:n_frames], dtype=np.float32),
        eps_arr[0],
        (interior.size.x, interior.size.y),
    )


def summarize_sparam(dev: dict, ref: dict) -> dict:
    """Compute broadband and 1550 nm center S21, S11, insertion loss (dB), return loss (dB), and radiation."""
    s21 = dev["a2_fwd"] / ref["a1_fwd"]
    # Reference-subtracted Port 1 backward wave normalized to incident Port 1 forward wave
    s11 = dev["a1_bwd"] / ref["a1_fwd"]
    fwd_res = np.abs(dev["a1_fwd"] / ref["a1_fwd"]) ** 2
    t_mode = np.abs(s21) ** 2
    r_mode = np.abs(s11) ** 2
    t_flux = dev["flux2"] / ref["flux2"]

    # Index closest to 1.55 um
    idx0 = int(np.argmin(np.abs(dev["wvls"] - WVL0)))
    il_db = -10.0 * np.log10(np.maximum(t_mode, 1e-12))
    rl_db = -10.0 * np.log10(np.maximum(r_mode, 1e-12))
    phase_rad = np.unwrap(np.angle(s21))

    return {
        "wvls_um": [round(float(w), 5) for w in dev["wvls"]],
        "t_mode": [round(float(v), 7) for v in t_mode],
        "r_mode": [round(float(v), 9) for v in r_mode],
        "t_flux": [round(float(v), 7) for v in t_flux],
        "il_db": [round(float(v), 5) for v in il_db],
        "rl_db": [round(float(v), 3) for v in rl_db],
        "s21_phase_rad": [round(float(v), 5) for v in phase_rad],
        "at_1550nm": {
            "wvl_um": round(float(dev["wvls"][idx0]), 5),
            "t_mode": round(float(t_mode[idx0]), 6),
            "t_flux": round(float(t_flux[idx0]), 6),
            "r_mode": round(float(r_mode[idx0]), 8),
            "rad_loss_frac": round(float(1.0 - t_mode[idx0] - r_mode[idx0]), 6),
            "il_db": round(float(il_db[idx0]), 4),
            "rl_db": round(float(rl_db[idx0]), 2),
            "s21_phase_deg": round(float(np.degrees(phase_rad[idx0])), 2),
        },
        "band_max_il_db": round(float(np.max(il_db)), 4),
        "band_min_rl_db": round(float(np.min(rl_db)), 2),
        "fwd_sub_residual_max": round(float(np.max(fwd_res)), 9),
        "passivity_max_r_plus_t": round(float(np.max(t_mode + r_mode)), 6),
        "elapsed_s": round(float(dev["elapsed_s"]), 2),
    }


def main():
    parser = argparse.ArgumentParser(description="220 nm SOI S-Bend GDSII -> Meep 1.33.0 verification suite")
    parser.add_argument("--skip-3d", action="store_true", help="Run 2D EIM sweep and convergence ladder only")
    args = parser.parse_args()

    t_start = time.time()
    n_slab = solve_symmetric_slab_te0(WVL0)
    work_gds_dir = "/tmp/meep29_gds"

    lengths_2d = [2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
    lengths_3d = [2.0, 4.0, 8.0]
    gds_meta = {}

    if mp.am_master():
        os.makedirs(OUT_DIR, exist_ok=True)
        os.makedirs(GDS_DIR, exist_ok=True)
        os.makedirs(work_gds_dir, exist_ok=True)

        # Generate straight references for each L (same cell length sx -> identical propagation distance if desired,
        # plus canonical L=4.0 reference and truncated-lead diagnostic)
        for L in lengths_2d:
            gds_meta[f"ref_L{L}"] = build_sbend_gds(
                os.path.join(work_gds_dir, f"ref_L{L}.gds"), length_x=L, offset_y=0.0, extend_through_pml=True
            )
            gds_meta[f"bend_L{L}"] = build_sbend_gds(
                os.path.join(work_gds_dir, f"bend_L{L}.gds"),
                length_x=L,
                offset_y=OFFSET_Y,
                extend_through_pml=True,
                enforce_pdk_drc=(L >= 8.0),
            )
        gds_meta["bend_L8_trunc"] = build_sbend_gds(
            os.path.join(work_gds_dir, "bend_L8_trunc.gds"),
            length_x=8.0,
            offset_y=OFFSET_Y,
            extend_through_pml=False,
        )
        # Copy the exact DRC-clean L=8.0 um .gds simulated above into repo `assets/gds/soi_sbend.gds`
        canon_gds = os.path.join(GDS_DIR, "soi_sbend.gds")
        shutil.copy2(os.path.join(work_gds_dir, "bend_L8.0.gds"), canon_gds)
        gds_meta["canonical_gds"] = dict(gds_meta["bend_L8.0"], gds_path=canon_gds)

    mp.all_wait()

    # Save native sim.plot2D layout check PNG on master (for canonical L = 8.0 um and tight L = 2.0 um)
    if mp.am_master():
        p2d, c2d, s2d, m1_v, m2_v, _ = load_gds_into_meep(
            os.path.join(GDS_DIR, "soi_sbend.gds"), mp.Medium(index=n_slab), three_d=False
        )
        sim_plot = mp.Simulation(
            cell_size=c2d.size,
            resolution=32,
            geometry=p2d,
            default_material=mp.Medium(index=N_SIO2),
            boundary_layers=[mp.PML(DPML)],
            sources=[
                mp.EigenModeSource(
                    src=mp.GaussianSource(FCEN, fwidth=DF_SRC),
                    center=s2d.center,
                    size=s2d.size,
                    eig_band=1,
                    eig_parity=mp.EVEN_Z,
                    eig_match_freq=True,
                )
            ],
        )
        sim_plot.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=m1_v.center, size=m1_v.size))
        sim_plot.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=m2_v.center, size=m2_v.size))
        fig, ax = plt.subplots(figsize=(7.6, 4.4), dpi=160)
        sim_plot.plot2D(ax=ax)
        ax.set_title("Meep native sim.plot2D — Imported soi_sbend.gds (L = 8.0 um, dy = 2.0 um)", fontsize=11)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT_DIR, "00_native_layout.png"), bbox_inches="tight")
        plt.close(fig)
        sim_plot.reset_meep()

    mp.all_wait()

    # --- 1. 2D EIM S-Bend Length Sweep (res = 32) ---
    if mp.am_master():
        print(f"[1/4] Running 2D EIM S-bend sweep (n_slab = {n_slab:.6f}, res = 32)...")
    sweep_2d = {}
    dft_saved = {}
    ref_cache_32 = {}
    for L in lengths_2d:
        ref_res = run_gds_sparam(os.path.join(work_gds_dir, f"ref_L{L}.gds"), n_slab, resolution=32, three_d=False)
        ref_cache_32[L] = ref_res
        want_dft = L in (2.0, 8.0)
        dev_res = run_gds_sparam(
            os.path.join(work_gds_dir, f"bend_L{L}.gds"),
            n_slab,
            resolution=32,
            three_d=False,
            ref_p1_data=ref_res["p1_data"],
            capture_dft=want_dft,
        )
        summary = summarize_sparam(dev_res, ref_res)
        if mp.am_master():
            meta_L = gds_meta[f"bend_L{L}"]
            summary["length_x_um"] = L
            summary["min_bend_radius_um"] = round(meta_L["min_bend_radius_um"], 4)
            summary["pdk_drc_clean_3p5um"] = meta_L["pdk_drc_clean_3p5um"]
            summary["neff_2d_channel"] = round(ref_res["neff_mpb"], 5)
            sweep_2d[str(L)] = summary
            print(
                f"  2D L={L:4.1f} um | R_min={meta_L['min_bend_radius_um']:5.3f} um | "
                f"T={summary['at_1550nm']['t_mode']:.5f} (IL={summary['at_1550nm']['il_db']:.4f} dB) | "
                f"RL={summary['at_1550nm']['rl_db']:.1f} dB"
            )
            if want_dft and dev_res["ey_dft"] is not None:
                dft_saved[f"ey_dft_2d_L{int(L)}"] = dev_res["ey_dft"]
                dft_saved[f"dft_size_2d_L{int(L)}"] = np.array(dev_res["dft_size"], dtype=np.float32)

    # --- 2. Truncated-Before-PML GDS Facet Trap Diagnostic (L = 8.0 um, res = 32) ---
    if mp.am_master():
        print("[2/4] Running GDS PML-truncation facet reflection diagnostic (L = 8.0 um)...")
    trunc_dev = run_gds_sparam(
        os.path.join(work_gds_dir, "bend_L8_trunc.gds"),
        n_slab,
        resolution=32,
        three_d=False,
        ref_p1_data=ref_cache_32[8.0]["p1_data"],
    )
    trunc_summary = summarize_sparam(trunc_dev, ref_cache_32[8.0])
    if mp.am_master():
        print(
            f"  Truncated leads L=8.0 um: IL={trunc_summary['at_1550nm']['il_db']:.3f} dB "
            f"(band max {trunc_summary['band_max_il_db']:.3f} dB), RL={trunc_summary['at_1550nm']['rl_db']:.2f} dB!"
        )

    # --- 3. 2D Resolution Convergence Ladder (res = 24, 32, 48 at L = 3.0 & 8.0 um) ---
    if mp.am_master():
        print("[3/4] Running 2D resolution convergence ladder (res = 24, 32, 48)...")
    convergence_2d = {}
    for res in (24, 32, 48):
        convergence_2d[str(res)] = {}
        for L in (3.0, 8.0):
            if res == 32 and mp.am_master():
                convergence_2d[str(res)][str(L)] = sweep_2d[str(L)]["at_1550nm"]
                continue
            if res != 32:
                r_ref = run_gds_sparam(os.path.join(work_gds_dir, f"ref_L{L}.gds"), n_slab, resolution=res, three_d=False)
                r_dev = run_gds_sparam(
                    os.path.join(work_gds_dir, f"bend_L{L}.gds"),
                    n_slab,
                    resolution=res,
                    three_d=False,
                    ref_p1_data=r_ref["p1_data"],
                )
                s_conv = summarize_sparam(r_dev, r_ref)["at_1550nm"]
                if mp.am_master():
                    convergence_2d[str(res)][str(L)] = s_conv
                    print(f"  res={res:2d} L={L:3.1f} um -> T={s_conv['t_mode']:.5f} (IL={s_conv['il_db']:.4f} dB)")

    # Capture 2D time-domain pulse frames for L = 2.0 um (radiating) and L = 8.0 um (clean guided)
    if mp.am_master():
        print("  Capturing 2D time-domain Re(Ey) wave animation frames (L=2.0 vs L=8.0 um)...")
    frames_L2, times_L2, eps_L2, size_L2 = capture_wave_frames(
        os.path.join(work_gds_dir, "bend_L2.0.gds"), n_slab, resolution=32, n_frames=36
    )
    frames_L8, times_L8, eps_L8, size_L8 = capture_wave_frames(
        os.path.join(work_gds_dir, "bend_L8.0.gds"), n_slab, resolution=32, n_frames=36
    )
    if mp.am_master():
        dft_saved.update(
            {
                "frames_L2": frames_L2,
                "times_L2": times_L2,
                "eps_L2": eps_L2,
                "size_L2": np.array(size_L2, dtype=np.float32),
                "frames_L8": frames_L8,
                "times_L8": times_L8,
                "eps_L8": eps_L8,
                "size_L8": np.array(size_L8, dtype=np.float32),
            }
        )

    # --- 4. Full 3D 220 nm SOI Cross-Check (500 x 220 nm Si in SiO2, Mirror(Z,+1), res = 24) ---
    sweep_3d = {}
    if not args.skip_3d:
        if mp.am_master():
            print("[4/4] Running Full 3D 220 nm SOI cross-check (L = 2.0, 4.0, 8.0 um, res = 24, Mirror Z +1)...", flush=True)
        # Single straight 3D reference (identical Port 1 pixel alignment across L = 2, 4, 8 um at res = 24)
        ref3 = run_gds_sparam(
            os.path.join(work_gds_dir, "ref_L4.0.gds"),
            N_SI,
            resolution=24,
            three_d=True,
            decay_thresh=1e-6,
        )
        if mp.am_master():
            print(f"  3D straight ref done in {ref3['elapsed_s']:.1f} s (n_eff_3D = {ref3['neff_mpb']:.4f})", flush=True)
        for L in lengths_3d:
            want_3d_dft = L in (2.0, 8.0)
            dev3 = run_gds_sparam(
                os.path.join(work_gds_dir, f"bend_L{L}.gds"),
                N_SI,
                resolution=24,
                three_d=True,
                ref_p1_data=ref3["p1_data"],
                decay_thresh=1e-6,
                capture_dft=want_3d_dft,
            )
            s3 = summarize_sparam(dev3, ref3)
            if mp.am_master():
                s3["length_x_um"] = L
                s3["neff_3d_channel"] = round(ref3["neff_mpb"], 5)
                sweep_3d[str(L)] = s3
                print(
                    f"  3D L={L:4.1f} um | n_eff_3D={ref3['neff_mpb']:.4f} | "
                    f"T={s3['at_1550nm']['t_mode']:.5f} (IL={s3['at_1550nm']['il_db']:.4f} dB) | "
                    f"RL={s3['at_1550nm']['rl_db']:.1f} dB | fwd_res={s3['fwd_sub_residual_max']:.2e} ({dev3['elapsed_s']:.1f} s)",
                    flush=True,
                )
                if want_3d_dft and dev3["ey_dft"] is not None:
                    dft_saved[f"ey_dft_3d_L{int(L)}"] = dev3["ey_dft"]
                    dft_saved[f"dft_size_3d_L{int(L)}"] = np.array(dev3["dft_size"], dtype=np.float32)

    if mp.am_master():
        canon_gds = os.path.join(GDS_DIR, "soi_sbend.gds")
        gds_sha256 = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()
        result_payload = {
            "lesson": 29,
            "slug": "soi-sbend-gds",
            "meep_version": mp.__version__,
            "gdsfactory_version": gf.__version__,
            "gdstk_version": gdstk.__version__,
            "platform": {
                "stack": "Symmetric SiO2-clad 220 nm SOI strip waveguide",
                "w_core_um": W_WG,
                "t_si_um": T_SI,
                "n_si": N_SI,
                "n_sio2": N_SIO2,
                "n_slab_te0_1550nm": round(n_slab, 6),
                "offset_y_um": OFFSET_Y,
                "wvl_center_um": WVL0,
                "wvl_band_um": [WVL_MIN, WVL_MAX],
                "gds_layers": {
                    "SI_CORE": list(LAYER_SI),
                    "FDTD_CELL": list(LAYER_CELL),
                    "PORT1_MON": list(LAYER_PORT1),
                    "PORT2_MON": list(LAYER_PORT2),
                    "EIGENMODE_SRC": list(LAYER_SRC),
                },
            },
            "canonical_gds": {
                "path": "assets/gds/soi_sbend.gds",
                "sha256": gds_sha256,
                "length_x_um": 8.0,
                "offset_y_um": OFFSET_Y,
                "min_bend_radius_um": round(gds_meta["canonical_gds"]["min_bend_radius_um"], 4),
                "pdk_drc_clean_3p5um": True,
            },
            "sweep_2d_eim_res32": sweep_2d,
            "truncation_trap_L8_res32": trunc_summary,
            "convergence_2d_at_1550nm": convergence_2d,
            "sweep_3d_soi_res24": sweep_3d,
            "total_runtime_s": round(time.time() - t_start, 2),
        }
        with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result_payload, f, indent=2)
        np.savez_compressed(os.path.join(OUT_DIR, "fields_and_frames.npz"), **dft_saved)
        print(f"DONE in {result_payload['total_runtime_s']:.1f} s -> saved assets/meep/29/result.json & assets/gds/soi_sbend.gds")


if __name__ == "__main__":
    main()
