import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = {"scripts/check_hardcoded.py", "scripts/test_check_hardcoded.py"}
SOURCE = {".py", ".hs", ".ts", ".tsx", ".js", ".mjs"}

RESULT_NAMES = (
    r"(?:final_?equity|final_?cash|total_?return|return_?percent|benchmark_?return"
    r"|max_?drawdown|sharpe(?:_?ratio)?|win_?rate|profit|pnl|trade_?count"
    r"|total_?trades|total_?fees|open_?quantity)"
)

EVERYWHERE = [
    (
        "path that only works on one computer",
        re.compile(r"(?<![\w.])/(?:Users|home)/[A-Za-z0-9_]|\b[A-Za-z]:\\+Users\\+"),
    ),
    (
        "secret",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
            r"|\bAKIA[0-9A-Z]{16}\b"
            r"|\bgh[pousr]_[A-Za-z0-9]{36,}\b"
            r"|\bgithub_pat_[A-Za-z0-9_]{50,}\b"
            r"|\bsk-[A-Za-z0-9_-]{20,}\b"
            r"|\bAIza[A-Za-z0-9_-]{35}\b"
            r"|\bxox[abprs]-[A-Za-z0-9-]{10,}\b"
        ),
    ),
    (
        "secret",
        re.compile(
            r"(?i)(?:api_?key|api_?secret|secret_?key|access_?token|password|passwd)"
            r"[\"']?\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']"
        ),
    ),
]

IN_SOURCE = [
    (
        "result typed in instead of computed",
        re.compile(
            rf"(?i)\b{RESULT_NAMES}\b[\"']?\]?\s*(?::\s*\w+\s*)?[:=](?!=)\s*[\"'`]?"
            r"[-+]?\$?(?=[\d.,_]*[1-9])\d"
        ),
    ),
]

IN_DASHBOARD = [
    (
        "amount or percentage typed into the dashboard",
        re.compile(
            r"[-+]?\$\d[\d,]*(?:\.\d+)?"
            r"|(?<![\w.\[-])(?<!width=\")(?<!height=\")[-+]?\d+(?:\.\d+)?%"
        ),
    ),
    ("random number in the dashboard", re.compile(r"\bMath\.random\b")),
]

FORMAT_SPEC = re.compile(r"\{[A-Za-z_][\w.]*:[^{}]*\}")


def is_test(path):
    name = Path(path).name
    parts = Path(path).parts
    return parts[0] == "scripts" or "tests" in parts or "test" in parts or name.startswith("test_") or ".test." in name


def rules_for(path):
    rules = list(EVERYWHERE)
    if Path(path).suffix in SOURCE and not is_test(path):
        rules += IN_SOURCE
        if path.startswith("typescript/src/"):
            rules += IN_DASHBOARD
    return rules


def text_for(rule, path, line):
    if rule in IN_SOURCE and path.endswith(".py"):
        return FORMAT_SPEC.sub("{}", line)
    return line


def find_problems(path, contents):
    return [
        (number, problem)
        for number, line in enumerate(contents.splitlines(), start=1)
        for problem, pattern in rules_for(path)
        if pattern.search(text_for((problem, pattern), path, line))
    ]


def tracked_files():
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return [path for path in listed.stdout.split("\0") if path]


def main():
    found = 0
    for path in tracked_files():
        file = ROOT / path
        if path in SELF or not file.is_file():
            continue
        try:
            contents = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, problem in find_problems(path, contents):
            found += 1
            print(f"{path}:{number}: {problem}")
    if found:
        print(f"{found} hardcoded value(s) found")
        return 1
    print("no hardcoded results, secrets or personal paths found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
