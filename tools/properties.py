"""Run disjoint property filters concurrently and publish results in input order."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import html
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

def run(job):
    index, name = job
    report = Path(tmp) / f"{index}.xml"
    command = ["shiki", "test", "--timeout-ms", str(args.timeout_ms), "--junit", str(report)]
    if name:
        command += ["--filter", name]
    process = subprocess.run(command, capture_output=True, text=True)
    cases = []
    if report.exists():
        cases = [case for case in ET.parse(report).iter("testcase") if case.find("skipped") is None]
    if not cases or (process.returncode and not any(failed(case) for case in cases)):
        case = ET.Element("testcase", name=name or "suite")
        ET.SubElement(case, "error").text = process.stdout + process.stderr or "No matching test"
        cases.append(case)
    return cases

def failed(case):
    return case.find("failure") is not None or case.find("error") is not None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filters", nargs="*")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout-ms", type=int, default=30000)
    parser.add_argument("--output", type=Path, default=Path("target/properties"))
    args = parser.parse_args()
    if min(args.jobs, args.timeout_ms) <= 0:
        parser.error("jobs and timeout must be positive")
    root = ET.Element("testsuite", name="akashi")
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
        for cases in pool.map(run, enumerate(args.filters or [""])):
            root.extend(cases)
    root.set("tests", str(len(root)))
    for kind in ("failure", "error"):
        root.set(kind + "s", str(len(root.findall("testcase/" + kind))))
    args.output.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(args.output / "junit.xml", encoding="utf-8", xml_declaration=True)
    with (args.output / "index.html").open("w", encoding="utf-8") as out:
        print('<meta charset="utf-8"><title>akashi</title><h1>akashi</h1>', file=out)
        for case in root:
            status = "FAIL" if failed(case) else "PASS"
            print(status, case.get("name"))
            detail = "".join(case.itertext()) + " ".join(c.get("message", "") for c in case)
            print(f'<h2>{status} {html.escape(case.get("name"))}</h2><pre>{html.escape(detail)}</pre>', file=out)
    raise SystemExit(int(any(map(failed, root))))
