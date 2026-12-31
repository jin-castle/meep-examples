"""Meep Example 33 (Track 6 · Part 05): 220 nm SOI Microring Add-Drop Filter from GDSII.

Multi-Core MPICH Execution (Mandatory Default):
  Single 4-core P-core job:
    MEEP_CORES=0-3 /home/bgs43/.local/bin/meep-mpi4 code/soi_microring_add_drop_gds.py

Workflow:
1. Author 4-port 220 nm SOI racetrack microring add-drop wavelength filters in `gdsfactory`
   (`gf.components.ring_double` with circular bends `R = 3.60 um >= 3.50 um` foundry bend DRC,
   straight coupling length `L_x = 5.50 um`, round-trip circumference `L_rt = 33.619 um`,
   `500 x 220 nm` silicon core on layer `(1, 0)` with PML-penetrating bottom Input/Through and
   top Drop/Add bus waveguides).
2. Ingest exact `.gds` polygons via `gdstk` (`0.5 um` x-slicing) into 4-core MPICH 3D Meep 1.33.0
   (`resolution = 20`, `Mirror(Z, +1)`), calibrate both forward (`+x`) and backward (`-x`) straight
   reference waveguides on an identical Yee sub-pixel grid offset so the counter-propagating `-x`
   Drop port (`o3`) has zero staggered-Yee-grid bias, and sweep symmetric bus-to-ring coupling gap
   `gap = [0.080, 0.105, 0.135, 0.155] um` (`80, 105, 135, 155 nm`) across `301` wavelengths in
   `1500-1600 nm` (`0.33 nm` spectral resolution).
3. Export the verified foundry-clean filter (`gap = 0.135 um = 135 nm >= 130 nm` 193i min-gap DRC)
   to `assets/gds/soi_microring_add_drop.gds`, extract resonant Drop efficiency, Through extinction,
   Free Spectral Range (`FSR`), and loaded Quality Factor (`Q`), and capture 3D `z = 0` steady-state
   `Re(Ey)` maps and time-domain wave frames comparing On-Resonance (`lambda_res` -> Drop port `o3`)
   against Off-Resonance (`lambda_off = lambda_res + FSR/2` -> Through port `o2`).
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
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "33")
CACHE_DIR = os.path.join(OUT_DIR, "_mpi_cache")

W_WG = 0.50
T_SI = 0.22
R_RING = 3.60        # Circular bend radius R = 3.60 um >= 3.50 um foundry bend DRC clean
L_X = 5.50           # Straight coupling section length -> L_rt = 2*pi*3.60 + 11.0 = 33.6195 um (FSR ~ 18.0 nm)
L_RT = 2.0 * math.pi * R_RING + 2.0 * L_X
CANON_GAP = 0.135    # 135 nm (>= 130 nm 193i foundry min-gap DRC clean, balanced high-extinction WDM drop)
MIN_GAP_DRC = 0.130  # Standard 130 nm foundry immersion lithography minimum feature/gap rule

RESOLUTION = 20
DPML = 1.0
SX_CELL = 18.6       # Ring outer x is +/-6.60 um; monitors at +/-7.35 um; inner x-PML at +/-8.30 um
SY_CELL = 12.6       # Buses at y ~ +/-4.24 um; monitors span +/-0.90 um (-> +/-5.16 um); inner y-PML at +/-5.30 um
SY_REF = 4.4         # Compact y-cell for isolated straight bus reference with exact Yee sub-pixel offset match
SZ_3D = 3.2          # Inner z-PML at +/-0.60 um; z-monitors [-0.50, +0.50] um (+0.10 um clearance)
PORT_SPAN_Y = 1.80
Z_MON_SPAN = 1.00

N_SI = 3.48
N_SIO2 = 1.44
WVL0 = 1.55
WVL_MIN, WVL_MAX = 1.50, 1.60
NFREQ = 301          # 0.333 nm wavelength step across 1500-1600 nm to resolve narrow high-Q Lorentzian peaks!

FCEN = 1.0 / WVL0
FMIN, FMAX = 1.0 / WVL_MAX, 1.0 / WVL_MIN
FCEN_MON = 0.5 * (FMIN + FMAX)
DF_MON = FMAX - FMIN
FCEN_SRC = FCEN_MON
DF_SRC = 1.45 * DF_MON
SRC_CUTOFF = 3.2

LAYER_SI = (1, 0)    # 220 nm SOI silicon core (n = 3.48)
LAYER_CELL = (10, 0) # 3D FDTD xy simulation boundary
LAYER_P1 = (11, 0)   # Port o1: Bottom-Left Input & Reflection (-x backward)
LAYER_P2 = (12, 0)   # Port o2: Bottom-Right Through output (+x forward)
LAYER_P3 = (13, 0)   # Port o3: Top-Left Drop output (-x backward!)
LAYER_P4 = (14, 0)   # Port o4: Top-Right Add / Isolation (+x forward)
LAYER_SRC = (15, 0)  # Fundamental TE0 EigenModeSource plane on bottom-left lead

SWEEP_GAPS = [0.080, 0.105, 0.135, 0.155]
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


def build_microring_gds(gds_path: str, gap_um: float, straight_ref_only: bool = False) -> dict:
    """Author 4-port 220 nm SOI microring add-drop filter (or Yee-aligned straight bus reference) in gdsfactory."""
    tag = "ref" if straight_ref_only else f"g{int(round(gap_um * 1000))}"
    c = gf.Component(f"soi_ring_{tag}_{abs(hash(gds_path)) % 100000}")
    xs_si = gf.cross_section.strip(width=W_WG, layer=LAYER_SI, radius_min=3.5)
    bend_circ = gf.partial(gf.components.bend_circular, npoints=129)

    x_left_end, x_right_end = -0.5 * SX_CELL - 0.6, +0.5 * SX_CELL + 0.6
    y_bus_abs = R_RING + W_WG + gap_um
    sy_used = SY_REF if straight_ref_only else SY_CELL

    if straight_ref_only:
        # Preserve exact Yee sub-pixel offset modulo (1/RESOLUTION = 0.05 um) relative to -y_bus_abs!
        dx_grid = 1.0 / RESOLUTION
        y_bot = round((-y_bus_abs) - dx_grid * round((-y_bus_abs) / dx_grid), 6)
        y_top = y_bot
        c.add_polygon(
            [(x_left_end, y_bot - 0.5 * W_WG), (x_right_end, y_bot - 0.5 * W_WG),
             (x_right_end, y_bot + 0.5 * W_WG), (x_left_end, y_bot + 0.5 * W_WG)],
            layer=LAYER_SI,
        )
    else:
        rd = c << gf.components.ring_double(
            gap=gap_um,
            radius=R_RING,
            length_x=L_X,
            length_y=0.0,
            bend=bend_circ,
            cross_section=xs_si,
        )
        bb = rd.dbbox()
        rd.dmove((-0.5 * (bb.left + bb.right), -0.5 * (bb.bottom + bb.top)))

        y_bot = float(rd.ports["o1"].center[1])
        y_top = float(rd.ports["o3"].center[1])
        x_o1 = float(rd.ports["o1"].center[0])
        x_o2 = float(rd.ports["o2"].center[0])

        for yb in (y_bot, y_top):
            c.add_polygon(
                [(x_left_end, yb - 0.5 * W_WG), (x_o1 + 0.05, yb - 0.5 * W_WG),
                 (x_o1 + 0.05, yb + 0.5 * W_WG), (x_left_end, yb + 0.5 * W_WG)],
                layer=LAYER_SI,
            )
            c.add_polygon(
                [(x_o2 - 0.05, yb - 0.5 * W_WG), (x_right_end, yb - 0.5 * W_WG),
                 (x_right_end, yb + 0.5 * W_WG), (x_o2 - 0.05, yb + 0.5 * W_WG)],
                layer=LAYER_SI,
            )

    c.add_polygon(
        [(-0.5 * SX_CELL, -0.5 * sy_used), (0.5 * SX_CELL, -0.5 * sy_used),
         (0.5 * SX_CELL, 0.5 * sy_used), (-0.5 * SX_CELL, 0.5 * sy_used)],
        layer=LAYER_CELL,
    )

    x_src = -0.5 * SX_CELL + DPML + 0.45     # -7.85 um
    x_left_m = -0.5 * SX_CELL + DPML + 0.95  # -7.35 um (outside ring outer x = -6.60 um!)
    x_right_m = +0.5 * SX_CELL - DPML - 0.95 # +7.35 um (outside ring outer x = +6.60 um!)
    eps_x = 0.005

    markers = [
        (x_src, y_bot, LAYER_SRC),
        (x_left_m, y_bot, LAYER_P1),
        (x_right_m, y_bot, LAYER_P2),
        (x_left_m, y_top, LAYER_P3),
        (x_right_m, y_top, LAYER_P4),
    ]
    for xm, ym, lyr in markers:
        c.add_polygon(
            [(xm - eps_x, ym - 0.5 * PORT_SPAN_Y), (xm + eps_x, ym - 0.5 * PORT_SPAN_Y),
             (xm + eps_x, ym + 0.5 * PORT_SPAN_Y), (xm - eps_x, ym + 0.5 * PORT_SPAN_Y)],
            layer=lyr,
        )

    if os.path.exists(gds_path) and os.path.getsize(gds_path) > 256:
        # Already built cleanly by preflight; avoid parallel file-overwrite race across dual MPI clusters
        pass
    else:
        tmp_raw = f"{gds_path}.{os.getpid()}.raw.gds"
        tmp_clean = f"{gds_path}.{os.getpid()}.clean.gds"
        c.write_gds(tmp_raw)
        # Boolean-union silicon polygons on LAYER_SI so the exported .gds mask has zero overlapping shapes
        lib_clean = gdstk.read_gds(tmp_raw)
        top_clean = [cell for cell in lib_clean.top_level() if not cell.name.startswith("$$$")][0]
        top_clean.flatten()
        si_raw = [p for p in top_clean.polygons if (p.layer, p.datatype) == LAYER_SI]
        other_polys = [p for p in top_clean.polygons if (p.layer, p.datatype) != LAYER_SI]
        si_merged = gdstk.boolean(si_raw, [], "or", layer=LAYER_SI[0], datatype=LAYER_SI[1])
        out_lib = gdstk.Library(unit=lib_clean.unit, precision=lib_clean.precision)
        out_cell = out_lib.new_cell("soi_microring_add_drop" if not straight_ref_only else "soi_bus_ref")
        for p in si_merged + other_polys:
            out_cell.add(p)
        out_lib.write_gds(tmp_clean)
        os.replace(tmp_clean, gds_path)
        if os.path.exists(tmp_raw):
            os.remove(tmp_raw)

    return {
        "gds_path": gds_path,
        "gap_um": round(gap_um, 4),
        "gap_nm": int(round(gap_um * 1000)),
        "radius_um": R_RING,
        "length_x_um": L_X,
        "circumference_um": round(L_RT, 4),
        "sx_um": SX_CELL,
        "sy_um": SY_CELL,
        "sz_um": SZ_3D,
        "dpml_um": DPML,
        "y_bot_um": round(y_bot, 4),
        "y_top_um": round(y_top, 4),
        "bend_drc_clean_3p5um": bool(R_RING >= 3.5),
        "gap_drc_clean_130nm": bool(gap_um >= MIN_GAP_DRC - 1e-9),
    }


def load_gds_into_meep(gds_path: str):
    """Ingest boolean-merged GDSII polygons via gdstk into exact Meep Blocks (buses & couplers) + 180-deg bend Prisms."""
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

    mat_si = mp.Medium(index=N_SI)
    raw_si = [p for p in top.polygons if (p.layer, p.datatype) == LAYER_SI]
    merged_si = gdstk.boolean(raw_si, [], "or", layer=LAYER_SI[0], datatype=LAYER_SI[1])

    geom = []
    cut_xs = [-0.5 * L_X, +0.5 * L_X]
    for poly in merged_si:
        (xmin, ymin), (xmax, ymax) = poly.bounding_box()
        rect_area = (xmax - xmin) * (ymax - ymin)
        if len(poly.points) == 4 and abs(poly.area() - rect_area) < 1e-5:
            groups = [[poly]]
        else:
            groups = gdstk.slice(poly, cut_xs, "x")
        for grp in groups:
            for sp in grp:
                if sp.area() <= 1e-8 or len(sp.points) < 3:
                    continue
                (x0, y0), (x1, y1) = sp.bounding_box()
                r_area = (x1 - x0) * (y1 - y0)
                if len(sp.points) == 4 and abs(sp.area() - r_area) < 1e-5:
                    geom.append(
                        mp.Block(
                            size=mp.Vector3(float(x1 - x0), float(y1 - y0), T_SI),
                            center=mp.Vector3(0.5 * float(x0 + x1), 0.5 * float(y0 + y1), 0.0),
                            material=mat_si,
                        )
                    )
                else:
                    verts = [mp.Vector3(float(x), float(y), -0.5 * T_SI) for x, y in sp.points]
                    geom.append(mp.Prism(vertices=verts, height=T_SI, axis=mp.Vector3(0, 0, 1), material=mat_si))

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
        geom,
        layer_vol(LAYER_CELL, collapse_x=False, z_span=SZ_3D),
        layer_vol(LAYER_SRC, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P1, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P2, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P3, collapse_x=True, z_span=Z_MON_SPAN),
        layer_vol(LAYER_P4, collapse_x=True, z_span=Z_MON_SPAN),
    )


def run_preflight(ring_meta: dict, preflight_copy_path: str | None = None) -> dict:
    """Export native Meep 3D sim.plot2D() preflight and solve 3D bus mode effective & group index."""
    prisms, cell_v, src_v, p1_v, p2_v, p3_v, p4_v = load_gds_into_meep(ring_meta["gds_path"])
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN_SRC, fwidth=DF_SRC, cutoff=SRC_CUTOFF),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-4,
        subpixel_maxeval=10000,
    )
    for pv in (p1_v, p2_v, p3_v, p4_v):
        sim.add_mode_monitor(FCEN, 0, 1, mp.ModeRegion(center=pv.center, size=pv.size))
    sim.init_sim()

    df_p = 0.005 * FCEN
    em_c = sim.get_eigenmode(FCEN, mp.X, p2_v, 1, mp.Vector3(2.35 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em_p = sim.get_eigenmode(FCEN + df_p, mp.X, p2_v, 1, mp.Vector3(2.35 * (FCEN + df_p), 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em_m = sim.get_eigenmode(FCEN - df_p, mp.X, p2_v, 1, mp.Vector3(2.35 * (FCEN - df_p), 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    neff_3d = float(em_c.k.x / FCEN)
    ng_3d = float((em_p.k.x - em_m.k.x) / (2.0 * df_p))
    fsr_theory_nm = (WVL0 ** 2) / (ng_3d * L_RT) * 1000.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 4.8), gridspec_kw={"width_ratios": [1.35, 1.0]}, layout="constrained")
    sim.plot2D(ax=ax1, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell_v.size.x, cell_v.size.y, 0)))
    ax1.set_title(
        f"Meep 3D sim.plot2D (xy @ z=0): 220 nm SOI Add-Drop Ring\n(R={R_RING:.2f} µm, L_x={L_X:.1f} µm, gap={ring_meta['gap_nm']} nm, L_rt={L_RT:.2f} µm)",
        fontsize=9.9,
    )
    sim.plot2D(ax=ax2, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(0, cell_v.size.y, cell_v.size.z)))
    ax2.set_title(
        f"Coupler Cross-Section (yz @ x=0): n_eff={neff_3d:.4f}, n_g={ng_3d:.3f}\nAnalytic FSR = λ²/(n_g L_rt) = {fsr_theory_nm:.2f} nm",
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
        "neff_bus_3d": round(neff_3d, 5),
        "ng_bus_3d": round(ng_3d, 4),
        "circumference_um": round(L_RT, 4),
        "fsr_theory_1550nm_nm": round(fsr_theory_nm, 3),
        "mpi_ranks": int(mp.count_processors()),
    }
    if mp.am_master():
        with open(os.path.join(CACHE_DIR, "ring_preflight.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(
            f"[PREFLIGHT] MPI={info['mpi_ranks']} ranks | res={RESOLUTION} | cell={SX_CELL}x{SY_CELL}x{SZ_3D} um^3 | "
            f"neff={neff_3d:.5f}, n_g={ng_3d:.4f} -> FSR_theory={fsr_theory_nm:.2f} nm",
            flush=True,
        )
    return info


def run_straight_ref(gds_path: str, backward: bool = False) -> dict:
    """Run +x forward (or -x backward) straight 3D SOI bus reference on compact SY_REF cell."""
    t0 = time.perf_counter()
    prisms, cell_v, src_v, p1_v, p2_v, _, _ = load_gds_into_meep(gds_path)

    if backward:
        src_center = mp.Vector3(-src_v.center.x, src_v.center.y, 0.0)
        kguess = mp.Vector3(-2.35 * FCEN, 0.0, 0.0)
        decay_pt = mp.Vector3(p1_v.center.x, p1_v.center.y, 0.0)
    else:
        src_center = src_v.center
        kguess = mp.Vector3(+2.35 * FCEN, 0.0, 0.0)
        decay_pt = mp.Vector3(p2_v.center.x, p2_v.center.y, 0.0)

    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN_SRC, fwidth=DF_SRC, cutoff=SRC_CUTOFF),
                center=src_center,
                size=src_v.size,
                direction=mp.NO_DIRECTION,
                eig_kpoint=kguess,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-4,
        subpixel_maxeval=10000,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))
    sim.run(until_after_sources=mp.stop_when_fields_decayed(25.0, mp.Ey, decay_pt, 1e-6))

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    if backward:
        c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=mp.EVEN_Z)
        flux_ref = -np.array(mp.get_fluxes(m1), dtype=float)
        a_ref = c1.alpha[0, :, 1]
    else:
        c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=mp.EVEN_Z)
        flux_ref = np.array(mp.get_fluxes(m2), dtype=float)
        a_ref = c2.alpha[0, :, 0]

    sim.reset_meep()
    return {
        "freqs": freqs,
        "wvls_um": 1.0 / freqs,
        "a_ref": a_ref,
        "flux_ref": flux_ref,
        "elapsed_s": np.array(round(time.perf_counter() - t0, 2), dtype=np.float64),
    }


def run_single_3d_ring(gds_path: str, gap_um: float) -> dict:
    """Run one 3D 220 nm SOI microring add-drop filter gap point across 301 wavelengths."""
    t0 = time.perf_counter()
    prisms, cell_v, src_v, p1_v, p2_v, p3_v, p4_v = load_gds_into_meep(gds_path)

    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.GaussianSource(FCEN_SRC, fwidth=DF_SRC, cutoff=SRC_CUTOFF),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-4,
        subpixel_maxeval=10000,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))
    m3 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p3_v.center, size=p3_v.size))
    m4 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p4_v.center, size=p4_v.size))

    ring_top_pt = mp.Vector3(0.0, +R_RING, 0.0)
    # Round-trip optical path is n_g * L_rt ~ 133.3 ct, so dT = 140.0 ct catches every wavepacket passage cleanly
    decay_stop = mp.stop_when_fields_decayed(140.0, mp.Ey, ring_top_pt, 8e-4)
    sim.run(until_after_sources=lambda s: bool(decay_stop(s)) or (float(s.meep_time()) >= 1450.0))
    t_final = float(sim.meep_time())

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=mp.EVEN_Z)
    c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=mp.EVEN_Z)
    c3 = sim.get_eigenmode_coefficients(m3, [1], eig_parity=mp.EVEN_Z)
    c4 = sim.get_eigenmode_coefficients(m4, [1], eig_parity=mp.EVEN_Z)

    flux2 = np.array(mp.get_fluxes(m2), dtype=float)
    flux3 = -np.array(mp.get_fluxes(m3), dtype=float)
    flux4 = np.array(mp.get_fluxes(m4), dtype=float)

    sim.reset_meep()
    return {
        "gap_um": np.array(gap_um, dtype=np.float64),
        "freqs": freqs,
        "wvls_um": 1.0 / freqs,
        "a1_bwd": c1.alpha[0, :, 1],
        "a2_fwd": c2.alpha[0, :, 0],
        "a3_bwd": c3.alpha[0, :, 1],
        "a4_fwd": c4.alpha[0, :, 0],
        "flux2": flux2,
        "flux3": flux3,
        "flux4": flux4,
        "meep_time_end": np.array(t_final, dtype=np.float64),
        "elapsed_s": np.array(round(time.perf_counter() - t0, 2), dtype=np.float64),
    }


def capture_narrowband_dft_and_frames(
    gds_path: str,
    wvl_target_um: float,
    loaded_q: float = 800.0,
    is_on_resonance: bool = True,
    n_frames: int = N_WAVE_FRAMES,
):
    """Run a narrowband quasi-CW 3D wave train at wvl_target_um to capture steady-state z=0 Re(Ey) + wave frames."""
    f_t = 1.0 / wvl_target_um
    prisms, cell_v, src_v, _, _, _, _ = load_gds_into_meep(gds_path)

    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=prisms,
        default_material=mp.Medium(index=N_SIO2),
        boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)],
        sources=[
            mp.EigenModeSource(
                src=mp.ContinuousSource(frequency=f_t, width=18.0),
                center=src_v.center,
                size=src_v.size,
                eig_band=1,
                eig_parity=mp.EVEN_Z,
                eig_match_freq=True,
            )
        ],
        subpixel_tol=1e-4,
        subpixel_maxeval=10000,
    )
    interior = mp.Volume(
        center=mp.Vector3(0, 0, 0),
        size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0),
    )

    frames, times, eps_holder = [], [], []
    t_build = round(float(np.clip(1.15 * loaded_q, 420.0, 820.0)), 1) if is_on_resonance else 420.0
    dt_f = t_build / (n_frames - 1)
    next_t = [0.0]

    def step_rec(s):
        if not eps_holder:
            eps_holder.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))
        t_now = float(s.meep_time())
        if len(frames) < n_frames and t_now + 1e-6 >= next_t[0]:
            frames.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Ey))).astype(np.float32))
            times.append(t_now)
            next_t[0] += dt_f

    sim.run(step_rec, until=t_build)
    ey_steady = np.real(np.asarray(sim.get_array(vol=interior, component=mp.Ey))).astype(np.float32)
    sim.reset_meep()

    while len(frames) < n_frames:
        frames.append(frames[-1])
        times.append(times[-1] + dt_f)

    return (
        ey_steady,
        np.stack(frames[:n_frames], axis=0),
        np.array(times[:n_frames], dtype=np.float32),
        eps_holder[0],
        np.array([interior.size.x, interior.size.y], dtype=np.float32),
    )


def analyze_resonances(wvls_nm: np.ndarray, drop_pct: np.ndarray, through_pct: np.ndarray) -> dict:
    """Detect all C-band resonance peaks in Drop spectrum and measure peak Drop %, Through notch %, FWHM, Q, and FSR."""
    order = np.argsort(wvls_nm)
    w = wvls_nm[order]
    dr = drop_pct[order]
    th = through_pct[order]

    peaks = []
    min_sep = max(6, int(9.0 / np.mean(np.diff(w))))
    for i in range(2, len(dr) - 2):
        if dr[i] > 25.0 and dr[i] >= dr[i - 1] and dr[i] >= dr[i + 1] and dr[i] >= np.max(dr[max(0, i - min_sep):min(len(dr), i + min_sep + 1)]) - 1e-9:
            if not peaks or (w[i] - peaks[-1]["wvl_nm"] > 9.0):
                y1, y2, y3 = dr[i - 1], dr[i], dr[i + 1]
                denom = (y1 - 2.0 * y2 + y3)
                delta = 0.5 * (y1 - y3) / denom if abs(denom) > 1e-9 else 0.0
                delta = float(np.clip(delta, -0.5, 0.5))
                dw = float(w[i + 1] - w[i - 1]) * 0.5
                w_pk = float(w[i] + delta * dw)
                dr_pk = float(y2 - 0.25 * (y1 - y3) * delta)
                th_min = float(np.min(th[max(0, i - 2):min(len(th), i + 3)]))

                half_lvl = 0.5 * dr_pk
                il = i
                while il > 0 and dr[il] > half_lvl:
                    il -= 1
                wl_h = float(w[il] + (half_lvl - dr[il]) / max(dr[il + 1] - dr[il], 1e-9) * (w[il + 1] - w[il])) if il < i else float(w[0])

                ir = i
                while ir < len(dr) - 1 and dr[ir] > half_lvl:
                    ir += 1
                wr_h = float(w[ir - 1] + (half_lvl - dr[ir - 1]) / min(dr[ir] - dr[ir - 1], -1e-9) * (w[ir] - w[ir - 1])) if ir > i else float(w[-1])

                fwhm = max(0.15, wr_h - wl_h)
                q_loaded = w_pk / fwhm
                ext_db = -10.0 * math.log10(max(th_min / 100.0, 1e-6))
                drop_il_db = max(0.0, -10.0 * math.log10(max(dr_pk / 100.0, 1e-6)))
                peaks.append({
                    "idx": int(i),
                    "wvl_nm": round(w_pk, 3),
                    "drop_peak_pct": round(min(dr_pk, 100.0), 2),
                    "drop_il_db": round(drop_il_db, 3),
                    "through_min_pct": round(th_min, 2),
                    "through_ext_db": round(ext_db, 2),
                    "fwhm_nm": round(fwhm, 3),
                    "loaded_Q": round(q_loaded, 1),
                })

    interior_pks = [p for p in peaks if 1506.0 <= p["wvl_nm"] <= 1594.0] or peaks
    center_pk = min(interior_pks, key=lambda p: abs(p["wvl_nm"] - 1550.0))
    fsrs = [round(peaks[k + 1]["wvl_nm"] - peaks[k]["wvl_nm"], 3) for k in range(len(peaks) - 1)]
    mean_fsr = round(float(np.mean(fsrs)), 3) if fsrs else 18.0
    finesse = round(mean_fsr / center_pk["fwhm_nm"], 2)

    w_off_target = center_pk["wvl_nm"] + 0.5 * mean_fsr if center_pk["wvl_nm"] + 0.5 * mean_fsr <= 1594.0 else center_pk["wvl_nm"] - 0.5 * mean_fsr
    idx_off = int(np.argmin(np.abs(w - w_off_target)))
    off_res = {
        "wvl_nm": round(float(w[idx_off]), 3),
        "through_pct": round(float(th[idx_off]), 2),
        "drop_isolation_pct": round(float(dr[idx_off]), 3),
        "drop_rejection_db": round(-10.0 * math.log10(max(float(dr[idx_off]) / 100.0, 1e-6)), 2),
    }

    return {
        "n_resonances_in_cband": len(peaks),
        "resonances": peaks,
        "fsr_list_nm": fsrs,
        "mean_fsr_nm": mean_fsr,
        "finesse": finesse,
        "center_resonance": center_pk,
        "off_resonance_midpoint": off_res,
    }


def gap_tag(gap_um: float) -> str:
    return f"g{int(round(gap_um * 1000)):03d}"


def cache_path_for(tag: str) -> str:
    return os.path.join(CACHE_DIR, f"point_{tag}.npz")


def compute_sweep_summary():
    rf = np.load(cache_path_for("ref_fwd"))
    rb = np.load(cache_path_for("ref_bwd"))
    p_fwd = np.abs(rf["a_ref"]) ** 2
    p_bwd = np.abs(rb["a_ref"]) ** 2
    flux_ref = np.array(rf["flux_ref"], dtype=float)
    wvls_nm = np.array(rf["wvls_um"], dtype=float) * 1000.0
    bwd_over_fwd_ratio = float(np.median(p_bwd / p_fwd))

    sweep_summary = {}
    for g_val in SWEEP_GAPS:
        d = np.load(cache_path_for(gap_tag(g_val)))
        th_em = np.minimum(100.0, ((np.abs(d["a2_fwd"]) ** 2) / p_fwd) * 100.0)
        dr_em = np.minimum(100.0, ((np.abs(d["a3_bwd"]) ** 2) / p_bwd) * 100.0)
        ad_em = np.minimum(100.0, ((np.abs(d["a4_fwd"]) ** 2) / p_fwd) * 100.0)
        rf_em = np.minimum(100.0, ((np.abs(d["a1_bwd"]) ** 2) / p_bwd) * 100.0)

        dr_flux = np.maximum(0.0, (d["flux3"] / flux_ref) * 100.0)
        em_vs_flux_diff = float(np.max(np.abs(dr_em - dr_flux)))

        ana = analyze_resonances(wvls_nm, dr_em, th_em)
        order = np.argsort(wvls_nm)
        g_key = f"{int(round(g_val * 1000))}"
        sweep_summary[g_key] = {
            "gap_um": g_val,
            "gap_nm": int(round(g_val * 1000)),
            "gap_drc_clean_130nm": bool(g_val >= MIN_GAP_DRC - 1e-9),
            "bend_drc_clean_3p5um": True,
            "wvls_nm": [round(float(x), 3) for x in wvls_nm[order]],
            "through_pct": [round(float(x), 3) for x in th_em[order]],
            "drop_pct": [round(float(x), 3) for x in dr_em[order]],
            "add_iso_pct": [round(float(x), 4) for x in ad_em[order]],
            "refl_pct": [round(float(x), 4) for x in rf_em[order]],
            "drop_em_vs_flux_max_diff_pct": round(em_vs_flux_diff, 3),
            "analysis": ana,
            "meep_time_end_ct": round(float(d["meep_time_end"]), 1),
            "elapsed_s": round(float(d["elapsed_s"]), 1),
        }
    return sweep_summary, bwd_over_fwd_ratio


def main():
    parser = argparse.ArgumentParser(description="Multi-core 3D 220 nm SOI Microring Add-Drop Filter FDTD + GDSII")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--preflight-copy", type=str, default="")
    parser.add_argument("--subset", type=str, default="all", help="e.g. '0.155,0.080' or 'ref_fwd,ref_bwd,0.135,0.105'")
    parser.add_argument("--skip-finalize", action="store_true")
    parser.add_argument("--capture-wave", type=str, default="", choices=["", "on", "off"], help="Parallel wave capture on P/LPE cores")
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
        ref_meta = build_microring_gds(os.path.join(gds_work_dir, "ring_ref.gds"), gap_um=CANON_GAP, straight_ref_only=True)
        gap_metas = {
            f"{g:.3f}": build_microring_gds(os.path.join(gds_work_dir, f"soi_ring_{gap_tag(g)}.gds"), gap_um=g, straight_ref_only=False)
            for g in SWEEP_GAPS
        }
    else:
        ref_meta, gap_metas = None, None
    ref_meta, gap_metas = mpi_bcast((ref_meta, gap_metas))
    mpi_barrier()

    canon_meta = gap_metas[f"{CANON_GAP:.3f}"]
    if args.preflight_only:
        run_preflight(canon_meta, preflight_copy_path=args.preflight_copy or None)
        return

    pf_json_path = os.path.join(CACHE_DIR, "ring_preflight.json")
    if os.path.exists(pf_json_path):
        pf_info = json.loads(open(pf_json_path, "r", encoding="utf-8").read()) if mp.am_master() else {}
        pf_info = mpi_bcast(pf_info)
    else:
        pf_info = run_preflight(canon_meta, preflight_copy_path=args.preflight_copy or None)

    if args.capture_wave:
        if mp.am_master():
            sweep_summary, _ = compute_sweep_summary()
            canon_ana = sweep_summary[f"{int(round(CANON_GAP * 1000))}"]["analysis"]
            wvl_on_um = canon_ana["center_resonance"]["wvl_nm"] / 1000.0
            wvl_off_um = canon_ana["off_resonance_midpoint"]["wvl_nm"] / 1000.0
            q_canon = float(canon_ana["center_resonance"]["loaded_Q"])
            t_pack = (wvl_on_um, wvl_off_um, q_canon)
        else:
            t_pack = None
        wvl_on_um, wvl_off_um, q_canon = mpi_bcast(t_pack)
        is_on = args.capture_wave == "on"
        wvl_t = wvl_on_um if is_on else wvl_off_um
        ey_s, fr, tm, ep, sz = capture_narrowband_dft_and_frames(
            canon_meta["gds_path"], wvl_t, loaded_q=q_canon, is_on_resonance=is_on
        )
        if mp.am_master():
            np.savez_compressed(
                cache_path_for(f"wave_{args.capture_wave}"),
                wvl_nm=np.array(wvl_t * 1000.0, dtype=np.float32),
                ey=ey_s, frames=fr, times=tm, eps=ep, size=sz,
            )
            print(f"  [DONE WAVE {args.capture_wave.upper()}] wvl={wvl_t*1000:.2f} nm ({len(fr)} frames)", flush=True)
        return

    if not args.finalize_only:
        if args.subset == "all":
            wanted = ["ref_fwd", "ref_bwd"] + [f"{g:.3f}" for g in SWEEP_GAPS]
        else:
            wanted = [tok.strip() for tok in args.subset.split(",") if tok.strip()]

        for tok in wanted:
            if tok in ("ref_fwd", "ref_bwd"):
                is_bwd = tok == "ref_bwd"
                r = run_straight_ref(ref_meta["gds_path"], backward=is_bwd)
                if mp.am_master():
                    np.savez_compressed(cache_path_for(tok), **r)
                    ratio = float(np.median((np.abs(r["a_ref"]) ** 2) / np.maximum(r["flux_ref"], 1e-12)))
                    print(f"  [DONE MPI={mp.count_processors()}] 3D Straight {tok} ({float(r['elapsed_s']):.1f} s), |a|^2/flux={ratio:.4f}", flush=True)
            else:
                g_val = round(float(tok), 3)
                g_meta = gap_metas[f"{g_val:.3f}"]
                r = run_single_3d_ring(g_meta["gds_path"], gap_um=g_val)
                if mp.am_master():
                    np.savez_compressed(cache_path_for(gap_tag(g_val)), **r)
                    print(
                        f"  [DONE MPI={mp.count_processors()}] 3D Ring gap = {int(round(g_val*1000))} nm "
                        f"(t_end={float(r['meep_time_end']):.0f} ct, {float(r['elapsed_s']):.1f} s)",
                        flush=True,
                    )
            mpi_barrier()

    if args.skip_finalize:
        return

    if mp.am_master():
        sweep_summary, bwd_over_fwd_ratio = compute_sweep_summary()
        for g_val in SWEEP_GAPS:
            g_key = f"{int(round(g_val * 1000))}"
            ana = sweep_summary[g_key]["analysis"]
            cpk = ana["center_resonance"]
            print(
                f"  SUMMARY gap={int(round(g_val*1000)):3d} nm | res={cpk['wvl_nm']:.2f} nm: "
                f"Drop={cpk['drop_peak_pct']:5.2f}% (IL={cpk['drop_il_db']:.3f} dB), "
                f"Through={cpk['through_min_pct']:4.2f}% (Ext={cpk['through_ext_db']:.1f} dB), "
                f"FWHM={cpk['fwhm_nm']:.2f} nm, Q={cpk['loaded_Q']:.0f}, FSR={ana['mean_fsr_nm']:.2f} nm",
                flush=True,
            )
        canon_ana = sweep_summary[f"{int(round(CANON_GAP * 1000))}"]["analysis"]
        wvl_on_um = canon_ana["center_resonance"]["wvl_nm"] / 1000.0
        wvl_off_um = canon_ana["off_resonance_midpoint"]["wvl_nm"] / 1000.0
        q_canon = float(canon_ana["center_resonance"]["loaded_Q"])
        have_cached_waves = os.path.exists(cache_path_for("wave_on")) and os.path.exists(cache_path_for("wave_off"))
        targets = (wvl_on_um, wvl_off_um, q_canon, have_cached_waves, sweep_summary, bwd_over_fwd_ratio)
    else:
        targets = None

    wvl_on_um, wvl_off_um, q_canon, have_cached_waves, sweep_summary, bwd_over_fwd_ratio = mpi_bcast(targets)
    mpi_barrier()

    if not have_cached_waves:
        ey_on, fr_on, tm_on, ep_on, sz_on = capture_narrowband_dft_and_frames(
            canon_meta["gds_path"], wvl_on_um, loaded_q=q_canon, is_on_resonance=True
        )
        ey_off, fr_off, tm_off, ep_off, sz_off = capture_narrowband_dft_and_frames(
            canon_meta["gds_path"], wvl_off_um, loaded_q=q_canon, is_on_resonance=False
        )
    mpi_barrier()

    if mp.am_master():
        if have_cached_waves:
            won = np.load(cache_path_for("wave_on"))
            woff = np.load(cache_path_for("wave_off"))
            ey_on, fr_on, tm_on, ep_on, sz_on = won["ey"], won["frames"], won["times"], won["eps"], won["size"]
            ey_off, fr_off, tm_off, ep_off, sz_off = woff["ey"], woff["frames"], woff["times"], woff["eps"], woff["size"]

        canon_gds = os.path.join(GDS_DIR, "soi_microring_add_drop.gds")
        shutil.copy2(canon_meta["gds_path"], canon_gds)
        gds_sha = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()

        canon_key = f"{int(round(CANON_GAP * 1000))}"
        c_ana = sweep_summary[canon_key]["analysis"]

        result_json = {
            "lesson": 33,
            "slug": "soi-microring-add-drop-gds",
            "meep_version": mp.__version__,
            "mpi_ranks_per_job": int(mp.count_processors()),
            "resolution_px_per_um": RESOLUTION,
            "nfreq": NFREQ,
            "gdsfactory_version": gf.__version__,
            "gdstk_version": gdstk.__version__,
            "backward_vs_forward_yee_ratio_res20": round(bwd_over_fwd_ratio, 4),
            "platform": {
                "stack": "Symmetric SiO2-clad 220 nm SOI 4-Port Microring Add-Drop Wavelength Filter",
                "w_core_um": W_WG,
                "t_si_um": T_SI,
                "radius_um": R_RING,
                "length_x_um": L_X,
                "circumference_um": round(L_RT, 4),
                "min_bend_drc_um": 3.5,
                "min_gap_drc_nm": int(round(MIN_GAP_DRC * 1000)),
                "n_si": N_SI,
                "n_sio2": N_SIO2,
                "wvl_center_um": WVL0,
                "wvl_band_um": [WVL_MIN, WVL_MAX],
                "neff_bus_3d": pf_info["neff_bus_3d"],
                "ng_bus_3d": pf_info["ng_bus_3d"],
                "fsr_theory_1550nm_nm": pf_info["fsr_theory_1550nm_nm"],
                "canonical_gap_nm": int(round(CANON_GAP * 1000)),
                "canonical_res_wvl_nm": c_ana["center_resonance"]["wvl_nm"],
                "canonical_off_wvl_nm": c_ana["off_resonance_midpoint"]["wvl_nm"],
                "canonical_drop_peak_pct": c_ana["center_resonance"]["drop_peak_pct"],
                "canonical_through_min_pct": c_ana["center_resonance"]["through_min_pct"],
                "canonical_through_ext_db": c_ana["center_resonance"]["through_ext_db"],
                "canonical_fwhm_nm": c_ana["center_resonance"]["fwhm_nm"],
                "canonical_loaded_Q": c_ana["center_resonance"]["loaded_Q"],
                "canonical_fsr_nm": c_ana["mean_fsr_nm"],
                "canonical_finesse": c_ana["finesse"],
            },
            "canonical_gds": {
                "path": "assets/gds/soi_microring_add_drop.gds",
                "sha256": gds_sha,
                "gap_nm": int(round(CANON_GAP * 1000)),
                "radius_um": R_RING,
                "length_x_um": L_X,
                "circumference_um": round(L_RT, 4),
                "sx_um": SX_CELL,
                "sy_um": SY_CELL,
                "sz_um": SZ_3D,
                "dpml_um": DPML,
                "bend_drc_clean_3p5um": True,
                "gap_drc_clean_130nm": True,
            },
            "sweep_3d_soi": sweep_summary,
            "finalize_runtime_s": round(time.perf_counter() - t_start, 2),
        }
        with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result_json, f, indent=2)

        np.savez_compressed(
            os.path.join(OUT_DIR, "fields_and_frames.npz"),
            wvl_on_nm=np.array(wvl_on_um * 1000.0, dtype=np.float32),
            wvl_off_nm=np.array(wvl_off_um * 1000.0, dtype=np.float32),
            ey_on=ey_on,
            frames_on=fr_on,
            times_on=tm_on,
            eps_on=ep_on,
            size_on=sz_on,
            ey_off=ey_off,
            frames_off=fr_off,
            times_off=tm_off,
            eps_off=ep_off,
            size_off=sz_off,
        )
        cp = c_ana["center_resonance"]
        print(
            f"ALL DONE -> saved assets/meep/33/result.json (gap={int(round(CANON_GAP*1000))} nm: Drop={cp['drop_peak_pct']:.2f}%, "
            f"Through={cp['through_min_pct']:.2f}% [{cp['through_ext_db']:.1f} dB], Q={cp['loaded_Q']:.0f}, FSR={c_ana['mean_fsr_nm']:.2f} nm)!",
            flush=True,
        )


if __name__ == "__main__":
    main()
