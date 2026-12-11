"""Straight silicon waveguide in 2D Meep. All lengths are in micrometers."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import meep as mp
import numpy as np


def plot_pulse(frames, times, output, width):
    peak = np.max(np.abs(frames))
    fig, axes = plt.subplots(3, 1, figsize=(9.5, 6.3), sharex=True, layout="constrained")
    for ax, frame, time in zip(axes, frames, times):
        # Crop the view to make the 500 nm strip easy to see.
        image = ax.imshow(
            frame.T / peak, extent=(-6, 6, -2, 2), origin="lower",
            cmap="RdBu_r", vmin=-1, vmax=1, interpolation="nearest",
        )
        for edge in (-width / 2, width / 2):
            ax.axhline(edge, color="#374151", linestyle="--", linewidth=0.7)
        ax.set(ylim=(-0.8, 0.8), yticks=[-0.5, 0, 0.5],
               title=f"{time * 1e9 / 299792458:.0f} fs after simulation start")
    axes[1].set_ylabel("y (µm)")
    axes[-1].set_xlabel("x (µm)")
    fig.suptitle("An electric-field pulse travels along the silicon waveguide", weight="bold")
    fig.colorbar(image, ax=axes, shrink=0.81, label="Ey / shared peak |Ey|")
    fig.savefig(output, dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout-only", action="store_true")
    parser.add_argument("--resolution", type=int, default=50, help="pixels per µm")
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    if args.resolution < 1:
        parser.error("--resolution must be positive")
    args.output.mkdir(parents=True, exist_ok=True)

    wavelength = 1.55
    center_frequency = 1 / wavelength
    cell = mp.Vector3(14, 6)
    width = 0.5
    port_span = mp.Vector3(0, 3)
    source_center = mp.Vector3(-5)
    input_center, output_center = mp.Vector3(-4), mp.Vector3(5)
    mode_parity = mp.ODD_Y

    # The silicon strip runs through the cell, including its left and right PML.
    silicon = mp.Block(
        size=mp.Vector3(mp.inf, width, mp.inf),
        material=mp.Medium(index=3.48),
    )
    source = mp.EigenModeSource(
        src=mp.GaussianSource(center_frequency, fwidth=0.2 * center_frequency),
        center=source_center,
        size=port_span,
        direction=mp.X,
        eig_band=1,
        eig_parity=mode_parity,
        eig_match_freq=True,
    )
    sim = mp.Simulation(
        cell_size=cell,
        dimensions=2,
        geometry=[silicon],
        default_material=mp.Medium(index=1.44),
        boundary_layers=[mp.PML(1)],
        sources=[source],
        resolution=args.resolution,
    )

    # Register the monitors before drawing the layout so their planes are shown.
    span = 0.1 * center_frequency
    input_port = sim.add_mode_monitor(
        center_frequency, span, 11, mp.ModeRegion(center=input_center, size=port_span)
    )
    output_port = sim.add_mode_monitor(
        center_frequency, span, 11, mp.ModeRegion(center=output_center, size=port_span)
    )
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    sim.plot2D(ax=ax)
    ax.set(
        title="Straight silicon waveguide | Meep 2D layout",
        xlabel="x (µm)",
        ylabel="y (µm)",
        xticks=[-7, -5, -4, 0, 5, 7],
    )
    for label, x, label_x in (
        ("Mode source", source_center.x, -5.2),
        ("Input monitor", input_center.x, -3.55),
        ("Output monitor", output_center.x, 5),
    ):
        ax.annotate(
            label, (x, port_span.y / 2), xytext=(label_x, 1.7),
            ha="center", va="bottom", fontsize=8,
            arrowprops={"arrowstyle": "-", "color": "#3b4355", "linewidth": 0.8},
        )
    fig.savefig(args.output / "layout.png", dpi=160)
    plt.close(fig)
    if args.layout_only:
        print(f"Layout written to {args.output / 'layout.png'}")
        return

    # Collect the frequency-domain Ey field in the interior, excluding the PML.
    interior = mp.Volume(center=mp.Vector3(), size=mp.Vector3(12, 4))
    field = sim.add_dft_fields([mp.Ey], center_frequency, 0, 1, where=interior)
    snapshots = []
    snapshot_times = []

    def save_snapshot(simulation):
        ey = simulation.get_array(component=mp.Ey, vol=interior)
        snapshots.append(ey.real.copy())
        snapshot_times.append(simulation.meep_time())

    # Capture instantaneous fields during the same run as the frequency monitors.
    sim.run(
        *(mp.at_time(t, save_snapshot) for t in (44, 57, 71)),
        until_after_sources=mp.stop_when_fields_decayed(25, mp.Ey, mp.Vector3(5.5), 1e-6),
    )

    input_modes = sim.get_eigenmode_coefficients(input_port, [1], eig_parity=mode_parity)
    output_modes = sim.get_eigenmode_coefficients(output_port, [1], eig_parity=mode_parity)
    forward_in = np.abs(input_modes.alpha[0, :, 0]) ** 2
    if not np.all(np.isfinite(forward_in) & (forward_in > 0)):
        raise RuntimeError("The input monitor did not record usable forward mode power.")
    transmission = np.abs(output_modes.alpha[0, :, 0]) ** 2 / forward_in
    reflection = np.abs(input_modes.alpha[0, :, 1]) ** 2 / forward_in
    wavelengths = 1 / np.array(mp.get_flux_freqs(input_port))
    order = np.argsort(wavelengths)
    np.savetxt(
        args.output / "mode-power.csv",
        np.column_stack((wavelengths, transmission, reflection))[order],
        delimiter=",",
        header="wavelength_um,T_mode,R_mode",
        comments="",
    )

    ey_dft = sim.get_dft_array(field, mp.Ey, 0)
    ey = np.abs(ey_dft)
    peak = ey.max()
    if not np.isfinite(peak) or peak <= 0:
        raise RuntimeError("The center-frequency field map has no usable signal.")
    fig, ax = plt.subplots(figsize=(9, 3), layout="constrained")
    image = ax.imshow(ey.T / peak, extent=(-6, 6, -2, 2), origin="lower", cmap="magma")
    for edge in (-width / 2, width / 2):
        ax.axhline(edge, color="white", linestyle="--", linewidth=0.8, alpha=0.7)
    ax.set(xlabel="x (µm)", ylabel="y (µm)", title="Normalized |Ey| at 1,550 nm")
    fig.colorbar(image, ax=ax, label="|Ey| / peak |Ey|")
    fig.savefig(args.output / "field-ey.png", dpi=160)
    plt.close(fig)

    center = np.argmin(np.abs(wavelengths - wavelength))
    frames = np.stack(snapshots)
    np.savez_compressed(
        args.output / "electric-field.npz", ey=frames, ey_dft=ey_dft,
        time_um_over_c=np.array(snapshot_times), extent_um=np.array([-6, 6, -2, 2]),
    )
    plot_pulse(frames, snapshot_times, args.output / "pulse-ey.png", width)
    summary = {
        "meep_version": mp.__version__,
        "resolution_pixels_per_um": args.resolution,
        "wavelength_um": float(wavelengths[center]),
        "T_mode": float(transmission[center]),
        "R_mode": float(reflection[center]),
        "T_plus_R_mode": float(transmission[center] + reflection[center]),
        "end_time_um_over_c": sim.meep_time(),
        "snapshot_times_um_over_c": snapshot_times,
    }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Meep {mp.__version__} | resolution {args.resolution} px/µm")
    print(f"λ = {wavelengths[center]:.4f} µm | T = {transmission[center]:.8g}"
          f" | R = {reflection[center]:.8g}")
    print(f"Outputs written to {args.output.resolve()}")


if __name__ == "__main__":
    main()
