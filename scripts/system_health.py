#!/usr/bin/env python3
"""Linux system health monitor; standard library only."""
import argparse
import logging
import shutil
import subprocess
import time
from pathlib import Path

def cpu_snapshot():
    fields = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(fields), fields[3] + fields[4]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cpu", type=float, default=80)
    p.add_argument("--memory", type=float, default=80)
    p.add_argument("--disk", type=float, default=80)
    p.add_argument("--processes", type=int, default=300)
    p.add_argument("--path", default="/")
    p.add_argument("--log")
    args = p.parse_args()
    if any(not 0 <= x <= 100 for x in (args.cpu, args.memory, args.disk)) or args.processes < 0:
        p.error("thresholds must be 0–100 percent and nonnegative process count")
    handlers = [logging.StreamHandler()]
    if args.log:
        handlers.append(logging.FileHandler(args.log))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s")
    t1, i1 = cpu_snapshot()
    time.sleep(1)
    t2, i2 = cpu_snapshot()
    cpu = 100 * (1 - (i2 - i1) / max(1, t2 - t1))
    mem = {k.rstrip(":"): int(v) for k, v, *_ in
           (line.split() for line in Path("/proc/meminfo").read_text().splitlines())}
    memory = 100 * (1 - mem["MemAvailable"] / mem["MemTotal"])
    disk = shutil.disk_usage(args.path)
    disk_percent = 100 * disk.used / disk.total
    processes = subprocess.check_output(["ps", "-e", "-o", "pid="], text=True).splitlines()
    alerts = []
    for label, value, threshold, unit in (
        ("CPU", cpu, args.cpu, "%"), ("Memory", memory, args.memory, "%"),
        ("Disk " + args.path, disk_percent, args.disk, "%"),
        ("Processes", len(processes), args.processes, "")
    ):
        msg = f"{label}: {value:.1f}{unit} (threshold {threshold}{unit})"
        if value > threshold:
            alerts.append(label)
            logging.warning("ALERT: %s", msg)
        else:
            logging.info("OK: %s", msg)
    top = subprocess.check_output(
        ["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%cpu"], text=True)
    logging.info("Top processes by CPU:\n%s", "\n".join(top.splitlines()[:6]))
    return int(bool(alerts))

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        logging.error("Unable to collect metrics: %s", error)
        raise SystemExit(2)
