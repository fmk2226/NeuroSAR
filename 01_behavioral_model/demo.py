"""Illustrative model: probe how a simplified reference network remembers a previous conversion."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BITS = 10
LEVELS = 1 << BITS


def convert(vin_lsb, droop=0.0, pulse=0.0, retention=0.94):
    """Return the unsigned SAR code and normalized reference deficit.

    pulse is an illustrative per-weight perturbation, not a device parameter.
    retention is the fraction of the deficit left after one bit interval.
    """
    if not (0 <= vin_lsb <= LEVELS and 0 <= retention <= 1
            and 0 <= droop < 1 and 0 <= pulse < 1):
        raise ValueError("Out-of-range input or reference parameters")
    code = 0
    for bit in range(BITS - 1, -1, -1):
        weight = 1 << bit
        step = pulse * weight / LEVELS
        droop = (droop + step) * retention
        trial = code | weight
        if vin_lsb >= trial * (1.0 - droop):
            code = trial
        else:
            droop += step
        if droop >= 1.0:
            raise ValueError("Illustrative reference model outside operating range")
    return code, droop


def probe():
    for case, pulse in [('ideal', 0.0), ('toy_rc', 0.005)]:
        for i in range(65):
            current = 504 + i / 8
            for previous in (64.0, 960.0):
                _, end = convert(previous, pulse=pulse)
                start = end * 0.85  # Additional recovery between samples.
                code, _ = convert(current, start, pulse)
                yield (case, previous, current, round(start, 9),
                       int(current), code, code - int(current))


def main():
    path = ROOT / '09_results' / 'demo' / 'history_probe.csv'
    path.parent.mkdir(exist_ok=True, parents=True)
    rows = list(probe())
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['model', 'previous_lsb', 'current_lsb',
                         'starting_deficit_fraction', 'ideal_code',
                         'raw_code', 'error_lsb'])
        writer.writerows(rows)
    for name in ('ideal', 'toy_rc'):
        codes = [row[5] for row in rows if row[0] == name]
        pairs = list(zip(codes[::2], codes[1::2]))
        print(name, 'history-dependent pairs:', sum(a != b for a, b in pairs),
              '/', len(pairs))
    print('Illustrative model only. CSV:', path)


if __name__ == '__main__':
    main()
