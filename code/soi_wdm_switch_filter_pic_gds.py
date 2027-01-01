"""Meep Example 34 (Track 6 · Part 06 Capstone): Full-Circuit 220 nm SOI WDM Switch-Filter PIC in 3D FDTD.

Multi-Core MPICH Execution (Mandatory Default):
  Single 4-core P-core job:
    MEEP_CORES=0-3 /home/bgs43/.local/bin/meep-mpi4 code/soi_wdm_switch_filter_pic_gds.py

Workflow:
1. Assemble a complete multi-component 220 nm SOI WDM Switch-Filter Photonic Integrated Circuit
   (`soi_wdm_switch_filter_pic.gds`) in `gdsfactory` by connecting all five Track 6 building blocks:
   - Stage 1 (Wideband Thermo-Optic MMI-MZI Gate Switch): input 1x2 MMI splitter + four DRC-clean
     S-bends (`R_min = 5.90 um >= 3.50 um`) + `6.00 um` upper heated arm on layer `(1, 1)` overlaid
     with TiN Heater 1 `(47, 0)` and lower reference arm `(1, 0)` + output 2x1 MMI combiner.
   - Stage 2 (Inter-Stage Routing S-Bend & Diagnostic Bus): DRC-clean interconnect S-bend
     (`R_min = 4.29 um >= 3.50 um`) routing Stage 1's output down to the resonator bus, with an
     inter-stage mode monitor (`m_mid`) verifying cascaded link budget directly inside the 3D run.
   - Stage 3 (Thermo-Optically Tunable 4-Port Microring Add-Drop Filter): circular racetrack ring
     (`R = 3.565 um >= 3.50 um`, `L_x = 5.80 um`, circumference `L_rt = 34.00 um`, symmetric coupling
     `gap = 135 nm >= 130 nm` foundry DRC) on layer `(1, 2)` overlaid with arcuate TiN Heater 2 `(47, 0)`,
     coupled to lower Through Port `o2` (`+x`) and upper highway Drop Port `o3` (`-x` backward).
2. Ingest boolean-merged `.gds` polygons via `gdstk` into exact `mp.Block` buses/couplers (zero prism
   seams inside PML or coupling zones) + interior `mp.Prism` bends/tapers, calibrate 3D `dn_eff / dn_Si`
   for both heaters, calibrate `+x` and `-x` straight reference waveguides on matched Yee grid offsets,
   and simulate all 4 dual-heater full-circuit states across `301` C-band wavelengths (`1500-1600 nm`).
3. Export `assets/gds/soi_wdm_switch_filter_pic.gds`, `assets/meep/34/result.json`, and 3D `z = 0`
   full-chip `Re(Ey)` maps and time-domain wave propagation frames across the entire 63.4 um circuit.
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
OUT_DIR = os.path.join(REPO_ROOT, "assets", "meep", "34")
CACHE_DIR = os.path.join(OUT_DIR, "_mpi_cache")

W_WG = 0.50
T_SI = 0.22

# Stage 1: Compact Wideband MMI-MZI Thermo-Optic Gate Switch (centered at Y_MZI = -2.50 um)
Y_MZI = -2.50
W_MMI = 2.50
L_MMI = 5.50
W_TAPER = 1.00
L_TAPER = 3.40
GAP_MMI = 0.25
DX_FAN = 4.00
Y_ARM_REL = 1.25      # dy_fan = 0.625 um -> R_min = 5.90 um >= 3.50 um DRC clean!
L_ARM = 6.00
L_HEATER_STD = 120.0  # Standard foundry MZI heater reference length (um)

# Stage 2: Inter-Stage Routing S-Bend (-2.50 -> -4.20 um)
DX_LINK = 5.80        # dy_link = -1.70 um -> R_min = 4.29 um >= 3.50 um DRC clean!

# Stage 3: Tunable 4-Port Microring Add-Drop Wavelength Filter (centered at y = 0.0)
R_RING = 3.565        # >= 3.50 um bend DRC clean; R + W_WG + GAP = 3.565 + 0.500 + 0.135 = 4.200 um (exact Yee pixel!)
L_X_RING = 5.80       # L_rt = 2*pi*3.565 + 11.60 = 33.9996 um (34.00 um exact, strong DRC-clean critical coupling!)
L_RT = 2.0 * math.pi * R_RING + 2.0 * L_X_RING
GAP_RING = 0.135      # 135 nm >= 130 nm foundry immersion min-gap DRC clean!
MIN_GAP_DRC = 0.130
Y_TOP = +(R_RING + W_WG + GAP_RING)  # +4.2000 um (+84 px at res=20)
Y_BOT = -(R_RING + W_WG + GAP_RING)  # -4.2000 um (-84 px at res=20)

DN_SI_DT = 1.86e-4    # Silicon thermo-optic coefficient dn_Si/dT (K^-1) at 1550 nm

RESOLUTION = 20
DPML = 1.0
SX_CELL = 63.40       # [-31.70, +31.70] um; inner x-PML [-30.70, +30.70] um
SY_CELL = 12.40       # [-6.20, +6.20] um; inner y-PML [-5.20, +5.20] um
SY_REF = 4.40         # Compact 88-px straight reference cell with identical Yee sub-pixel alignment
SZ_3D = 3.20          # [-1.60, +1.60] um; inner z-PML [-0.60, +0.60] um
PORT_SPAN_Y = 1.64
Z_MON_SPAN = 1.00

N_SI = 3.48
N_SIO2 = 1.44
WVL0 = 1.55
WVL_MIN, WVL_MAX = 1.50, 1.60
NFREQ = 301

FCEN = 1.0 / WVL0
FMIN, FMAX = 1.0 / WVL_MAX, 1.0 / WVL_MIN
FCEN_MON = 0.5 * (FMIN + FMAX)
DF_MON = FMAX - FMIN
FCEN_SRC = FCEN_MON
DF_SRC = 1.45 * DF_MON
SRC_CUTOFF = 3.2

LAYER_SI = (1, 0)         # Passive 220 nm SOI silicon core (n = 3.48)
LAYER_SI_MZI = (1, 1)     # Heater 1: MZI upper thermo-optic phase arm (n = 3.48 + dn_mzi)
LAYER_SI_RING = (1, 2)    # Heater 2: Tunable microring resonator core (n = 3.48 + dn_ring)
LAYER_CELL = (10, 0)      # 3D FDTD xy simulation boundary
LAYER_P1 = (11, 0)        # Port o1: Left WDM Bus Input (+x) & Reflection (-x) at y = -2.50 um
LAYER_P2 = (12, 0)        # Port o2: Lower-Right Through WDM Output (+x) at y = -4.20 um
LAYER_P3 = (13, 0)        # Port o3: Upper-Left Drop Channel Output (-x backward!) at y = +4.20 um
LAYER_P4 = (14, 0)        # Port o4: Upper-Right Add / Isolation Port (+x) at y = +4.20 um
LAYER_SRC = (15, 0)       # Fundamental TE0 EigenModeSource plane on Port o1 lead
LAYER_PM = (16, 0)        # Inter-stage diagnostic mode monitor between Stage 2 S-bend & Stage 3 Ring
LAYER_HEATER = (47, 0)    # TiN Heater 1 (MZI) & Heater 2 (Microring) + contact pads visual mask

# 4 Full-Circuit Dual-Heater Operating States: (mzi_phase_over_pi, ring_roundtrip_phase_over_pi)
PIC_STATES = {
    "on_ring000": (0.00, 0.00),  # Gate ON, Baseline Ch-A Drop (Delta_T_ring = 0 K)
    "on_ring030": (0.00, 0.30),  # Gate ON, Fine WDM Grid Tuning (+0.15*FSR ~ +2.8 nm, Delta_T_ring ~ +39 K)
    "on_ring100": (0.00, 1.00),  # Gate ON, Half-FSR Channel Routing Swap (+FSR/2 ~ +9.3 nm, Delta_T_ring ~ +131 K)
    "off_gate":   (1.00, 0.00),  # Gate OFF, MZI Destructive Shutter (Delta_phi_MZI = pi, Delta_T_120um ~ +35 K)
}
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


def build_wdm_pic_gds(gds_path: str, straight_ref_only: bool = False) -> dict:
    """Author the full-circuit 220 nm SOI WDM Switch-Filter PIC (or Yee-matched straight reference) in gdsfactory."""
    if os.path.exists(gds_path) and os.path.getsize(gds_path) > 512:
        # Return deterministic geometry metadata without parallel file-overwrite race
        pass

    c = gf.Component(f"soi_wdm_pic_{'ref' if straight_ref_only else 'full'}_{os.getpid()}")
    xs_si = gf.cross_section.strip(width=W_WG, layer=LAYER_SI, radius_min=3.5)
    xs_mzi = gf.cross_section.strip(width=W_WG, layer=LAYER_SI_MZI, radius_min=3.5)
    xs_ring = gf.cross_section.strip(width=W_WG, layer=LAYER_SI_RING, radius_min=3.5)
    bend_circ = gf.partial(gf.components.bend_circular, npoints=129)

    y_mmi_p = 0.5 * (W_TAPER + GAP_MMI)  # 0.625 um
    dy_fan = Y_ARM_REL - y_mmi_p         # 0.625 um
    bend_up = gf.components.bend_s(size=(DX_FAN, +dy_fan), cross_section=xs_si, npoints=65)
    bend_dn = gf.components.bend_s(size=(DX_FAN, -dy_fan), cross_section=xs_si, npoints=65)
    bend_link = gf.components.bend_s(size=(DX_LINK, Y_BOT - Y_MZI), cross_section=xs_si, npoints=81)

    r_min_fan = float(bend_up.info["min_bend_radius"])
    r_min_link = float(bend_link.info["min_bend_radius"])
    r_min_all = min(r_min_fan, r_min_link, R_RING)

    x_left_end, x_right_end = -0.5 * SX_CELL - 0.6, +0.5 * SX_CELL + 0.6
    x_mzi_start = -29.40
    x_ring_c = +22.60
    sy_used = SY_REF if straight_ref_only else SY_CELL

    if straight_ref_only:
        c.add_polygon(
            [(x_left_end, -0.5 * W_WG), (x_right_end, -0.5 * W_WG),
             (x_right_end, +0.5 * W_WG), (x_left_end, +0.5 * W_WG)],
            layer=LAYER_SI,
        )
        x_mzi_end = 9.20
        x_link_end = 15.00
    else:
        # --- Stage 1: Thermo-Optic MMI-MZI Gate Switch ---
        m_in = c << gf.components.mmi1x2(
            width=W_WG, width_taper=W_TAPER, length_taper=L_TAPER,
            length_mmi=L_MMI, width_mmi=W_MMI, gap_mmi=GAP_MMI, cross_section=xs_si,
        )
        m_in.dmove((x_mzi_start - float(m_in.ports["o1"].center[0]), Y_MZI - float(m_in.ports["o1"].center[1])))

        b_ul = c << bend_up
        b_dl = c << bend_dn
        b_ul.connect("o1", m_in.ports["o2"])
        b_dl.connect("o1", m_in.ports["o3"])

        arm_up = c << gf.components.straight(length=L_ARM, cross_section=xs_mzi)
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
        x_mzi_end = float(m_out.ports["o1"].center[0])  # +10.20 um

        # --- Stage 2: Inter-Stage Routing S-Bend ---
        s_link = c << bend_link
        s_link.connect("o1", m_out.ports["o1"])
        x_link_end = float(s_link.ports["o2"].center[0])  # +16.00 um

        # --- Stage 3: Tunable 4-Port Microring Add-Drop Filter ---
        # Build closed racetrack ring on LAYER_SI_RING = (1, 2)
        str_top = c << gf.components.straight(length=L_X_RING, cross_section=xs_ring)
        str_bot = c << gf.components.straight(length=L_X_RING, cross_section=xs_ring)
        arc_r = c << bend_circ(radius=R_RING, angle=180, cross_section=xs_ring)
        arc_l = c << bend_circ(radius=R_RING, angle=180, cross_section=xs_ring)

        str_bot.dmove((x_ring_c - 0.5 * L_X_RING - float(str_bot.ports["o1"].center[0]), -R_RING - float(str_bot.ports["o1"].center[1])))
        arc_r.connect("o1", str_bot.ports["o2"])
        str_top.connect("o1", arc_r.ports["o2"])
        arc_l.connect("o1", str_top.ports["o2"])

        # PML-penetrating continuous silicon bus waveguides on LAYER_SI = (1, 0):
        # 1) Left Input lead into Stage 1 MZI (y = Y_MZI = -2.50 um)
        c.add_polygon(
            [(x_left_end, Y_MZI - 0.5 * W_WG), (x_mzi_start + 0.04, Y_MZI - 0.5 * W_WG),
             (x_mzi_start + 0.04, Y_MZI + 0.5 * W_WG), (x_left_end, Y_MZI + 0.5 * W_WG)],
            layer=LAYER_SI,
        )
        # 2) Lower Through bus from Stage 2 S-bend exit through Stage 3 Ring coupler & right +x PML (y = Y_BOT = -4.20 um)
        c.add_polygon(
            [(x_link_end - 0.04, Y_BOT - 0.5 * W_WG), (x_right_end, Y_BOT - 0.5 * W_WG),
             (x_right_end, Y_BOT + 0.5 * W_WG), (x_link_end - 0.04, Y_BOT + 0.5 * W_WG)],
            layer=LAYER_SI,
        )
        # 3) Upper Drop/Add highway bus spanning full chip from left -x PML (Drop o3) to right +x PML (Add o4) at y = Y_TOP = +4.20 um
        c.add_polygon(
            [(x_left_end, Y_TOP - 0.5 * W_WG), (x_right_end, Y_TOP - 0.5 * W_WG),
             (x_right_end, Y_TOP + 0.5 * W_WG), (x_left_end, Y_TOP + 0.5 * W_WG)],
            layer=LAYER_SI,
        )

        # Visual TiN Heater 1 (MZI upper arm) & TiN Heater 2 (Microring resonator) on LAYER_HEATER = (47, 0)
        xh0 = float(arm_up.ports["o1"].center[0])
        xh1 = float(arm_up.ports["o2"].center[0])
        yh_mzi = Y_MZI + Y_ARM_REL
        c.add_polygon([(xh0, yh_mzi - 0.52), (xh1, yh_mzi - 0.52), (xh1, yh_mzi + 0.52), (xh0, yh_mzi + 0.52)], layer=LAYER_HEATER)
        c.add_polygon([(xh0 - 0.3, yh_mzi + 0.52), (xh0 + 1.6, yh_mzi + 0.52), (xh0 + 1.6, yh_mzi + 1.32), (xh0 - 0.3, yh_mzi + 1.32)], layer=LAYER_HEATER)
        c.add_polygon([(xh1 - 1.6, yh_mzi + 0.52), (xh1 + 0.3, yh_mzi + 0.52), (xh1 + 0.3, yh_mzi + 1.32), (xh1 - 1.6, yh_mzi + 1.32)], layer=LAYER_HEATER)

        # Arcuate horseshoe TiN heater around left & right ring bends
        for sgn in (-1.0, +1.0):
            xc_arc = x_ring_c + sgn * 0.5 * L_X_RING
            ang0 = -0.38 * math.pi if sgn > 0 else +0.62 * math.pi
            ang1 = +0.38 * math.pi if sgn > 0 else +1.38 * math.pi
            pts_arc = []
            for k in range(28):
                a = ang0 + (ang1 - ang0) * k / 27.0
                pts_arc.append((xc_arc + (R_RING + 0.44) * math.cos(a), (R_RING + 0.44) * math.sin(a)))
            for k in range(28):
                a = ang1 - (ang1 - ang0) * k / 27.0
                pts_arc.append((xc_arc + (R_RING - 0.44) * math.cos(a), (R_RING - 0.44) * math.sin(a)))
            c.add_polygon(pts_arc, layer=LAYER_HEATER)

    c.add_polygon(
        [(-0.5 * SX_CELL, -0.5 * sy_used), (0.5 * SX_CELL, -0.5 * sy_used),
         (0.5 * SX_CELL, 0.5 * sy_used), (-0.5 * SX_CELL, 0.5 * sy_used)],
        layer=LAYER_CELL,
    )

    x_src = -0.5 * SX_CELL + DPML + 0.45       # -30.25 um
    x_left_m = -0.5 * SX_CELL + DPML + 0.90    # -29.80 um (outside MZI start -29.40 um!)
    x_mid_m = 0.5 * (x_link_end + (x_ring_c - 0.5 * L_X_RING - R_RING - 0.5 * W_WG))  # +15.44 um (pure isolated straight inter-stage lead!)
    x_right_m = +0.5 * SX_CELL - DPML - 0.65   # +30.05 um (outside ring outer right +29.315 um!)
    eps_x = 0.005

    y_p1 = 0.0 if straight_ref_only else Y_MZI
    y_p2 = 0.0 if straight_ref_only else Y_BOT
    y_p3 = 0.0 if straight_ref_only else Y_TOP

    markers = [
        (x_src, y_p1, PORT_SPAN_Y, LAYER_SRC),
        (x_left_m, y_p1, PORT_SPAN_Y, LAYER_P1),
        (x_right_m, y_p2, PORT_SPAN_Y, LAYER_P2),
        (x_left_m, y_p3, PORT_SPAN_Y, LAYER_P3),
        (x_right_m, y_p3, PORT_SPAN_Y, LAYER_P4),
        (x_mid_m, y_p2, 1.50, LAYER_PM),
    ]
    for xm, ym, sp_y, lyr in markers:
        c.add_polygon(
            [(xm - eps_x, ym - 0.5 * sp_y), (xm + eps_x, ym - 0.5 * sp_y),
             (xm + eps_x, ym + 0.5 * sp_y), (xm - eps_x, ym + 0.5 * sp_y)],
            layer=lyr,
        )

    if not (os.path.exists(gds_path) and os.path.getsize(gds_path) > 512):
        tmp_raw = f"{gds_path}.{os.getpid()}.raw.gds"
        tmp_clean = f"{gds_path}.{os.getpid()}.clean.gds"
        c.write_gds(tmp_raw)
        lib_raw = gdstk.read_gds(tmp_raw)
        top_raw = [cell for cell in lib_raw.top_level() if not cell.name.startswith("$$$")][0]
        top_raw.flatten()

        out_lib = gdstk.Library(unit=lib_raw.unit, precision=lib_raw.precision)
        out_cell = out_lib.new_cell("soi_wdm_switch_filter_pic" if not straight_ref_only else "soi_pic_bus_ref")
        merge_layers = {LAYER_SI, LAYER_SI_MZI, LAYER_SI_RING}
        for lyr in merge_layers:
            polys = [p for p in top_raw.polygons if (p.layer, p.datatype) == lyr]
            if polys:
                for mp_poly in gdstk.boolean(polys, [], "or", layer=lyr[0], datatype=lyr[1]):
                    out_cell.add(mp_poly)
        for p in top_raw.polygons:
            if (p.layer, p.datatype) not in merge_layers:
                out_cell.add(p)
        out_lib.write_gds(tmp_clean)
        os.replace(tmp_clean, gds_path)
        if os.path.exists(tmp_raw):
            os.remove(tmp_raw)

    return {
        "gds_path": gds_path,
        "sx_um": SX_CELL,
        "sy_um": SY_CELL,
        "sz_um": SZ_3D,
        "dpml_um": DPML,
        "y_mzi_um": Y_MZI,
        "y_bot_um": round(Y_BOT, 4),
        "y_top_um": round(Y_TOP, 4),
        "x_mzi_start_um": x_mzi_start,
        "x_mzi_end_um": round(x_mzi_end, 4),
        "x_link_end_um": round(x_link_end, 4),
        "x_ring_center_um": x_ring_c,
        "mzi_arm_length_um": L_ARM,
        "ring_radius_um": R_RING,
        "ring_length_x_um": L_X_RING,
        "ring_circumference_um": round(L_RT, 4),
        "ring_gap_nm": int(round(GAP_RING * 1000)),
        "min_bend_radius_um": round(r_min_all, 4),
        "fan_sbend_min_radius_um": round(r_min_fan, 4),
        "link_sbend_min_radius_um": round(r_min_link, 4),
        "bend_drc_clean_3p5um": bool(r_min_all >= 3.5),
        "gap_drc_clean_130nm": bool(GAP_RING >= MIN_GAP_DRC - 1e-9),
    }


def load_gds_into_meep(gds_path: str, dn_mzi: float = 0.0, dn_ring: float = 0.0):
    """Ingest boolean-merged multi-layer PIC GDSII polygons into PML-safe Blocks + interior Prisms."""
    lib = gdstk.read_gds(gds_path)
    top = [cell for cell in lib.top_level() if not cell.name.startswith("$$$")][0]
    top.flatten()

    mat_si = mp.Medium(index=N_SI)
    mat_mzi = mp.Medium(index=N_SI + dn_mzi)
    mat_ring = mp.Medium(index=N_SI + dn_ring)

    x_mzi_cuts = [
        -29.40, -28.20, -27.10, -26.00,
        -20.50, -19.30, -18.20, -17.10, -16.10, -15.10, -14.10, -13.10,
        -7.10, -6.10, -5.10, -4.10, -3.10, -2.00, -0.90, +0.30,
        +5.80, +6.90, +8.00, +9.20, +10.20, +11.20, +12.20, +13.10, +14.05, +15.00,
    ]
    x_ring_cuts = [round(22.60 - 0.5 * L_X_RING, 4), round(22.60 + 0.5 * L_X_RING, 4)]

    geom = []
    for lyr, mat, cuts in [
        (LAYER_SI, mat_si, x_mzi_cuts),
        (LAYER_SI_MZI, mat_mzi, []),
        (LAYER_SI_RING, mat_ring, x_ring_cuts),
    ]:
        raw = [p for p in top.polygons if (p.layer, p.datatype) == lyr]
        if not raw:
            continue
        merged = gdstk.boolean(raw, [], "or", layer=lyr[0], datatype=lyr[1])
        for poly in merged:
            (xmin, ymin), (xmax, ymax) = poly.bounding_box()
            rect_area = (xmax - xmin) * (ymax - ymin)
            if len(poly.points) == 4 and abs(poly.area() - rect_area) < 1e-5:
                groups = [[poly]]
            elif cuts:
                active_cuts = [cx for cx in cuts if xmin + 1e-4 < cx < xmax - 1e-4]
                groups = gdstk.slice(poly, active_cuts, "x") if active_cuts else [[poly]]
            else:
                groups = [[poly]]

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
                                material=mat,
                            )
                        )
                    else:
                        verts = [mp.Vector3(float(x), float(y), -0.5 * T_SI) for x, y in sp.points]
                        geom.append(mp.Prism(vertices=verts, height=T_SI, axis=mp.Vector3(0, 0, 1), material=mat))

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
        layer_vol(LAYER_PM, collapse_x=True, z_span=Z_MON_SPAN),
    )


def run_preflight(pic_meta: dict, ref_meta: dict, preflight_copy_path: str | None = None, bench_steps: int = 0) -> dict:
    """Export native Meep 3D sim.plot2D() of the full WDM PIC and calibrate 3D thermo-optic dn_eff/dn_Si & n_g."""
    # 1) Fast 3D eigenmode calibration on compact straight reference cell
    geom_r0, cell_r, _, _, p2_r, _, _, _ = load_gds_into_meep(ref_meta["gds_path"])
    sim_r0 = mp.Simulation(
        cell_size=cell_r.size, resolution=RESOLUTION, geometry=geom_r0,
        default_material=mp.Medium(index=N_SIO2), boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)], subpixel_tol=1e-3, subpixel_maxeval=2000,
    )
    sim_r0.init_sim()
    df_p = 0.005 * FCEN
    em_c = sim_r0.get_eigenmode(FCEN, mp.X, p2_r, 1, mp.Vector3(2.35 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em_p = sim_r0.get_eigenmode(FCEN + df_p, mp.X, p2_r, 1, mp.Vector3(2.35 * (FCEN + df_p), 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    em_m = sim_r0.get_eigenmode(FCEN - df_p, mp.X, p2_r, 1, mp.Vector3(2.35 * (FCEN - df_p), 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    neff_0 = float(em_c.k.x / FCEN)
    ng_3d = float((em_p.k.x - em_m.k.x) / (2.0 * df_p))
    sim_r0.reset_meep()

    dn_probe = 0.010
    geom_r1 = [
        mp.Block(size=g.size, center=g.center, material=mp.Medium(index=N_SI + dn_probe))
        for g in geom_r0 if isinstance(g, mp.Block)
    ]
    sim_r1 = mp.Simulation(
        cell_size=cell_r.size, resolution=RESOLUTION, geometry=geom_r1,
        default_material=mp.Medium(index=N_SIO2), boundary_layers=[mp.PML(DPML)],
        symmetries=[mp.Mirror(mp.Z, phase=+1)], subpixel_tol=1e-3, subpixel_maxeval=2000,
    )
    sim_r1.init_sim()
    em_h = sim_r1.get_eigenmode(FCEN, mp.X, p2_r, 1, mp.Vector3(2.35 * FCEN, 0, 0), match_frequency=True, parity=mp.EVEN_Z)
    neff_h = float(em_h.k.x / FCEN)
    sim_r1.reset_meep()

    dneff_dnsi = (neff_h - neff_0) / dn_probe
    dnsi_mzi_pi = WVL0 / (2.0 * dneff_dnsi * L_ARM)
    dnsi_ring_pi = WVL0 / (2.0 * dneff_dnsi * L_RT)
    dt_mzi_pi_120um = (dnsi_mzi_pi * (L_ARM / L_HEATER_STD)) / DN_SI_DT
    dt_ring_pi_k = dnsi_ring_pi / DN_SI_DT
    fsr_theory_nm = (WVL0 ** 2) / (ng_3d * L_RT) * 1000.0

    # 2) Full-circuit 3D sim.plot2D() preflight check (+ optional step-speed benchmark)
    geom, cell_v, src_v, p1_v, p2_v, p3_v, p4_v, pm_v = load_gds_into_meep(pic_meta["gds_path"])
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=geom,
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
        subpixel_maxeval=6000,
    )
    for pv in (p1_v, p2_v, p3_v, p4_v, pm_v):
        sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=pv.center, size=pv.size))
    t_init0 = time.perf_counter()
    sim.init_sim()
    init_s = time.perf_counter() - t_init0

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13.5, 6.2), gridspec_kw={"height_ratios": [1.55, 1.0]}, layout="constrained")
    sim.plot2D(ax=ax1, output_plane=mp.Volume(center=mp.Vector3(0, 0, 0), size=mp.Vector3(cell_v.size.x, cell_v.size.y, 0)))
    ax1.set_title(
        f"Meep 3D sim.plot2D (xy @ z=0): Full-Circuit 220 nm SOI WDM Switch-Filter PIC ({SX_CELL:.1f} x {SY_CELL:.1f} x {SZ_3D:.1f} µm³)\n"
        f"[Stage 1: MMI-MZI Gate] -> [Stage 2: S-Bend (R_min={pic_meta['link_sbend_min_radius_um']:.2f} µm)] -> [Stage 3: Ring Add-Drop (R={R_RING:.3f} µm, gap={pic_meta['ring_gap_nm']} nm, L_rt={L_RT:.2f} µm)]",
        fontsize=9.8,
    )
    sim.plot2D(ax=ax2, output_plane=mp.Volume(center=mp.Vector3(pic_meta["x_ring_center_um"], 0, 0), size=mp.Vector3(0, cell_v.size.y, cell_v.size.z)))
    ax2.set_title(
        f"Stage 3 Ring Coupler Cross-Section (yz @ x={pic_meta['x_ring_center_um']:.1f} µm): n_eff={neff_0:.4f}, n_g={ng_3d:.3f}, dn_eff/dn_Si={dneff_dnsi:.4f} | "
        f"FSR_theory={fsr_theory_nm:.2f} nm, ΔT_MZI,π(120 µm)={dt_mzi_pi_120um:.1f} K, ΔT_ring,π={dt_ring_pi_k:.1f} K",
        fontsize=9.3,
    )
    out_native = os.path.join(OUT_DIR, "00_native_layout.png")
    if mp.am_master():
        fig.savefig(out_native, dpi=155, facecolor="white")
        if preflight_copy_path:
            os.makedirs(os.path.dirname(preflight_copy_path), exist_ok=True)
            shutil.copy2(out_native, preflight_copy_path)
    plt.close(fig)

    step_s = 0.0
    if bench_steps > 0:
        sim.run(until=1.0 / RESOLUTION)  # warmup step 1
        t_b0 = time.perf_counter()
        sim.run(until=float(bench_steps) / RESOLUTION)
        step_s = (time.perf_counter() - t_b0) / max(1, bench_steps - 1)
    sim.reset_meep()

    info = {
        "resolution_px_per_um": RESOLUTION,
        "mpi_ranks": int(mp.count_processors()),
        "n_geom_objects": len(geom),
        "init_sim_s": round(init_s, 2),
        "bench_s_per_step": round(step_s, 5),
        "neff_3d": round(neff_0, 5),
        "ng_3d": round(ng_3d, 4),
        "dneff_dnsi_3d": round(dneff_dnsi, 5),
        "dnsi_mzi_pi": round(dnsi_mzi_pi, 6),
        "dnsi_ring_pi": round(dnsi_ring_pi, 6),
        "dt_mzi_pi_120um_k": round(dt_mzi_pi_120um, 2),
        "dt_ring_pi_k": round(dt_ring_pi_k, 2),
        "dt_ring_quarter_pi_k": round(0.25 * dt_ring_pi_k, 2),
        "fsr_theory_1550nm_nm": round(fsr_theory_nm, 3),
    }
    if mp.am_master():
        with open(os.path.join(CACHE_DIR, "pic_preflight.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(
            f"[PREFLIGHT] MPI={info['mpi_ranks']} | objs={len(geom)} | init={init_s:.1f}s | step={step_s:.4f}s | "
            f"neff={neff_0:.4f}, n_g={ng_3d:.4f}, dn_eff/dn_Si={dneff_dnsi:.4f} | "
            f"FSR_th={fsr_theory_nm:.2f} nm | dT_MZI_pi(120um)={dt_mzi_pi_120um:.1f} K | dT_ring_pi={dt_ring_pi_k:.1f} K",
            flush=True,
        )
    return info


def run_straight_ref(gds_path: str, backward: bool = False) -> dict:
    """Run +x forward (or -x backward) straight 3D SOI bus reference on compact SY_REF cell."""
    t0 = time.perf_counter()
    geom, cell_v, src_v, p1_v, p2_v, _, _, _ = load_gds_into_meep(gds_path)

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
        geometry=geom,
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
        subpixel_tol=1e-3,
        subpixel_maxeval=2500,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))
    sim.run(until_after_sources=mp.stop_when_fields_decayed(30.0, mp.Ey, decay_pt, 1e-6))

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


def run_single_3d_pic(gds_path: str, state_key: str, mzi_pi: float, ring_pi: float, pf_info: dict) -> dict:
    """Run one full-circuit 3D WDM Switch-Filter PIC dual-heater configuration across 301 C-band wavelengths."""
    t0 = time.perf_counter()
    dn_mzi = mzi_pi * float(pf_info["dnsi_mzi_pi"])
    dn_ring = ring_pi * float(pf_info["dnsi_ring_pi"])

    geom, cell_v, src_v, p1_v, p2_v, p3_v, p4_v, pm_v = load_gds_into_meep(gds_path, dn_mzi=dn_mzi, dn_ring=dn_ring)
    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=geom,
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
        subpixel_maxeval=6000,
    )
    m1 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p1_v.center, size=p1_v.size))
    m2 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p2_v.center, size=p2_v.size))
    m3 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p3_v.center, size=p3_v.size))
    m4 = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=p4_v.center, size=p4_v.size))
    mm = sim.add_mode_monitor(FCEN_MON, DF_MON, NFREQ, mp.ModeRegion(center=pm_v.center, size=pm_v.size))

    # Ring optical round-trip is n_g * 34.00 ~ 134.9 ct; dT = 145.0 ct catches every wavepacket passage monotonically
    ring_top_pt = mp.Vector3(22.60, +R_RING, 0.0)
    t_cap = 390.0 if mzi_pi >= 0.95 else 1820.0
    decay_stop = mp.stop_when_fields_decayed(145.0, mp.Ey, ring_top_pt, 8e-4)
    sim.run(until_after_sources=lambda s: bool(decay_stop(s)) or (float(s.meep_time()) >= t_cap))
    # Allow final dropped wavepacket traveling -x across the 52.4 um upper Drop highway (n_g * 52.4 ~ 208 ct) to finish crossing m3!
    sim.run(until=210.0)
    t_final = float(sim.meep_time())

    freqs = np.array(mp.get_flux_freqs(m2), dtype=float)
    c1 = sim.get_eigenmode_coefficients(m1, [1], eig_parity=mp.EVEN_Z)
    c2 = sim.get_eigenmode_coefficients(m2, [1], eig_parity=mp.EVEN_Z)
    c3 = sim.get_eigenmode_coefficients(m3, [1], eig_parity=mp.EVEN_Z)
    c4 = sim.get_eigenmode_coefficients(m4, [1], eig_parity=mp.EVEN_Z)
    cm = sim.get_eigenmode_coefficients(mm, [1], eig_parity=mp.EVEN_Z)

    flux2 = np.array(mp.get_fluxes(m2), dtype=float)
    flux3 = -np.array(mp.get_fluxes(m3), dtype=float)
    fluxm = np.array(mp.get_fluxes(mm), dtype=float)

    sim.reset_meep()
    return {
        "mzi_pi": np.array(mzi_pi, dtype=np.float64),
        "ring_pi": np.array(ring_pi, dtype=np.float64),
        "dn_mzi": np.array(dn_mzi, dtype=np.float64),
        "dn_ring": np.array(dn_ring, dtype=np.float64),
        "freqs": freqs,
        "wvls_um": 1.0 / freqs,
        "a1_bwd": c1.alpha[0, :, 1],
        "a2_fwd": c2.alpha[0, :, 0],
        "a3_bwd": c3.alpha[0, :, 1],
        "a4_fwd": c4.alpha[0, :, 0],
        "amid_fwd": cm.alpha[0, :, 0],
        "flux2": flux2,
        "flux3": flux3,
        "fluxm": fluxm,
        "meep_time_end": np.array(t_final, dtype=np.float64),
        "elapsed_s": np.array(round(time.perf_counter() - t0, 2), dtype=np.float64),
    }


def capture_full_pic_wave(
    gds_path: str,
    wvl_target_um: float,
    dn_mzi: float,
    dn_ring: float,
    t_build: float,
    record_frames: bool = True,
    n_frames: int = N_WAVE_FRAMES,
):
    """Run narrowband quasi-CW 3D wave across the entire 63.4 um PIC to capture z=0 steady-state Re(Ey) + frames."""
    f_t = 1.0 / wvl_target_um
    geom, cell_v, src_v, _, _, _, _, _ = load_gds_into_meep(gds_path, dn_mzi=dn_mzi, dn_ring=dn_ring)

    sim = mp.Simulation(
        cell_size=cell_v.size,
        resolution=RESOLUTION,
        geometry=geom,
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
        subpixel_maxeval=6000,
    )
    interior = mp.Volume(
        center=mp.Vector3(0, 0, 0),
        size=mp.Vector3(cell_v.size.x - 2.0 * DPML, cell_v.size.y - 2.0 * DPML, 0.0),
    )

    frames, times, eps_holder = [], [], []
    dt_f = t_build / max(1, n_frames - 1)
    next_t = [0.0]

    def step_rec(s):
        if not eps_holder:
            eps_holder.append(np.real(np.asarray(s.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))
        if record_frames:
            t_now = float(s.meep_time())
            if len(frames) < n_frames and t_now + 1e-6 >= next_t[0]:
                # Downsample 2x along x/y ONLY for GIF frame storage so NPZ stays compact (< 8 MB) while keeping 600x110 crisp pixels!
                arr = np.real(np.asarray(s.get_array(vol=interior, component=mp.Ey))).astype(np.float32)
                frames.append(arr)
                times.append(t_now)
                next_t[0] += dt_f

    sim.run(step_rec, until=t_build)
    ey_steady = np.real(np.asarray(sim.get_array(vol=interior, component=mp.Ey))).astype(np.float32)
    if not eps_holder:
        eps_holder.append(np.real(np.asarray(sim.get_array(vol=interior, component=mp.Dielectric))).astype(np.float32))
    sim.reset_meep()

    if record_frames:
        while len(frames) < n_frames:
            frames.append(frames[-1])
            times.append(times[-1] + dt_f)
        fr_arr = np.stack(frames[:n_frames], axis=0)
        tm_arr = np.array(times[:n_frames], dtype=np.float32)
    else:
        fr_arr = np.zeros((1, 2, 2), dtype=np.float32)
        tm_arr = np.zeros((1,), dtype=np.float32)

    return (
        ey_steady,
        fr_arr,
        tm_arr,
        eps_holder[0],
        np.array([interior.size.x, interior.size.y], dtype=np.float32),
    )


def analyze_pic_spectrum(wvls_nm: np.ndarray, drop_pct: np.ndarray, through_pct: np.ndarray, mid_pct: np.ndarray) -> dict:
    """Detect C-band Drop resonances across the full PIC and compute Drop %, Through %, inter-stage %, FWHM, Q, and FSR."""
    order = np.argsort(wvls_nm)
    w = wvls_nm[order]
    dr = drop_pct[order]
    th = through_pct[order]
    md = mid_pct[order]

    peaks = []
    min_sep = max(6, int(9.0 / np.mean(np.diff(w))))
    for i in range(2, len(dr) - 2):
        if dr[i] > 20.0 and dr[i] >= dr[i - 1] and dr[i] >= dr[i + 1] and dr[i] >= np.max(dr[max(0, i - min_sep):min(len(dr), i + min_sep + 1)]) - 1e-9:
            if not peaks or (w[i] - peaks[-1]["wvl_nm"] > 9.0):
                y1, y2, y3 = dr[i - 1], dr[i], dr[i + 1]
                denom = (y1 - 2.0 * y2 + y3)
                delta = float(np.clip(0.5 * (y1 - y3) / denom if abs(denom) > 1e-9 else 0.0, -0.5, 0.5))
                dw = float(w[i + 1] - w[i - 1]) * 0.5
                w_pk = float(w[i] + delta * dw)
                dr_pk = float(y2 - 0.25 * (y1 - y3) * delta)
                th_min = float(np.min(th[max(0, i - 2):min(len(th), i + 3)]))
                md_at_pk = float(md[i])

                half_lvl = 0.5 * dr_pk
                il = i
                while il > 0 and dr[il] > half_lvl:
                    il -= 1
                wl_h = float(w[il] + (half_lvl - dr[il]) / max(dr[il + 1] - dr[il], 1e-9) * (w[il + 1] - w[il])) if il < i else float(w[0])
                ir = i
                while ir < len(dr) - 1 and dr[ir] > half_lvl:
                    ir += 1
                wr_h = float(w[ir - 1] + (half_lvl - dr[ir - 1]) / min(dr[ir] - dr[ir - 1], -1e-9) * (w[ir] - w[ir - 1])) if ir > i else float(w[-1])

                fwhm = max(0.20, wr_h - wl_h)
                q_loaded = w_pk / fwhm
                ext_db = -10.0 * math.log10(max(th_min / 100.0, 1e-6))
                il_db = max(0.0, -10.0 * math.log10(max(dr_pk / 100.0, 1e-6)))
                ring_local_drop_pct = min(100.0, (dr_pk / max(md_at_pk, 1.0)) * 100.0)
                peaks.append({
                    "idx": int(i),
                    "wvl_nm": round(w_pk, 3),
                    "pic_drop_peak_pct": round(min(dr_pk, 100.0), 2),
                    "pic_drop_il_db": round(il_db, 3),
                    "pic_through_min_pct": round(th_min, 2),
                    "pic_through_ext_db": round(ext_db, 2),
                    "stage12_bus_pct": round(md_at_pk, 2),
                    "stage3_ring_drop_efficiency_pct": round(ring_local_drop_pct, 2),
                    "fwhm_nm": round(fwhm, 3),
                    "loaded_Q": round(q_loaded, 1),
                })

    interior_pks = [p for p in peaks if 1506.0 <= p["wvl_nm"] <= 1594.0] or peaks
    center_pk = min(interior_pks, key=lambda p: abs(p["wvl_nm"] - 1550.0)) if interior_pks else None
    fsrs = [round(peaks[k + 1]["wvl_nm"] - peaks[k]["wvl_nm"], 3) for k in range(len(peaks) - 1)]
    mean_fsr = round(float(np.mean(fsrs)), 3) if fsrs else 18.0

    return {
        "n_resonances_in_cband": len(peaks),
        "resonances": peaks,
        "fsr_list_nm": fsrs,
        "mean_fsr_nm": mean_fsr,
        "center_resonance": center_pk,
        "cband_mean_stage12_pct": round(float(np.mean(md)), 2),
        "cband_max_drop_pct": round(float(np.max(dr)), 2),
        "cband_max_through_pct": round(float(np.max(th)), 2),
    }


def cache_path_for(tag: str) -> str:
    return os.path.join(CACHE_DIR, f"point_{tag}.npz")


def compute_all_states_summary(pf_info: dict):
    rf = np.load(cache_path_for("ref_fwd"))
    rb = np.load(cache_path_for("ref_bwd"))
    p_fwd = np.abs(rf["a_ref"]) ** 2
    p_bwd = np.abs(rb["a_ref"]) ** 2
    wvls_nm = np.array(rf["wvls_um"], dtype=float) * 1000.0
    order = np.argsort(wvls_nm)
    w_sorted = wvls_nm[order]
    bwd_ratio = float(np.median(p_bwd / p_fwd))

    states_out = {}
    for skey, (mzi_pi, ring_pi) in PIC_STATES.items():
        d = np.load(cache_path_for(skey))
        th_em = np.minimum(100.0, ((np.abs(d["a2_fwd"]) ** 2) / p_fwd) * 100.0)[order]
        dr_em = np.minimum(100.0, ((np.abs(d["a3_bwd"]) ** 2) / p_bwd) * 100.0)[order]
        ad_em = np.minimum(100.0, ((np.abs(d["a4_fwd"]) ** 2) / p_fwd) * 100.0)[order]
        rf_em = np.minimum(100.0, ((np.abs(d["a1_bwd"]) ** 2) / p_bwd) * 100.0)[order]
        md_em = np.minimum(100.0, ((np.abs(d["amid_fwd"]) ** 2) / p_fwd) * 100.0)[order]

        ana = analyze_pic_spectrum(w_sorted, dr_em, th_em, md_em)
        dt_ring_k = round(ring_pi * float(pf_info["dt_ring_pi_k"]), 2)
        dt_mzi_120_k = round(mzi_pi * float(pf_info["dt_mzi_pi_120um_k"]), 2)

        states_out[skey] = {
            "state_key": skey,
            "mzi_phase_over_pi": mzi_pi,
            "ring_phase_over_pi": ring_pi,
            "dn_mzi": round(float(d["dn_mzi"]), 6),
            "dn_ring": round(float(d["dn_ring"]), 6),
            "dt_mzi_120um_equiv_k": dt_mzi_120_k,
            "dt_ring_physical_k": dt_ring_k,
            "wvls_nm": [round(float(x), 3) for x in w_sorted],
            "through_pct": [round(float(x), 3) for x in th_em],
            "drop_pct": [round(float(x), 3) for x in dr_em],
            "stage12_mid_pct": [round(float(x), 3) for x in md_em],
            "add_iso_pct": [round(float(x), 4) for x in ad_em],
            "refl_pct": [round(float(x), 4) for x in rf_em],
            "analysis": ana,
            "meep_time_end_ct": round(float(d["meep_time_end"]), 1),
            "elapsed_s": round(float(d["elapsed_s"]), 1),
        }

    # Evaluate fixed-channel routing across all 5 states at Ch-A (baseline center resonance) and Ch-B (+FSR/2)
    base_ana = states_out["on_ring000"]["analysis"]
    wvl_ch_a = float(base_ana["center_resonance"]["wvl_nm"])
    swap_ana = states_out["on_ring100"]["analysis"]
    swap_pks = swap_ana["resonances"]
    ch_b_pk = min(swap_pks, key=lambda p: abs(p["wvl_nm"] - (wvl_ch_a + 0.5 * base_ana["mean_fsr_nm"])))
    wvl_ch_b = float(ch_b_pk["wvl_nm"])

    for skey, st in states_out.items():
        ws = np.array(st["wvls_nm"], dtype=float)
        drs = np.array(st["drop_pct"], dtype=float)
        ths = np.array(st["through_pct"], dtype=float)
        mds = np.array(st["stage12_mid_pct"], dtype=float)
        st["at_ch_a"] = {
            "wvl_nm": round(wvl_ch_a, 3),
            "drop_pct": round(float(np.interp(wvl_ch_a, ws, drs)), 2),
            "through_pct": round(float(np.interp(wvl_ch_a, ws, ths)), 2),
            "stage12_mid_pct": round(float(np.interp(wvl_ch_a, ws, mds)), 2),
        }
        st["at_ch_b"] = {
            "wvl_nm": round(wvl_ch_b, 3),
            "drop_pct": round(float(np.interp(wvl_ch_b, ws, drs)), 2),
            "through_pct": round(float(np.interp(wvl_ch_b, ws, ths)), 2),
            "stage12_mid_pct": round(float(np.interp(wvl_ch_b, ws, mds)), 2),
        }

    return states_out, bwd_ratio, wvl_ch_a, wvl_ch_b


def main():
    parser = argparse.ArgumentParser(description="Multi-core 3D Full-Circuit 220 nm SOI WDM Switch-Filter PIC FDTD + GDSII")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--preflight-copy", type=str, default="")
    parser.add_argument("--bench-steps", type=int, default=0)
    parser.add_argument("--subset", type=str, default="all", help="e.g. 'on_ring000,on_ring025' or 'ref_fwd,ref_bwd,on_ring050,on_ring100,off_gate'")
    parser.add_argument("--skip-finalize", action="store_true")
    parser.add_argument("--capture-wave", type=str, default="", choices=["", "drop", "swap", "gate_off"])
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
        ref_meta = build_wdm_pic_gds(os.path.join(gds_work_dir, "pic_bus_ref.gds"), straight_ref_only=True)
        pic_meta = build_wdm_pic_gds(os.path.join(gds_work_dir, "soi_wdm_switch_filter_pic.gds"), straight_ref_only=False)
    else:
        ref_meta, pic_meta = None, None
    ref_meta, pic_meta = mpi_bcast((ref_meta, pic_meta))
    mpi_barrier()

    if args.preflight_only:
        run_preflight(pic_meta, ref_meta, preflight_copy_path=args.preflight_copy or None, bench_steps=args.bench_steps)
        return

    pf_json_path = os.path.join(CACHE_DIR, "pic_preflight.json")
    if os.path.exists(pf_json_path):
        pf_info = json.loads(open(pf_json_path, "r", encoding="utf-8").read()) if mp.am_master() else {}
        pf_info = mpi_bcast(pf_info)
    else:
        pf_info = run_preflight(pic_meta, ref_meta, preflight_copy_path=args.preflight_copy or None)

    if args.capture_wave:
        if mp.am_master():
            states_out, _, wvl_ch_a, _ = compute_all_states_summary(pf_info)
            q_base = float(states_out["on_ring000"]["analysis"]["center_resonance"]["loaded_Q"])
            t_pack = (wvl_ch_a / 1000.0, q_base)
        else:
            t_pack = None
        wvl_a_um, q_base = mpi_bcast(t_pack)

        if args.capture_wave == "drop":
            dn_m, dn_r = 0.0, 0.0
            # 210 ct input MZI+S-bend transit + ~660 ct ring buildup + 210 ct backward upper Drop highway transit = 1080 ct
            t_b = round(float(np.clip(0.95 * q_base + 480.0, 1020.0, 1140.0)), 1)
            rec_fr = True
        elif args.capture_wave == "swap":
            dn_m, dn_r = 0.0, 1.0 * float(pf_info["dnsi_ring_pi"])
            t_b = 580.0
            rec_fr = True
        else:  # gate_off steady-state 3D Re(Ey) map (no frames needed -> super fast 320 ct!)
            dn_m, dn_r = 1.0 * float(pf_info["dnsi_mzi_pi"]), 0.0
            t_b = 320.0
            rec_fr = False

        ey_s, fr, tm, ep, sz = capture_full_pic_wave(
            pic_meta["gds_path"], wvl_a_um, dn_mzi=dn_m, dn_ring=dn_r, t_build=t_b, record_frames=rec_fr
        )
        if mp.am_master():
            np.savez_compressed(
                cache_path_for(f"wave_{args.capture_wave}"),
                wvl_nm=np.array(wvl_a_um * 1000.0, dtype=np.float32),
                ey=ey_s, frames=fr, times=tm, eps=ep, size=sz,
            )
            print(f"  [DONE WAVE {args.capture_wave.upper()}] wvl={wvl_a_um*1000:.2f} nm, t_build={t_b:.0f} ct", flush=True)
        return

    if not args.finalize_only:
        if args.subset == "all":
            wanted = ["ref_fwd", "ref_bwd"] + list(PIC_STATES.keys())
        else:
            wanted = [tok.strip() for tok in args.subset.split(",") if tok.strip()]

        for tok in wanted:
            if tok in ("ref_fwd", "ref_bwd"):
                r = run_straight_ref(ref_meta["gds_path"], backward=(tok == "ref_bwd"))
                if mp.am_master():
                    np.savez_compressed(cache_path_for(tok), **r)
                    ratio = float(np.median((np.abs(r["a_ref"]) ** 2) / np.maximum(r["flux_ref"], 1e-12)))
                    print(f"  [DONE MPI={mp.count_processors()}] 3D Straight {tok} ({float(r['elapsed_s']):.1f} s), |a|^2/flux={ratio:.4f}", flush=True)
            else:
                mzi_pi, ring_pi = PIC_STATES[tok]
                r = run_single_3d_pic(pic_meta["gds_path"], tok, mzi_pi=mzi_pi, ring_pi=ring_pi, pf_info=pf_info)
                if mp.am_master():
                    np.savez_compressed(cache_path_for(tok), **r)
                    print(
                        f"  [DONE MPI={mp.count_processors()}] 3D Full-PIC {tok} (mzi={mzi_pi:.2f}pi, ring={ring_pi:.2f}pi) "
                        f"t_end={float(r['meep_time_end']):.0f} ct ({float(r['elapsed_s']):.1f} s)",
                        flush=True,
                    )
            mpi_barrier()

    if args.skip_finalize:
        return

    if mp.am_master():
        states_out, bwd_ratio, wvl_ch_a, wvl_ch_b = compute_all_states_summary(pf_info)
        for skey, st in states_out.items():
            ca, cb = st["at_ch_a"], st["at_ch_b"]
            print(
                f"  SUMMARY {skey:10s} | Stage12={ca['stage12_mid_pct']:5.2f}% | "
                f"Ch-A ({ca['wvl_nm']:.2f} nm): Drop={ca['drop_pct']:5.2f}%, Through={ca['through_pct']:5.2f}% | "
                f"Ch-B ({cb['wvl_nm']:.2f} nm): Drop={cb['drop_pct']:5.2f}%, Through={cb['through_pct']:5.2f}%",
                flush=True,
            )

        w_drop = np.load(cache_path_for("wave_drop"))
        w_swap = np.load(cache_path_for("wave_swap"))
        w_off = np.load(cache_path_for("wave_gate_off"))

        canon_gds = os.path.join(GDS_DIR, "soi_wdm_switch_filter_pic.gds")
        shutil.copy2(pic_meta["gds_path"], canon_gds)
        gds_sha = hashlib.sha256(open(canon_gds, "rb").read()).hexdigest()

        s_base = states_out["on_ring000"]
        s_swap = states_out["on_ring100"]
        s_off = states_out["off_gate"]
        cp_base = s_base["analysis"]["center_resonance"]

        drop_ext_gate_db = round(10.0 * math.log10(max(s_base["at_ch_a"]["drop_pct"], 1e-4) / max(s_off["at_ch_a"]["drop_pct"], 1e-4)), 2)
        through_ext_gate_db = round(10.0 * math.log10(max(s_base["at_ch_b"]["through_pct"], 1e-4) / max(s_off["at_ch_b"]["through_pct"], 1e-4)), 2)
        ch_a_swap_contrast_db = round(10.0 * math.log10(max(s_base["at_ch_a"]["drop_pct"], 1e-4) / max(s_swap["at_ch_a"]["drop_pct"], 1e-4)), 2)

        result_json = {
            "lesson": 34,
            "slug": "soi-wdm-switch-filter-pic-gds",
            "meep_version": mp.__version__,
            "mpi_ranks_per_job": int(mp.count_processors()),
            "resolution_px_per_um": RESOLUTION,
            "nfreq": NFREQ,
            "gdsfactory_version": gf.__version__,
            "gdstk_version": gdstk.__version__,
            "backward_vs_forward_yee_ratio_res20": round(bwd_ratio, 4),
            "platform": {
                "stack": "Full-Circuit 220 nm SOI Multi-Component WDM Switch-Filter PIC (MMI-MZI Gate + S-Bend + Tunable Add-Drop Ring)",
                "w_core_um": W_WG,
                "t_si_um": T_SI,
                "n_si": N_SI,
                "n_sio2": N_SIO2,
                "dn_si_dt_per_k": DN_SI_DT,
                "mzi_arm_length_um": L_ARM,
                "mzi_std_heater_ref_um": L_HEATER_STD,
                "ring_radius_um": R_RING,
                "ring_length_x_um": L_X_RING,
                "ring_circumference_um": round(L_RT, 4),
                "ring_gap_nm": int(round(GAP_RING * 1000)),
                "min_bend_radius_um": pic_meta["min_bend_radius_um"],
                "min_bend_drc_um": 3.5,
                "min_gap_drc_nm": 130,
                "neff_3d": pf_info["neff_3d"],
                "ng_3d": pf_info["ng_3d"],
                "dneff_dnsi_3d": pf_info["dneff_dnsi_3d"],
                "fsr_theory_1550nm_nm": pf_info["fsr_theory_1550nm_nm"],
                "dt_mzi_pi_120um_k": pf_info["dt_mzi_pi_120um_k"],
                "dt_ring_pi_k": pf_info["dt_ring_pi_k"],
                "ch_a_wvl_nm": round(wvl_ch_a, 3),
                "ch_b_wvl_nm": round(wvl_ch_b, 3),
                "pic_ch_a_drop_on_pct": s_base["at_ch_a"]["drop_pct"],
                "pic_ch_a_drop_il_db": cp_base["pic_drop_il_db"],
                "pic_ch_a_through_notch_pct": cp_base["pic_through_min_pct"],
                "pic_ch_a_through_notch_ext_db": cp_base["pic_through_ext_db"],
                "pic_stage12_bus_on_pct": s_base["at_ch_a"]["stage12_mid_pct"],
                "pic_stage3_local_ring_drop_pct": cp_base["stage3_ring_drop_efficiency_pct"],
                "pic_loaded_Q": cp_base["loaded_Q"],
                "pic_fwhm_nm": cp_base["fwhm_nm"],
                "pic_mean_fsr_nm": s_base["analysis"]["mean_fsr_nm"],
                "pic_ch_b_through_on_pct": s_base["at_ch_b"]["through_pct"],
                "pic_swap_ch_a_through_pct": s_swap["at_ch_a"]["through_pct"],
                "pic_swap_ch_b_drop_pct": s_swap["at_ch_b"]["drop_pct"],
                "pic_ch_a_swap_drop_contrast_db": ch_a_swap_contrast_db,
                "pic_gate_off_ch_a_drop_pct": s_off["at_ch_a"]["drop_pct"],
                "pic_gate_off_ch_b_through_pct": s_off["at_ch_b"]["through_pct"],
                "pic_gate_drop_extinction_db": drop_ext_gate_db,
                "pic_gate_through_extinction_db": through_ext_gate_db,
            },
            "canonical_gds": {
                "path": "assets/gds/soi_wdm_switch_filter_pic.gds",
                "sha256": gds_sha,
                **{k: v for k, v in pic_meta.items() if k != "gds_path"},
            },
            "states_3d_soi": states_out,
            "finalize_runtime_s": round(time.perf_counter() - t_start, 2),
        }
        with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result_json, f, indent=2)

        # Downsample spatial 2x ONLY on the 38 time frames so fields_and_frames.npz stays under 20 MB for GitHub (<100 MB limit!)
        # while keeping full native 1228x208 resolution on the 3 steady-state Re(Ey) maps (ey_drop, ey_swap, ey_gate_off)!
        np.savez_compressed(
            os.path.join(OUT_DIR, "fields_and_frames.npz"),
            wvl_ch_a_nm=np.array(wvl_ch_a, dtype=np.float32),
            ey_drop=w_drop["ey"],
            ey_swap=w_swap["ey"],
            ey_gate_off=w_off["ey"],
            eps=w_drop["eps"],
            size=w_drop["size"],
            frames_drop=w_drop["frames"][:, ::2, ::2],
            times_drop=w_drop["times"],
            frames_swap=w_swap["frames"][:, ::2, ::2],
            times_swap=w_swap["times"],
            eps_frames=w_drop["eps"][::2, ::2],
        )
        print(
            f"ALL DONE -> saved assets/meep/34/result.json (Full-PIC Ch-A={wvl_ch_a:.2f} nm: "
            f"Drop={s_base['at_ch_a']['drop_pct']:.2f}% -> Swap Through={s_swap['at_ch_a']['through_pct']:.2f}% / "
            f"Ch-B Drop={s_swap['at_ch_b']['drop_pct']:.2f}% | Gate OFF Drop={s_off['at_ch_a']['drop_pct']:.2f}% [{drop_ext_gate_db:.1f} dB])!",
            flush=True,
        )


if __name__ == "__main__":
    main()
