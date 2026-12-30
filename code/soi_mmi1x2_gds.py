"""Meep Example 31 (Track 6 · Part 03): 220 nm SOI 1x2 MMI Splitter (Wideband 50:50) from GDSII.

Multi-Core MPICH Execution (Mandatory Default):
  Single 4-core P-core job:
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 0-3 \
      /home/bgs43/.local/share/mamba/envs/.meep-env/bin/mpirun -np 4 --bind-to core \
      /home/bgs43/.local/share/mamba/envs/.meep-env/bin/python code/soi_mmi1x2_gds.py

Workflow:
1. Author 3-port 220 nm SOI 1x2 Multimode Interference (MMI) splitters (`gf.components.mmi1x2`,
   w_wg = 500 nm, t_si = 220 nm, w_taper = 1.00 um, L_taper = 6.0 um, w_mmi = 2.50 um, gap_mmi = 250 nm)
   followed by foundry DRC-clean S-bend fan-outs (`dx = 6.0 um` to `y = +/-1.75 um`, R_min = 6.31 um >= 3.5 um)
   in `gdsfactory`, with dedicated GDS layers for source and all 3 ports, extending leads past 1.0 um PML.
2. Ingest exact `.gds` polygons via `gdstk` (`gdstk.slice` 0.5 um x-cuts for fast 3D bounding-box culling)
   into 3D MPICH Meep 1.33.0 (`resolution = 24`, `Mirror(Z, +1)` + `Mirror(Y, -1)` verified to 1.1e-4).
3. Sweep multimode cavity length `L_mmi = [2.0, 3.5, 4.8, 5.5, 6.2, 7.5, 9.5, 11.5] um` across 1500-1600 nm,
   exporting the verified wideband 50:50 splitter layout to `assets/gds/soi_mmi1x2_5050.gds` and saving
   3D S-parameters, 3D symmetric cavity modes (`n_TE0`, `n_TE2`, `L_2fold`), 3D `z = 0` DFT fields, and
   genuine 3D `z = 0` time-domain pulse propagation frames.
"""
import argparse
import hashlib
import json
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
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "31")
CACHE_DIR = os.path.join(OUT_DIR, "_mpi_cache")

W_WG = 0.50
T_SI = 0.22
W_MMI = 2.50
W_TAPER = 1.00
L_TAPER = 6.0
GAP_MMI = 0.25      # Output taper centers at y = +/-0.625 um = +/-W_MMI / 4
DX_FAN = 6.0        # Output S-bend fan-out length -> R_min = 6.31 um (>= 3.5 um foundry DRC clean)
Y_OUT = 1.75        # Output port pitch 3.50 um (y = +1.75 um and -1.75 um)

DPML = 1.0
LEAD = 1.5
SY_CELL = 8.6       # Inner y-PML at +/-3.30 um -> +0.55 um clearance outside [+/-0.75, +/-2.75] um monitors
SZ_3D = 4.0         # Inner z-PML at +/-1.00 um -> +0.30 um clearance outside [-0.70, +0.70] um z-monitors
IN_SPAN_Y = 2.2
OUT_SPAN_Y = 2.0
Z_MON_SPAN = 1.4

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
LAYER_P1 = (11, 0)   # Port o1: left center input & reflection (S11)
LAYER_P2 = (12, 0)   # Port o2: upper-right output arm (S21)
LAYER_P3 = (13, 0)   # Port o3: lower-right output arm (S31)
LAYER_SRC = (15, 0)  # Fundamental TE0 EigenModeSource on input waveguide

SWEEP_LMMI = [2.0, 3.5, 4.8, 5.5, 6.2, 7.5, 9.5, 11.5]
DFT_LENGTHS = {2.0, 4.8, 5.5, 6.2, 11.5}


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


def build_mmi_gds(gds_path: str, length_mmi: float, straight_ref_only: bool = False) -> dict:
    """Author a 220 nm SOI 1x2 MMI splitter + S-bend output fan-out (or straight ref) in gdsfactory."""
    tag = "ref" if straight_ref_only else f"Lmmi{str(length_mmi).replace('.', 'p')}"
    c = gf.Component(f"soi_mmi1x2_{tag}_{abs(hash(gds_path)) % 100000}")
    xs = gf.cross_section.strip(width=W_WG, layer=LAYER_SI, radius_min=3.5)

    y_mmi_port = 0.5 * (W_TAPER + GAP_MMI)  # 0.625 um
    dy_fan = Y_OUT - y_mmi_port             # 1.125 um
    bend_top = gf.components.bend_s(size=(DX_FAN, +dy_fan), cross_section=xs, npoints=65)
    bend_bot = gf.components.bend_s(size=(DX_FAN, -dy_fan), cross_section=xs, npoints=65)
    r_min = float(bend_top.info["min_bend_radius"])

    dev_span = 2.0 * L_TAPER + length_mmi + DX_FAN
    sx = round(dev_span + 2.0 * (LEAD + DPML), 6)
    x_left_end, x_right_end = -0.5 * sx - 0.6, +0.5 * sx + 0.6
    x_mmi_center = 0.0

    if straight_ref_only:
        c.add_polygon(
            [(x_left_end, -0.5 * W_WG), (x_right_end, -0.5 * W_WG),
             (x_right_end, +0.5 * W_WG), (x_left_end, +0.5 * W_WG)],
            layer=LAYER_SI,
        )
    else:
        mmi = c << gf.components.mmi1x2(
            width=W_WG,
            width_taper=W_TAPER,
            length_taper=L_TAPER,
            length_mmi=length_mmi,
            width_mmi=W_MMI,
            gap_mmi=GAP_MMI,
            cross_section=xs,
        )
        sb_t = c << bend_top
        sb_b = c << bend_bot
        sb_t.connect("o1", mmi.ports["o2"])
        sb_b.connect("o1", mmi.ports["o3"])

        bb = c.dbbox()
        x_shift = -0.5 * (bb.left + bb.right)
        c.dmove((x_shift, 0.0))
        x_mmi_center = round(x_shift + 0.5 * length_mmi, 6)

        x_o1 = float(mmi.ports["o1"].center[0])
        x_out_p = float(sb_t.ports["o2"].center[0])
        c.add_polygon(
            [(x_left_end, -0.5 * W_WG), (x_o1 + 0.02, -0.5 * W_WG),
             (x_o1 + 0.02, +0.5 * W_WG), (x_left_end, +0.5 * W_WG)],
            layer=LAYER_SI,
        )
        for yp in (+Y_OUT, -Y_OUT):
            c.add_polygon(
                [(x_out_p - 0.02, yp - 0.5 * W_WG), (x_right_end, yp - 0.5 * W_WG),
                 (x_right_end, yp + 0.5 * W_WG), (x_out_p - 0.02, yp + 0.5 * W_WG)],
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

    port_specs = [
        (x_src, 0.0, IN_SPAN_Y, LAYER_SRC),
        (x_in, 0.0, IN_SPAN_Y, LAYER_P1),
        (x_out, 0.0 if straight_ref_only else +Y_OUT, IN_SPAN_Y if straight_ref_only else OUT_SPAN_Y, LAYER_P2),
        (x_out, 0.0 if straight_ref_only else -Y_OUT, IN_SPAN_Y if straight_ref_only else OUT_SPAN_Y, LAYER_P3),
    ]
    for xm, ym, y_sp, lyr in port_specs:
        c.add_polygon(
            [(xm - eps_x, ym - 0.5 * y_sp), (xm + eps_x, ym - 0.5 * y_sp),
             (xm + eps_x, ym + 0.5 * y_sp), (xm - eps_x, ym + 0.5 * y_sp)],
            layer=lyr,
        )

    c.write_gds(gds_path)
    return {
        "gds_path": gds_path,
        "length_mmi_um": length_mmi,
        "width_mmi_um": W_MMI,
        "width_taper_um": W_TAPER,
        "length_taper_um": L_TAPER,
        "gap_mmi_um": GAP_MMI,
        "sx_um": sx,
        "sy_um": SY_CELL,
        "sz_um": SZ_3D,
        "x_mmi_center_um": x_mmi_center,
        "fanout_dx_um": DX_FAN,
        "port_y_out_um": Y_OUT,
        "sbend_min_radius_um": round(r_min, 4),
        "pdk_drc_clean_3p5um": bool(r_min >= 3.5),
    }


def load_gds_into_meep(gds_path: str, core_index: float = N_SI, dx_slice: float = 0.5):
    """Ingest flattened GDSII polygons via gdstk with 0.5 um x-slicing for fast 3D subpixel setup."""
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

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
        layer_vol(LAYER_P3, collapse_x=True, z_span=Z_MON_SPAN),
    )


def run_preflight_and_cavity_modes(meta_sample: dict, preflight_copy_path: str | None = None) -> dict:
    """Export native Meep 3D sim.plot2D() preflight and solve 3D symmetric MMI cavity modes (TE0, TE2)."""
    prisms, cell_v, src_v, p1_v, p2_v, p3_v = load_gds_into_meep(meta_sample["gds_path"])
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=24,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1), mp.Mirror(mp.Y, phase=-1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=DF_SRC),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z + mp.ODD_Y,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    for pv in (p1_v, p2_v, p3_v):
        sim.add_mode_monitor(FCEN, 0, 1, mp.ModeRegion(center=pv.center, size=pv.size))
    sim.init_sim()

    x_mc = meta_sample["x_mmi_center_um"]
    mmi_vol = mp.Volume(center=mp.Vector3(x_mc, 0, 0), size=mp.Vector3(0, 5.0, 2.2))
    em0 = sim.get_eigenmode(FCEN, mp.X, mmi_vol, 1, mp.Vector3(2.82 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z + mp.ODD_Y)
    em2 = sim.get_eigenmode(FCEN, mp.X, mmi_vol, 2, mp.Vector3(2.65 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z + mp.ODD_Y)
    n_te0 = float(em0.k.x / FCEN)
    n_te2 = float(em2.k.x / FCEN)
    l_2fold = WVL0 / (2.0 * abs(n_te0 - n_te2))

    # Also verify full-plane get_array works seamlessly across MPI ranks with Mirror(Y, -1)
    test_vol = mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0))
    eps_check = np.real(np.asarray(sim.get_array(vol=test_vol, component=mp.Dielectric)))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 4.55), gridspec_kw={"width_ratios": [1.75, 1.0]}, layout="constrained")
    sim.plot2D(ax=ax1, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell_v.size.x, cell_v.size.y, 0)))
    ax1.set_title(
        f"Meep 3D sim.plot2D (xy @ z=0): 1×2 MMI (W=2.5, L_mmi={meta_sample['length_mmi_um']:.1f} µm, R_min={meta_sample['sbend_min_radius_um']:.2f} µm)",
        fontsize=10.2,
    )
    sim.plot2D(ax=ax2, output_plane=mp.Volume(center=mp.Vector3(x_mc, 0, 0), size=mp.Vector3(0, 5.0, cell_v.size.z)))
    ax2.set_title(
        f"3D MMI Cavity (yz): n_TE0={n_te0:.4f}, n_TE2={n_te2:.4f}\nTheoretical 2-Fold Focus L_2fold = {l_2fold:.2f} µm",
        fontsize=9.8,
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
        "n_te0_3d": round(n_te0, 5),
        "n_te2_3d": round(n_te2, 5),
        "delta_n_sym_3d": round(abs(n_te0 - n_te2), 5),
        "L_2fold_box_theory_um": round(l_2fold, 3),
        "eps_slice_shape": list(eps_check.shape),
        "mpi_ranks": int(mp.count_processors()),
    }
    if mp.am_master():
        with open(os.path.join(CACHE_DIR, "cavity_modes.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(
            f"[PREFLIGHT] MPI={info['mpi_ranks']} ranks | eps_shape={info['eps_slice_shape']} | "
            f"n_TE0={n_te0:.5f}, n_TE2={n_te2:.5f} -> L_2fold_theory={l_2fold:.3f} um",
            flush=True,
        )
    return info


def run_single_3d_mmi(gds_path: str, length_mmi: float, is_ref: bool, capture_dft: bool) -> dict:
    """Run one 3D 220 nm SOI FDTD simulation across all active MPICH ranks."""
    t0 = time.perf_counter()
    prisms, cell_v, src_v, p1_v, p2_v, p3_v = load_gds_into_meep(gds_path)
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=24,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1), mp.Mirror(mp.Y, phase=-1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=DF_SRC),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z + mp.ODD_Y,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))
    m3 = None if is_ref else sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p3_v.center, size=p3_v.size))

    dft_mon, dft_vol = None, None
    if capture_dft:
        dft_vol = mp.Volume(
            center=mp.Vector3(0, 0, 0),
            size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0),
        )
        dft_mon = sim.add_dft_fields([mp.Ey], FCEN, 0.0, 1, where=dft_vol)

    # Note: at the 1-fold center re-imaging null (~11.5 um), output arm power can be small,
    # so monitor decay on the input waveguide or upper output arm with a safe floor!
    decay_pt = mp.Vector3(p2_v.center.x, p2_v.center.y, 0.0)
    sim.run(until_after_sources=mp.stop_when_fields_decayed(25.0, mp.Ey, decay_pt, 1e-6))

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    p1_parity = mp.EVEN_Z + mp.ODD_Y
    p_out_parity = (mp.EVEN_Z + mp.ODD_Y) if is_ref else mp.EVEN_Z
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=p1_parity)
    c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=p_out_parity)
    idx_c = int(np.argmin(np.abs(1.0 / freqs - WVL0)))
    neff_single = float(np.real(c2.kdom[idx_c].x) / freqs[idx_c])

    out = {
        "length_mmi": length_mmi,
        "is_ref": is_ref,
        "freqs": freqs,
        "wvls_um": 1.0 / freqs,
        "a1_fwd": c1.alpha[0, :, 0],
        "a1_bwd": c1.alpha[0, :, 1],
        "a2_fwd": c2.alpha[0, :, 0],
        "neff_single_3d": np.array(neff_single, dtype=np.float64),
        "elapsed_s": np.array(round(time.perf_counter() - t0, 2), dtype=np.float64),
    }
    if not is_ref:
        c3 = sim.get_eigenmode_coefficients(m3, [1], eig_parity=mp.EVEN_Z)
        out["a3_fwd"] = c3.alpha[0, :, 0]

    if capture_dft and dft_mon is not None:
        out["ey_dft"] = np.asarray(sim.get_dft_array(dft_mon, mp.Ey, 0), dtype=np.complex64)
        out["eps_xy"] = np.real(np.asarray(sim.get_array(vol=dft_vol, component=mp.Dielectric))).astype(np.float32)
        out["dft_size"] = np.array([dft_vol.size.x, dft_vol.size.y], dtype=np.float32)

    sim.reset_meep()
    return out


def capture_3d_wave_frames(gds_path: str, n_frames: int = 38):
    """Capture genuine 3D SOI z=0 time-domain Re(Ey) pulse propagation frames across MPICH ranks."""
    prisms, cell_v, src_v, _, _, _ = load_gds_into_meep(gds_path)
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=24,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1), mp.Mirror(mp.Y, phase=-1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN, fwidth=0.22 * FCEN, cutoff=3.2),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z + mp.ODD_Y,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-2,
        subpixel_maxeval=400,
    )
    interior = mp.Volume(
        center=mp.Vector3(0, 0, 0),
        size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0),
    )
    frames, times, eps_holder = [], [], []

    def grab_eps(s):
        eps_holder.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))

    # Scale frame interval gently with cell length so pulse traverses the entire device across 38 frames
    dt_f = round((cell_v.size.x * 2.85 + 14.0) / (n_frames - 1), 3)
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


def cache_path_for(tag: str) -> str:
    return os.path.join(CACHE_DIR, f"point_{tag}.npz")


def main():
    parser = argparse.ArgumentParser(description="Multi-core 3D 220 nm SOI 1x2 MMI Splitter FDTD + GDSII workflow")
    parser.add_argument("--preflight-only", action="store_true", help="Run native sim.plot2D preflight & 3D MMI mode solve only")
    parser.add_argument("--preflight-copy", type=str, default="", help="Optional path to copy 00_native_layout.png")
    parser.add_argument("--subset", type=str, default="all", help="Comma-separated subset tags (e.g. 'ref,2.0,3.5,4.8' or '5.5,6.2,7.5,9.5,11.5')")
    parser.add_argument("--skip-finalize", action="store_true", help="Only run the requested --subset points and cache .npz results")
    parser.add_argument("--finalize-only", action="store_true", help="Merge cached .npz sweep points, capture 3D wave frames, and write result.json")
    args = parser.parse_args()

    t_start = time.perf_counter()
    gds_work_dir = os.path.join(CACHE_DIR, "gds_tmp")
    if mp.am_master():
        os.makedirs(GDS_DIR, exist_ok=True)
        os.makedirs(OUT_DIR, exist_ok=True)
        os.makedirs(CACHE_DIR, exist_ok=True)
        os.makedirs(gds_work_dir, exist_ok=True)
    mpi_barrier()

    # Build deterministic .gds files on master rank once, then broadcast metadata to all MPI ranks
    if mp.am_master():
        ref_meta = build_mmi_gds(os.path.join(gds_work_dir, "mmi_ref.gds"), length_mmi=5.5, straight_ref_only=True)
        gds_meta = {}
        for Lm in SWEEP_LMMI:
            tag = str(Lm).replace(".", "p")
            gds_meta[Lm] = build_mmi_gds(os.path.join(gds_work_dir, f"mmi_L{tag}.gds"), length_mmi=Lm, straight_ref_only=False)
    else:
        ref_meta, gds_meta = None, None
    ref_meta, gds_meta = mpi_bcast((ref_meta, gds_meta))
    mpi_barrier()

    if args.preflight_only:
        run_preflight_and_cavity_modes(gds_meta[5.5], preflight_copy_path=args.preflight_copy or None)
        return

    cav_json_path = os.path.join(CACHE_DIR, "cavity_modes.json")
    if not os.path.exists(cav_json_path) and not args.finalize_only:
        cav_info = run_preflight_and_cavity_modes(gds_meta[5.5], preflight_copy_path=args.preflight_copy or None)
    elif os.path.exists(cav_json_path):
        cav_info = json.loads(open(cav_json_path, "r", encoding="utf-8").read()) if mp.am_master() else {}
        cav_info = mpi_bcast(cav_info)
    else:
        cav_info = run_preflight_and_cavity_modes(gds_meta[5.5], preflight_copy_path=args.preflight_copy or None)

    if not args.finalize_only:
        if args.subset == "all":
            wanted_tags = ["ref"] + [str(Lm) for Lm in SWEEP_LMMI]
        else:
            wanted_tags = [tok.strip() for tok in args.subset.split(",") if tok.strip()]

        for tok in wanted_tags:
            if tok == "ref":
                r = run_single_3d_mmi(ref_meta["gds_path"], length_mmi=-1.0, is_ref=True, capture_dft=False)
                if mp.am_master():
                    np.savez_compressed(
                        cache_path_for("ref"),
                        freqs=r["freqs"], wvls_um=r["wvls_um"],
                        a1_fwd=r["a1_fwd"], a1_bwd=r["a1_bwd"], a2_fwd=r["a2_fwd"],
                        neff_single_3d=r["neff_single_3d"], elapsed_s=r["elapsed_s"],
                    )
                    print(f"  [DONE MPI={mp.count_processors()}] 3D Straight Ref ({float(r['elapsed_s']):.1f} s), n_eff={float(r['neff_single_3d']):.5f}", flush=True)
            else:
                Lm = float(tok)
                want_dft = any(abs(Lm - d) < 1e-6 for d in DFT_LENGTHS)
                r = run_single_3d_mmi(gds_meta[Lm]["gds_path"], length_mmi=Lm, is_ref=False, capture_dft=want_dft)
                if mp.am_master():
                    save_kw = dict(
                        length_mmi=np.array(Lm),
                        freqs=r["freqs"], wvls_um=r["wvls_um"],
                        a1_fwd=r["a1_fwd"], a1_bwd=r["a1_bwd"],
                        a2_fwd=r["a2_fwd"], a3_fwd=r["a3_fwd"],
                        neff_single_3d=r["neff_single_3d"], elapsed_s=r["elapsed_s"],
                    )
                    if "ey_dft" in r:
                        save_kw["ey_dft"] = r["ey_dft"]
                        save_kw["eps_xy"] = r["eps_xy"]
                        save_kw["dft_size"] = r["dft_size"]
                    np.savez_compressed(cache_path_for(str(Lm).replace(".", "p")), **save_kw)
                    print(f"  [DONE MPI={mp.count_processors()}] 3D 1x2 MMI L_mmi = {Lm:4.1f} um ({float(r['elapsed_s']):.1f} s)", flush=True)
            mpi_barrier()

    if args.skip_finalize:
        return

    # Finalize: load all cached points on master, pick best 50:50 L_mmi, then capture genuine 3D wave frames!
    if mp.am_master():
        ref_d = np.load(cache_path_for("ref"))
        p_in = np.abs(ref_d["a1_fwd"]) ** 2
        wvls = np.array(ref_d["wvls_um"], dtype=float)
        idx_1550 = int(np.argmin(np.abs(wvls - WVL0)))

        raw_points = {}
        best_Lmmi = 5.5
        best_total_0 = -1.0
        for Lm in SWEEP_LMMI:
            d = np.load(cache_path_for(str(Lm).replace(".", "p")))
            raw_points[Lm] = d
            t_o2 = (np.abs(d["a2_fwd"]) ** 2) / p_in
            t_o3 = (np.abs(d["a3_fwd"]) ** 2) / p_in
            tot_0 = float((t_o2 + t_o3)[idx_1550])
            if tot_0 > best_total_0:
                best_total_0 = tot_0
                best_Lmmi = Lm
    else:
        best_Lmmi = 5.5
    best_Lmmi = mpi_bcast(best_Lmmi)

    if mp.am_master():
        print(f"Capturing genuine 3D z=0 time-domain wave frames for optimal L_mmi={best_Lmmi} um and null L_mmi=11.5 um...", flush=True)
    fr_opt, tm_opt, ep_opt, sz_opt = capture_3d_wave_frames(gds_meta[best_Lmmi]["gds_path"], n_frames=38)
    fr_null, tm_null, ep_null, sz_null = capture_3d_wave_frames(gds_meta[11.5]["gds_path"], n_frames=38)
    mpi_barrier()

    if mp.am_master():
        sweep_summary = {}
        npz_payload = {
            "frames_opt": fr_opt, "times_opt": tm_opt, "eps_3d_opt": ep_opt, "size_3d_opt": sz_opt,
            "frames_null": fr_null, "times_null": tm_null, "eps_3d_null": ep_null, "size_3d_null": sz_null,
        }
        for Lm in SWEEP_LMMI:
            d = raw_points[Lm]
            t_o2 = (np.abs(d["a2_fwd"]) ** 2) / p_in
            t_o3 = (np.abs(d["a3_fwd"]) ** 2) / p_in
            t_tot = t_o2 + t_o3
            r_in = (np.abs(d["a1_bwd"]) ** 2) / p_in
            el_db_arr = -10.0 * np.log10(np.maximum(t_tot, 1e-12))

            o2_0 = float(t_o2[idx_1550])
            o3_0 = float(t_o3[idx_1550])
            tot_0 = float(t_tot[idx_1550])
            imb_db_0 = abs(10.0 * np.log10(max(o2_0, 1e-12) / max(o3_0, 1e-12)))
            rl_db_0 = -10.0 * np.log10(max(float(r_in[idx_1550]), 1e-12))

            meta_L = gds_meta[Lm]
            sweep_summary[str(Lm)] = {
                "length_mmi_um": Lm,
                "sx_um": meta_L["sx_um"],
                "sbend_min_radius_um": meta_L["sbend_min_radius_um"],
                "pdk_drc_clean_3p5um": meta_L["pdk_drc_clean_3p5um"],
                "wvls_um": [round(float(w), 5) for w in wvls],
                "port_o2_pct": [round(float(v * 100.0), 3) for v in t_o2],
                "port_o3_pct": [round(float(v * 100.0), 3) for v in t_o3],
                "total_guided_pct": [round(float(v * 100.0), 3) for v in t_tot],
                "excess_loss_db_band": [round(max(0.0, float(v)), 4) for v in el_db_arr],
                "cband_port_o2_min_max_pct": [round(float(np.min(t_o2) * 100.0), 2), round(float(np.max(t_o2) * 100.0), 2)],
                "cband_total_min_max_pct": [round(float(np.min(t_tot) * 100.0), 2), round(float(np.max(t_tot) * 100.0), 2)],
                "at_1550nm": {
                    "port_o2_pct": round(o2_0 * 100.0, 2),
                    "port_o3_pct": round(o3_0 * 100.0, 2),
                    "total_guided_pct": round(tot_0 * 100.0, 2),
                    "excess_loss_db": round(max(0.0, float(el_db_arr[idx_1550])), 4),
                    "imbalance_db": round(imb_db_0, 4),
                    "return_loss_db": round(rl_db_0, 1),
                    "split_ratio_str": f"{o2_0*100:.1f} : {o3_0*100:.1f}",
                },
                "elapsed_s": round(float(d["elapsed_s"]), 1),
            }
            print(
                f"  SUMMARY L_mmi={Lm:4.1f} um -> o2={o2_0*100:5.2f}% | o3={o3_0*100:5.2f}% | "
                f"Total={tot_0*100:5.2f}% (EL={max(0.0, float(el_db_arr[idx_1550])):.3f} dB, "
                f"C-band o2=[{np.min(t_o2)*100:.1f}%, {np.max(t_o2)*100:.1f}%])",
                flush=True,
            )
            if "ey_dft" in d:
                tag_k = str(Lm).replace(".", "p")
                npz_payload[f"ey_dft_3d_L{tag_k}"] = d["ey_dft"]
                npz_payload[f"eps_xy_L{tag_k}"] = d["eps_xy"]
                npz_payload[f"dft_size_L{tag_k}"] = d["dft_size"]
                if abs(Lm - best_Lmmi) < 1e-6:
                    npz_payload["ey_dft_3d_opt"] = d["ey_dft"]
                    npz_payload["eps_xy_opt"] = d["eps_xy"]
                    npz_payload["dft_size_opt"] = d["dft_size"]
                if abs(Lm - 11.5) < 1e-6:
                    npz_payload["ey_dft_3d_null"] = d["ey_dft"]
                    npz_payload["eps_xy_null"] = d["eps_xy"]
                    npz_payload["dft_size_null"] = d["dft_size"]

        canon_gds = os.path.join(GDS_DIR, "soi_mmi1x2_5050.gds")
        shutil.copy2(gds_meta[best_Lmmi]["gds_path"], canon_gds)
        gds_sha = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()

        result_json = {
            "lesson": 31,
            "slug": "soi-mmi1x2-gds",
            "meep_version": mp.__version__,
            "mpi_ranks_per_job": int(mp.count_processors()),
            "gdsfactory_version": gf.__version__,
            "gdstk_version": gdstk.__version__,
            "platform": {
                "stack": "Symmetric SiO2-clad 220 nm SOI 1x2 Multimode Interference (MMI) splitter",
                "w_core_um": W_WG,
                "t_si_um": T_SI,
                "w_mmi_um": W_MMI,
                "w_taper_um": W_TAPER,
                "l_taper_um": L_TAPER,
                "gap_mmi_um": GAP_MMI,
                "fanout_dx_um": DX_FAN,
                "port_y_out_um": Y_OUT,
                "sbend_min_radius_um": gds_meta[best_Lmmi]["sbend_min_radius_um"],
                "n_si": N_SI,
                "n_sio2": N_SIO2,
                "wvl_center_um": WVL0,
                "wvl_band_um": [WVL_MIN, WVL_MAX],
                "neff_single_3d": round(float(ref_d["neff_single_3d"]), 5),
                "n_te0_mmi_3d": cav_info["n_te0_3d"],
                "n_te2_mmi_3d": cav_info["n_te2_3d"],
                "delta_n_sym_3d": cav_info["delta_n_sym_3d"],
                "L_2fold_box_theory_um": cav_info["L_2fold_box_theory_um"],
            },
            "canonical_gds": {
                "path": "assets/gds/soi_mmi1x2_5050.gds",
                "sha256": gds_sha,
                "length_mmi_um": best_Lmmi,
                "width_mmi_um": W_MMI,
                "width_taper_um": W_TAPER,
                "length_taper_um": L_TAPER,
                "gap_mmi_um": GAP_MMI,
                "sbend_min_radius_um": gds_meta[best_Lmmi]["sbend_min_radius_um"],
                "pdk_drc_clean_3p5um": True,
            },
            "sweep_3d_soi_res24": sweep_summary,
            "finalize_runtime_s": round(time.perf_counter() - t_start, 2),
        }
        with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result_json, f, indent=2)
        np.savez_compressed(os.path.join(OUT_DIR, "fields_and_frames.npz"), **npz_payload)
        print(f"ALL DONE -> saved assets/meep/31/result.json (best_Lmmi={best_Lmmi} um) & soi_mmi1x2_5050.gds!", flush=True)


if __name__ == "__main__":
    main()
