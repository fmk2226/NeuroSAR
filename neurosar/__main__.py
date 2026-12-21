"""Run the shared SAR checks and budget estimates from the repository root."""

import argparse
from pathlib import Path

from neurosar.adc import SAR
from neurosar.config import DEFAULT_PARAMS, load_params
from neurosar.fixedpoint import reconstruct
from neurosar.metrics.budget import calibration_budget, mlp_cost
from neurosar.reference import RCReference


def compare(sar: SAR, ref: RCReference | None) -> None:
    """Compare a fully recovered start with two different preceding conversions."""
    k = len(sar.weights)
    starts = [sar.convert(v, ref).next_deficit for v in (0.5, sar.levels - 0.5)]
    errors = history = 0
    for target in range(sar.levels):
        vin = target + 0.5
        fresh = sar.convert(vin, ref)
        if reconstruct(fresh.raw_bits, sar.weights) != fresh.code:
            raise RuntimeError("Raw decision reconstruction failed")
        errors += fresh.code != target
        low, high = (sar.convert(vin, ref, start).code for start in starts)
        history += low != high
    if ref is None and (errors or history):
        raise RuntimeError("Ideal-source sweep failed")
    source = f"RC dt={ref.bit_time(k) * 1e9:.4g} ns" if ref else "ideal"
    print(f"K={k} {source} | fresh errors={errors}/{sar.levels} | "
          f"history-dependent pairs={history}/{sar.levels}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, default=DEFAULT_PARAMS)
    commands = parser.add_subparsers(dest="command", required=True)
    sweep = commands.add_parser("compare", help="check both searches at every code center")
    sweep.add_argument("--tau-ns", type=float, help="unloaded R_out * C_dec in ns")
    sweep.add_argument("--idle-ns", type=float, help="sampling and reset time in ns")
    sweep.add_argument("--cdac-over-cdec", type=float, help="total CDAC / decoupling capacitance")
    budget = commands.add_parser("budget", help="estimate break-even limits in microwatts")
    for name in ("baseline", "core", "ref", "overhead"):
        budget.add_argument(f"--{name}-uw", type=float, required=True)
    args = parser.parse_args()
    try:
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
