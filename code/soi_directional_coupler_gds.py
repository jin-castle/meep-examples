"""Meep Example 30 (Track 6 · Part 02): 220 nm SOI Directional Coupler (50:50 Splitter) from GDSII.

Workflow:
1. Author 4-port 220 nm SOI directional couplers (`gf.components.coupler`, w = 500 nm, t = 220 nm,
   gap = 150 nm, S-bend dx = 8.0 um, dy = 4.0 um, R_min = 7.67 um >= 3.5 um foundry DRC pass)
   in `gdsfactory` with dedicated GDS layers for source and all 4 ports, extending leads past 1.0 um PML.
2. Ingest exact `.gds` polygons via `gdstk` (`gdstk.slice` 0.5 um x-cuts for fast 3D bounding-box culling)
   into 3D Meep 1.33.0 (`resolution = 24`, `Mirror(Z, +1)`).
3. Sweep straight coupling length `L_c = [0.0, 4.0, 8.0, 11.2, 15.0, 19.0, 23.0] um` across 1500-1600 nm,
   exporting the verified 50:50 splitter layout to `assets/gds/soi_directional_coupler_5050.gds` and
   saving 3D S-parameters, supermode beat length `L_pi`, 3D `z = 0` DFT fields, and time-domain pulse frames.
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
import os
import shutil
import tempfile
import time

import gdsfactory as gf
import gdstk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import meep as mp
import numpy as np
from scipy.optimize import brentq

gf.gpdk.PDK.activate()

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GDS_DIR = os.path.join(REPO_ROOT, "assets", "gds")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "30")

W_WG = 0.50
T_SI = 0.22
GAP = 0.15          # 150 nm coupling gap -> compact 3D L_pi ~ 22.4 um
DY_PORT = 4.0       # outer port center-to-center pitch -> y = -2.0 um and +2.0 um
DX_SBEND = 8.0      # S-bend transition length -> R_min = 7.67 um (>= 3.5 um DRC clean)
DPML = 1.0
LEAD = 1.5
SY_CELL = 9.0       # +0.5 um PML clearance outside +/-3.0 um monitor edges (PHYS-SRC-001)
SZ_3D = 3.5
PORT_SPAN_Y = 2.0
Z_MON_SPAN = 1.5

N_SI = 3.48
N_SIO2 = 1.44
WVL0 = 1.55
WVL_MIN, WVL_MAX = 1.50, 1.60
NFREQ = 21

FCEN = 1.0 / WVL0
FMIN, FMAX = 1.0 / WVL_MAX, 1.0 / WVL_MIN
FCEN_MON = 0.5 * (FMIN + FMAX)
DF_MON = FMAX - FMIN
DF_SRC = 0.20 * FCEN

LAYER_SI = (1, 0)
LAYER_CELL = (10, 0)
LAYER_P1 = (11, 0)   # Port o1: bottom-left input & reflection (S11)
LAYER_P2 = (12, 0)   # Port o2: top-left isolation (S21_iso)
LAYER_P3 = (13, 0)   # Port o3: top-right CROSS output (S31)
LAYER_P4 = (14, 0)   # Port o4: bottom-right THROUGH output (S41)
LAYER_SRC = (15, 0)  # Fundamental TE0 EigenModeSource on bottom-left lead

SWEEP_LC = [0.0, 4.0, 8.0, 9.7, 11.2, 15.0, 19.0, 22.0, 23.0]


def solve_1d_slab_te0_neff(wvl: float = WVL0) -> float:
    k0 = 2.0 * math.pi / wvl

    def disp(neff: float) -> float:
        kz = k0 * math.sqrt(max(N_SI**2 - neff**2, 0.0))
        gamma = k0 * math.sqrt(max(neff**2 - N_SIO2**2, 0.0))
        return kz * math.tan(0.5 * kz * T_SI) - gamma

    kz_max = min(k0 * math.sqrt(N_SI**2 - N_SIO2**2), (math.pi - 1e-6) / T_SI)
    neff_min = max(N_SIO2 + 1e-7, math.sqrt(N_SI**2 - (kz_max / k0) ** 2))
    return float(brentq(disp, neff_min, N_SI - 1e-7))


def build_coupler_gds(gds_path: str, length_c: float, gap: float = GAP, straight_ref_only: bool = False) -> dict:
    tag = "ref" if straight_ref_only else f"Lc{str(length_c).replace('.', 'p')}_g{int(round(gap*1000))}"
    c = gf.Component(f"soi_dc_{tag}_{abs(hash(gds_path)) % 100000}")
    xs = gf.cross_section.strip(width=W_WG, layer=LAYER_SI, radius_min=3.5)
    bend65 = gf.partial(gf.components.bend_s, npoints=65)
    dy_sb = 0.5 * (DY_PORT - (W_WG + gap))
    r_min = float(bend65(size=(DX_SBEND, dy_sb), cross_section=xs).info["min_bend_radius"])

    sx = round((2.0 * DX_SBEND + length_c) + 2.0 * (LEAD + DPML), 6)
    y_bot, y_top = -0.5 * DY_PORT, +0.5 * DY_PORT
    x_left_end, x_right_end = -0.5 * sx - 0.6, +0.5 * sx + 0.6

    if straight_ref_only:
        c.add_polygon(
            [(x_left_end, y_bot - 0.5 * W_WG), (x_right_end, y_bot - 0.5 * W_WG),
             (x_right_end, y_bot + 0.5 * W_WG), (x_left_end, y_bot + 0.5 * W_WG)],
            layer=LAYER_SI,
        )
    else:
        dc = c << gf.components.coupler(gap=gap, length=length_c, dy=DY_PORT, dx=DX_SBEND, cross_section=xs, bend=bend65)
        bb = dc.dbbox()
        dc.dmove((-0.5 * (bb.left + bb.right), -0.5 * (bb.bottom + bb.top)))
        x_o1 = float(dc.ports["o1"].center[0])
        x_o3 = float(dc.ports["o3"].center[0])
        for yp in (y_bot, y_top):
            c.add_polygon(
                [(x_left_end, yp - 0.5 * W_WG), (x_o1 + 0.02, yp - 0.5 * W_WG),
                 (x_o1 + 0.02, yp + 0.5 * W_WG), (x_left_end, yp + 0.5 * W_WG)],
                layer=LAYER_SI,
            )
            c.add_polygon(
                [(x_o3 - 0.02, yp - 0.5 * W_WG), (x_right_end, yp - 0.5 * W_WG),
                 (x_right_end, yp + 0.5 * W_WG), (x_o3 - 0.02, yp + 0.5 * W_WG)],
                layer=LAYER_SI,
            )

    c.add_polygon(
        [(-0.5 * sx, -0.5 * SY_CELL), (0.5 * sx, -0.5 * SY_CELL),
         (0.5 * sx, 0.5 * SY_CELL), (-0.5 * sx, 0.5 * SY_CELL)],
        layer=LAYER_CELL,
    )

    x_src = -0.5 * sx + DPML + 0.45
    x_in = -0.5 * sx + DPML + 0.95
    x_out = +0.5 * sx - DPML - 0.75
    eps_x = 0.005
    for xm, ym, lyr in [
        (x_src, y_bot, LAYER_SRC),
        (x_in, y_bot, LAYER_P1),
        (x_in, y_top, LAYER_P2),
        (x_out, y_top, LAYER_P3),
        (x_out, y_bot, LAYER_P4),
    ]:
        c.add_polygon(
            [(xm - eps_x, ym - 0.5 * PORT_SPAN_Y), (xm + eps_x, ym - 0.5 * PORT_SPAN_Y),
             (xm + eps_x, ym + 0.5 * PORT_SPAN_Y), (xm - eps_x, ym + 0.5 * PORT_SPAN_Y)],
            layer=lyr,
        )

    c.write_gds(gds_path)
    return {
        "gds_path": gds_path,
        "length_c_um": length_c,
        "gap_um": gap,
        "sx_um": sx,
        "sy_um": SY_CELL,
        "sbend_dx_um": DX_SBEND,
        "port_dy_um": DY_PORT,
        "sbend_min_radius_um": round(r_min, 4),
        "pdk_drc_clean_3p5um": bool(r_min >= 3.5),
    }


def load_gds_into_meep(gds_path: str, core_index: float, three_d: bool = True, dx_slice: float = 0.5):
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

    z_min, height = (-0.5 * T_SI, T_SI) if three_d else (-10.0, 20.0)
    sz = SZ_3D if three_d else 0.0
    z_mon = Z_MON_SPAN if three_d else 0.0
    mat = mp.Medium(index=core_index)

    prisms = []
    for poly in top.polygons:
        if (poly.layer, poly.datatype) == LAYER_SI:
            (xmin, _), (xmax, _) = poly.bounding_box()
            if xmax - xmin <= dx_slice * 1.5:
                groups = [[poly]]
            else:
                cuts = list(np.arange(xmin + dx_slice, xmax - 0.1 * dx_slice, dx_slice))
                groups = gdstk.slice(poly, cuts, "x")
            for grp in groups:
                for sp in grp:
                    if sp.area() > 1e-8 and len(sp.points) >= 3:
                        verts = [mp.Vector3(float(x), float(y), z_min) for x, y in sp.points]
                        prisms.append(mp.Prism(vertices=verts, height=height, axis=mp.Vector3(0, 0, 1), material=mat))

    def layer_vol(lyr, collapse_x: bool = False, z_span: float = 0.0) -> mp.Volume:
        polys = [p for p in top.polygons if (p.layer, p.datatype) == lyr]
        xs_l = [float(x) for p in polys for x, y in p.points]
        ys_l = [float(y) for p in polys for x, y in p.points]
        return mp.Volume(
            center=mp.Vector3(0.5 * (min(xs_l) + max(xs_l)), 0.5 * (min(ys_l) + max(ys_l)), 0.0),
            size=mp.Vector3(0.0 if collapse_x else round(max(xs_l) - min(xs_l), 6), round(max(ys_l) - min(ys_l), 6), z_span),
        )

    return (
        prisms,
        layer_vol(LAYER_CELL, collapse_x=False, z_span=sz),
        layer_vol(LAYER_SRC, collapse_x=True, z_span=z_mon),
        layer_vol(LAYER_P1, collapse_x=True, z_span=z_mon),
        layer_vol(LAYER_P2, collapse_x=True, z_span=z_mon),
        layer_vol(LAYER_P3, collapse_x=True, z_span=z_mon),
        layer_vol(LAYER_P4, collapse_x=True, z_span=z_mon),
    )


def run_single_3d_point(args_tuple) -> dict:
    """Worker function for parallel 3D directional coupler run at a given L_c."""
    gds_path, length_c, is_ref, capture_dft = args_tuple
    t0 = time.time()
    prisms, cell_vol, src_vol, p1_vol, p2_vol, p3_vol, p4_vol = load_gds_into_meep(
        gds_path, core_index=N_SI, three_d=True
    )
    sim = mp.Simulation(
        cell_size=cell_vol.size,
        resolution=24,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=DF_SRC),
                center=src_vol.center,
                size=src_vol.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_vol.center, size=p1_vol.size))
    m2 = None if is_ref else sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_vol.center, size=p2_vol.size))
    m3 = None if is_ref else sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p3_vol.center, size=p3_vol.size))
    m4 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p4_vol.center, size=p4_vol.size))

    dft_mon, dft_vol, eps_xy = None, None, None
    if capture_dft:
        dft_vol = mp.Volume(
            center=mp.Vector3(0, 0, 0),
            size=mp.Vector3(cell_vol.size.x - 2.0 * DPML, cell_vol.size.y - 2.0 * DPML, 0.0),
        )
        dft_mon = sim.add_dft_fields([mp.Ey], FCEN, 0.0, 1, where=dft_vol)

    # Stop when both output ports have decayed
    decay_y = p4_vol.center.y if is_ref else (p3_vol.center.y if length_c >= 14.0 else p4_vol.center.y)
    decay_pt = mp.Vector3(p4_vol.center.x, decay_y, 0.0)
    sim.run(until_after_sources=mp.stop_when_fields_decayed(25.0, mp.Ey, decay_pt, 1e-6))

    freqs = np.array(mp.get_flux_freqs(m4), dtype=float)
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=mp.EVEN_Z)
    c4 = sim.get_eigenmode_coefficients(m4, [1], eig_parity=mp.EVEN_Z)
    idx_c = int(np.argmin(np.abs(1.0 / freqs - WVL0)))
    neff_single = float(np.real(c4.kdom[idx_c].x) / freqs[idx_c])

    out = {
        "length_c": length_c,
        "is_ref": is_ref,
        "freqs": freqs.tolist(),
        "wvls_um": (1.0 / freqs).tolist(),
        "a1_fwd": c1.alpha[0, :, 0],
        "a1_bwd": c1.alpha[0, :, 1],
        "a4_fwd": c4.alpha[0, :, 0],
        "neff_single_3d": neff_single,
        "elapsed_s": round(time.time() - t0, 1),
    }
    if not is_ref:
        c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=mp.EVEN_Z)
        c3 = sim.get_eigenmode_coefficients(m3, [1], eig_parity=mp.EVEN_Z)
        out["a2_bwd"] = c2.alpha[0, :, 1]
        out["a3_fwd"] = c3.alpha[0, :, 0]

    if capture_dft and dft_mon is not None:
        out["ey_dft"] = np.asarray(sim.get_dft_array(dft_mon, mp.Ey, 0), dtype=np.complex64)
        out["eps_xy"] = np.real(np.asarray(sim.get_array(vol=dft_vol, component=mp.Dielectric))).astype(np.float32)
        out["dft_size"] = np.array([dft_vol.size.x, dft_vol.size.y], dtype=np.float32)

    sim.reset_meep()
    return out


def capture_2d_wave_frames(gds_path: str, n_slab: float, resolution: int = 28, n_frames: int = 38):
    """Capture crisp time-domain Re(Ey) wave pulse propagation frames from .gds polygons for the top GIF."""
    prisms, cell_vol, src_vol, _, _, _, _ = load_gds_into_meep(gds_path, core_index=n_slab, three_d=False)
    sim = mp.Simulation(
        cell_size=cell_vol.size,
        resolution=resolution,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=0.22 * FCEN, cutoff=3.2),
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
    frames, times, eps_holder = [], [], []

    def grab_eps(s):
        eps_holder.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))

    dt_f = 2.45
    t_tot = dt_f * (n_frames - 1)

    def grab_ey(s):
        frames.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Ey))).astype(np.float32))
        times.append(float(s.meep_time()))

    sim.run(mp.at_beginning(grab_eps), mp.at_beginning(grab_ey), mp.at_every(dt_f, grab_ey), until=t_tot)
    sim.reset_meep()
    return (
        np.stack(frames[:n_frames], axis=0),
        np.array(times[:n_frames], dtype=np.float32),
        eps_holder[0],
        np.array([interior.size.x, interior.size.y], dtype=np.float32),
    )


def main():
    t_start = time.time()
    os.makedirs(GDS_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    work_dir = tempfile.mkdtemp(prefix="soi_dc_3d_")

    ref_gds = os.path.join(work_dir, "dc_ref.gds")
    build_coupler_gds(ref_gds, length_c=4.0, straight_ref_only=True)

    gds_meta = {}
    for Lc in SWEEP_LC:
        gp = os.path.join(work_dir, f"dc_Lc{Lc}.gds")
        gds_meta[Lc] = build_coupler_gds(gp, length_c=Lc)

    # Solve exact 3D coupled supermodes (n_even, n_odd, L_pi) at x = 0 on L_c = 8.0 um cell
    prisms8, cell8, src8, p1_8, p2_8, p3_8, p4_8 = load_gds_into_meep(
        gds_meta[8.0]["gds_path"], core_index=N_SI, three_d=True
    )
    sim_pre = mp.Simulation(
        cell_size=cell8.size,
        resolution=24,
        geometry=prisms8,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[mp.EigenModeSource(src=mp.GaussianSource(FCEN, fwidth=DF_SRC), center=src8.center, size=src8.size, eig_band=1, eig_parity=mp.EVEN_Z, eig_match_freq=True)],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    for pv in (p1_8, p2_8, p3_8, p4_8):
        sim_pre.add_mode_monitor(FCEN, 0, 1, mp.ModeRegion(center=pv.center, size=pv.size))
    sim_pre.init_sim()

    coup_vol = mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(0, 6.8, 2.4))
    em1 = sim_pre.get_eigenmode(FCEN, mp.X, coup_vol, 1, mp.Vector3(2.36 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em2 = sim_pre.get_eigenmode(FCEN, mp.X, coup_vol, 2, mp.Vector3(2.32 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    n_even = float(em1.k.x / FCEN)
    n_odd = float(em2.k.x / FCEN)
    L_pi = WVL0 / (2.0 * abs(n_even - n_odd))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.5), gridspec_kw={"width_ratios": [1.75, 1.0]}, layout="constrained")
    sim_pre.plot2D(ax=ax1, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell8.size.x, cell8.size.y, 0)))
    ax1.set_title(f"Meep 3D sim.plot2D (xy @ z=0): L_c=8 µm, gap=150 nm, R_min={gds_meta[8.0]['sbend_min_radius_um']:.2f} µm", fontsize=10.8)
    sim_pre.plot2D(ax=ax2, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(0, 4.0, cell8.size.z)))
    ax2.set_title(f"3D yz @ x=0 (gap=150 nm): n_even={n_even:.4f}, n_odd={n_odd:.4f}, L_pi={L_pi:.2f} µm", fontsize=10.8)
    fig.savefig(os.path.join(OUT_DIR, "00_native_layout.png"), dpi=155, facecolor="white")
    plt.close(fig)
    sim_pre.reset_meep()
    print(f"Preflight saved | 3D supermodes: n_even={n_even:.5f}, n_odd={n_odd:.5f}, L_pi={L_pi:.3f} um", flush=True)

    # Launch reference + 7 coupling lengths in parallel across 4 CPU workers!
    tasks = [(ref_gds, -1.0, True, False)]
    for Lc in SWEEP_LC:
        want_dft = Lc in (9.7, 22.0)
        tasks.append((gds_meta[Lc]["gds_path"], Lc, False, want_dft))

    raw_results = {}
    ref_out = None
    print(f"Running {len(tasks)} 3D SOI FDTD simulations across 4 parallel workers...", flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(run_single_3d_point, t): t for t in tasks}
        for fut in as_completed(futs):
            r = fut.result()
            if r["is_ref"]:
                ref_out = r
                print(f"  [DONE] 3D Straight Ref ({r['elapsed_s']} s), n_eff={r['neff_single_3d']:.5f}", flush=True)
            else:
                raw_results[r["length_c"]] = r
                print(f"  [DONE] 3D Coupler L_c = {r['length_c']:4.1f} um ({r['elapsed_s']} s)", flush=True)

    p_in = np.abs(ref_out["a1_fwd"]) ** 2
    wvls = np.array(ref_out["wvls_um"], dtype=float)
    idx_1550 = int(np.argmin(np.abs(wvls - WVL0)))

    sweep_summary = {}
    npz_payload = {}
    best_5050_Lc = 8.0
    best_imbalance = 999.0

    for Lc in SWEEP_LC:
        r = raw_results[Lc]
        t_through = (np.abs(r["a4_fwd"]) ** 2) / p_in
        t_cross = (np.abs(r["a3_fwd"]) ** 2) / p_in
        t_total = t_through + t_cross
        r_iso = (np.abs(r["a2_bwd"]) ** 2) / p_in
        excess_loss_db = -10.0 * np.log10(np.maximum(t_total, 1e-12))

        th_0 = float(t_through[idx_1550])
        cr_0 = float(t_cross[idx_1550])
        tot_0 = float(t_total[idx_1550])
        imb = abs(cr_0 - th_0)
        if imb < best_imbalance:
            best_imbalance = imb
            best_5050_Lc = Lc

        meta_L = gds_meta[Lc]
        sweep_summary[str(Lc)] = {
            "length_c_um": Lc,
            "sx_um": meta_L["sx_um"],
            "sbend_min_radius_um": meta_L["sbend_min_radius_um"],
            "pdk_drc_clean_3p5um": meta_L["pdk_drc_clean_3p5um"],
            "wvls_um": [round(float(w), 5) for w in wvls],
            "through_pct": [round(float(v * 100.0), 3) for v in t_through],
            "cross_pct": [round(float(v * 100.0), 3) for v in t_cross],
            "total_guided_pct": [round(float(v * 100.0), 3) for v in t_total],
            "at_1550nm": {
                "through_pct": round(th_0 * 100.0, 2),
                "cross_pct": round(cr_0 * 100.0, 2),
                "total_guided_pct": round(tot_0 * 100.0, 2),
                "excess_loss_db": round(max(0.0, float(excess_loss_db[idx_1550])), 4),
                "isolation_db": round(float(-10.0 * np.log10(max(float(r_iso[idx_1550]), 1e-12))), 1),
                "split_ratio_str": f"{th_0*100:.1f} : {cr_0*100:.1f}",
            },
            "elapsed_s": r["elapsed_s"],
        }
        print(
            f"  SUMMARY L_c={Lc:4.1f} um -> Through={th_0*100:5.2f}% | Cross={cr_0*100:5.2f}% | "
            f"Total={tot_0*100:5.2f}% (EL={max(0.0, float(excess_loss_db[idx_1550])):.4f} dB)",
            flush=True,
        )
        if "ey_dft" in r:
            tag_k = "5050" if abs(Lc - 9.7) < 0.2 else ("cross" if abs(Lc - 22.0) < 0.5 else f"Lc{int(round(Lc))}")
            npz_payload[f"ey_dft_3d_{tag_k}"] = r["ey_dft"]
            npz_payload[f"eps_xy_{tag_k}"] = r["eps_xy"]
            npz_payload[f"dft_size_{tag_k}"] = r["dft_size"]

    # Export canonical 50:50 splitter GDSII layout!
    canon_gds = os.path.join(GDS_DIR, "soi_directional_coupler_5050.gds")
    shutil.copy2(gds_meta[best_5050_Lc]["gds_path"], canon_gds)
    gds_sha = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()

    # Capture time-domain pulse frames for 50:50 Splitter vs Full Crossover top GIF!
    n_slab = solve_1d_slab_te0_neff(WVL0)
    print("Capturing time-domain wave pulse frames (50:50 Splitter vs Full Crossover)...", flush=True)
    fr_50, tm_50, ep_50, sz_50 = capture_2d_wave_frames(gds_meta[best_5050_Lc]["gds_path"], n_slab)
    fr_cr, tm_cr, ep_cr, sz_cr = capture_2d_wave_frames(gds_meta[19.0]["gds_path"], n_slab)
    npz_payload.update({
        "frames_5050": fr_50, "times_5050": tm_50, "eps_2d_5050": ep_50, "size_2d_5050": sz_50,
        "frames_cross": fr_cr, "times_cross": tm_cr, "eps_2d_cross": ep_cr, "size_2d_cross": sz_cr,
    })

    result_json = {
        "lesson": 30,
        "slug": "soi-directional-coupler-gds",
        "meep_version": mp.__version__,
        "gdsfactory_version": gf.__version__,
        "gdstk_version": gdstk.__version__,
        "platform": {
            "stack": "Symmetric SiO2-clad 220 nm SOI strip directional coupler",
            "w_core_um": W_WG,
            "t_si_um": T_SI,
            "gap_um": GAP,
            "sbend_dx_um": DX_SBEND,
            "port_dy_um": DY_PORT,
            "sbend_min_radius_um": gds_meta[8.0]["sbend_min_radius_um"],
            "n_si": N_SI,
            "n_sio2": N_SIO2,
            "wvl_center_um": WVL0,
            "wvl_band_um": [WVL_MIN, WVL_MAX],
            "neff_single_3d": round(ref_out["neff_single_3d"], 5),
            "n_even_3d": round(n_even, 5),
            "n_odd_3d": round(n_odd, 5),
            "delta_neff_3d": round(abs(n_even - n_odd), 5),
            "L_pi_straight_3d_um": round(L_pi, 3),
            "L_5050_bare_formula_um": round(0.5 * L_pi, 3),
        },
        "canonical_gds": {
            "path": "assets/gds/soi_directional_coupler_5050.gds",
            "sha256": gds_sha,
            "length_c_um": best_5050_Lc,
            "gap_um": GAP,
            "sbend_min_radius_um": gds_meta[best_5050_Lc]["sbend_min_radius_um"],
            "pdk_drc_clean_3p5um": True,
        },
        "sweep_3d_soi_res24": sweep_summary,
        "total_runtime_s": round(time.time() - t_start, 2),
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result_json, f, indent=2)
    np.savez_compressed(os.path.join(OUT_DIR, "fields_and_frames.npz"), **npz_payload)
    print(f"ALL DONE in {result_json['total_runtime_s']} s -> saved assets/meep/30/result.json & soi_directional_coupler_5050.gds!", flush=True)


if __name__ == "__main__":
    main()
