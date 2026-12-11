"""Sweep all main-workspace TF entries in compile_commands.json with -fsyntax-only.

Collects unique MISSING header files (fatal error: 'X' file not found) so we
can build the corresponding bazel targets generating them. Other (code-level)
errors are ignored -- we only care about missing files for clangd navigation.
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

MISSING_RE = re.compile(r"fatal error: '([^']+)' file not found")

def check(entry):
    args = entry['arguments'][:]
    try:
        i = args.index('-o'); args[i+1] = '/dev/null'
    except ValueError:
        pass
    try:
        i = args.index('-MF'); args[i+1] = '/dev/null'
    except ValueError:
        pass
    args.append('-fsyntax-only')
    args.insert(1, '-Iexternal/com_google_protobuf/src')
    p = subprocess.run(args, capture_output=True, text=True)
    missing = MISSING_RE.findall(p.stderr)
    return entry['file'], missing

def main():
    d = json.load(open('compile_commands.json'))
    entries = [e for e in d if e['file'].startswith('tensorflow/')]
    print(f'checking {len(entries)} files...', file=sys.stderr, flush=True)
    missing_counter = Counter()
    with ThreadPoolExecutor(max_workers=10) as ex:
        for i, (f, missing) in enumerate(ex.map(check, entries)):
            for m in missing:
                missing_counter[m] += 1
            if (i+1) % 500 == 0:
                print(f'  {i+1}/{len(entries)} done', file=sys.stderr, flush=True)
    print(f'files with missing headers: {sum(missing_counter.values())} occurrences')
    print(f'{len(missing_counter)} unique missing headers:')
    for h, c in missing_counter.most_common():
        print(f'{c:6d}  {h}')

if __name__ == '__main__':
    main()
