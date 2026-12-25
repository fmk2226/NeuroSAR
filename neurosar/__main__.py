"""Run the shared SAR checks and budget estimates from the repository root."""

import argparse
from pathlib import Path

from neurosar.adc import SAR
from neurosar.config import DEFAULT_PARAMS, load_params
from neurosar.metrics.budget import calibration_budget, mlp_cost
from neurosar.metrics.search import probe_centers
from neurosar.reference import RCReference
from neurosar.sweep import DEFAULT_SWEEP, run_sweep


def compare(sar: SAR, ref: RCReference | None) -> None:
    """Print two counts for the full input range.

    The first counts wrong codes with VREF fully recovered at the start.
    The second counts inputs that give different codes after low and high samples.

    Args:
        sar: SAR ADC to test at every code center.
        ref: RC reference model, or None for an ideal source.
    """
    k = len(sar.weights)
    stats = probe_centers(sar, ref).stats
    source = f"RC dt={ref.bit_time(k) * 1e9:.4g} ns" if ref else "ideal"
    print(f"K={k} {source} | fresh errors={stats.fresh_errors}/{sar.levels} | "
          f"history-dependent pairs={stats.history_pairs}/{sar.levels}")


def main():
    """Run the comparison, reference sweep, or power budget from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, default=DEFAULT_PARAMS)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("compare", help="check both searches at every code center")
    check.add_argument("--tau-ns", type=float, help="unloaded R_out * C_dec in ns")
    check.add_argument("--idle-ns", type=float, help="sampling and reset time in ns")
    check.add_argument("--cdac-over-cdec", type=float, help="total CDAC / decoupling capacitance")
    sweep = commands.add_parser("sweep", help="archive a matched reference-network experiment")
    sweep.add_argument("--config", type=Path, default=DEFAULT_SWEEP)
    sweep.add_argument("--out", type=Path, required=True, help="new results directory")
    budget = commands.add_parser("budget", help="estimate break-even limits in microwatts")
    for name in ("baseline", "core", "ref", "overhead"):
        budget.add_argument(f"--{name}-uw", type=float, required=True)
    args = parser.parse_args()
    try:
        if args.command == "sweep":
            count = run_sweep(args.params, args.config, args.out)
            print(f"Saved {count} behavioral cases in {args.out}")
            return
        params = load_params(args.params)
        if args.command == "compare":
            rc_inputs = (args.tau_ns, args.idle_ns, args.cdac_over_cdec)
            refs = [None]
            if any(x is not None for x in rc_inputs):
                if None in rc_inputs:
                    parser.error("Supply --tau-ns, --idle-ns and --cdac-over-cdec together")
                refs.append(RCReference(params.fs_hz, args.idle_ns * 1e-9,
                                        args.tau_ns * 1e-9, args.cdac_over_cdec))
            for ref in refs:
                for sar in (params.binary, params.redundant):
                    compare(sar, ref)
        else:
            print("shape   parameters   MACs/sample   cal_uW   MAC_uW   pJ/MAC (break-even)")
            for shape in params.shapes:
                cost = mlp_cost(shape)
                limit = calibration_budget(
                    baseline_uw=args.baseline_uw, core_uw=args.core_uw,
                    ref_uw=args.ref_uw, overhead_uw=args.overhead_uw,
                    fs_hz=params.fs_hz, macs_per_sample=cost.macs_per_sample,
                )
                energy = "infeasible" if limit.pj_per_mac is None else f"{limit.pj_per_mac:.6g}"
                print(f"{'x'.join(map(str, shape)):<8} {cost.parameters:>6}"
                      f" {cost.macs_per_sample:>13} {limit.calibration_uw:>9.4g}"
                      f" {limit.mac_uw:>8.4g}   {energy}")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
