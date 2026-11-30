"""Sanitize configuration copies for documentation, and scan for leaked secrets.

Usage:
  python sanitize_config.py sanitize <src> <dst>   # write a masked copy
  python sanitize_config.py scan <dir>             # exit 1 if any secret found

Rules:
  * raw configuration never enters the ATLAS git repository;
  * only the masked output of this tool may be committed;
  * masking is conservative: it removes more rather than less.
"""
import json
import os
import re
import sys

KEYS = r"(?:api[_-]?key|apikey|token|secret|password|credential|bearer|x-bf-vk|authorization)"

PATTERNS = [
    # JSON: "apiKey": "value"  (double or single quoted keys and values)
    (re.compile(r'(["\'][\w.\-]*' + KEYS + r'[\w.\-]*["\']\s*:\s*)(["\'])(.*?)(\2)',
                re.IGNORECASE),
     lambda m: m.group(1) + m.group(2) + "<MASKED>" + m.group(4)),
    # YAML / TOML: api_key: value   or   api_key = "value"
    (re.compile(r'(?m)^(\s*[\w.\-]*' + KEYS + r'[\w.\-]*\s*[:=]\s*)([^#\n]*)',
                re.IGNORECASE),
     lambda m: m.group(1) + '<MASKED>'),
    # Env style (uppercase): "NVIDIA_API_KEY=<MASKED>" / BIFROST_*_VK=<MASKED>
    (re.compile(r'([A-Z0-9_]*(?:API_KEY|KEY|TOKEN|SECRET|PASSWORD|VK|CREDENTIAL)[A-Z0-9_]*=)([^\s",\]]+)'),
     r'\1<MASKED>'),
    # Well-known token shapes anywhere in the text
    (re.compile(r'\bsk-[A-Za-z0-9_\-]{6,}'), '<MASKED>'),
    (re.compile(r'\bnvapi-[A-Za-z0-9_\-]{6,}'), '<MASKED>'),
    (re.compile(r'(?i)Bearer\s+[A-Za-z0-9_\-\.]{8,}'), 'Bearer <MASKED>'),
]

# Values that are placeholders or variable references, not secrets.
SAFE_VALUE = r"(?:<MASKED>|\$\{[^}]*\}|your-key-here|<[^>]*>)"

LEAK_PATTERNS = [
    re.compile(r'\bsk-[A-Za-z0-9_\-]{10,}'),
    re.compile(r'\bnvapi-[A-Za-z0-9_\-]{10,}'),
    re.compile(r'(?i)Bearer\s+(?!<MASKED>)[A-Za-z0-9_\-\.]{12,}'),
    re.compile(r'["\'](?:' + KEYS + r')["\']\s*:\s*["\']' + r'(?!' + SAFE_VALUE + r'["\'])[^"\']{8,}["\']',
               re.IGNORECASE),
]

SKIP_DIRS = {".git", "node_modules", "__pycache__"}


def read_text(path: str) -> str:
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="replace")


def sanitize(text: str) -> str:
    for pattern, repl in PATTERNS:
        text = pattern.sub(repl, text)
    return text


def find_leaks(text: str):
    hits = []
    for pattern in LEAK_PATTERNS:
        for m in pattern.finditer(text):
            hits.append(m.group(0)[:40] + "...")
    return hits


def cmd_sanitize(src: str, dst: str) -> int:
    out = sanitize(read_text(src))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    leaks = find_leaks(out)
    if leaks:
        print(f"FAIL {dst}: {len(leaks)} possible secrets remain")
        for hit in leaks[:5]:
            print("   ", hit)
        return 1
    if dst.endswith(".json"):
        try:
            json.loads(out)
        except Exception as exc:  # noqa: BLE001
            print(f"WARN {dst}: JSON no longer parses after masking ({exc})")
    print(f"OK {os.path.basename(src)} -> {dst} ({len(out)} bytes, 0 secrets)")
    return 0


def cmd_scan(root: str) -> int:
    bad = 0
    checked = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) > 5_000_000:
                    continue
                text = read_text(path)
            except OSError:
                continue
            checked += 1
            leaks = find_leaks(text)
            if leaks:
                bad += 1
                print(f"LEAK {path}")
                for hit in leaks[:3]:
                    print("   ", hit)
    print(f"scanned {checked} files, {bad} with possible secrets")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)
    if sys.argv[1] == "sanitize":
        raise SystemExit(cmd_sanitize(sys.argv[2], sys.argv[3]))
    if sys.argv[1] == "scan":
        raise SystemExit(cmd_scan(sys.argv[2]))
    print(__doc__)
    raise SystemExit(2)
