"""Run hedron's refresh_compile_commands with a patch for TF's rules_cc header actions.

TF (Bazel 7.7 / rules_cc 0.2.x) enables layering check, which creates one
`clang -xc++-header -fsyntax-only ... -c <header.h> -o <header.h>.processed`
action per header. hedron's generated script only recognizes source-file
extensions (.cc/.cpp/...) and asserts on these header actions. We intercept
them here and let the header itself own the (perfectly usable) compile command.

Usage (from repo root):
    BUILD_WORKSPACE_DIRECTORY=$PWD PYTHONPATH=$PWD/bazel-bin \
      <hermetic python3.12> run_refresh.py

Re-generate bazel-bin/refresh_compile_commands.py first if you changed the
targets in //:refresh_compile_commands (bazel build //:refresh_compile_commands).
"""

import os
import sys

import refresh_compile_commands as rcc

_orig_get_files = rcc._get_files

_HEADER_EXTS = ('.h', '.hh', '.hpp', '.hxx', '.ipp', '.tcc', '.inc', '.inl')


def _patched_get_files(compile_action):
    args = compile_action.arguments
    # rules_cc layering-check header action:
    #   clang -xc++-header -fsyntax-only ... -c path/to/header.h -o header.h.processed
    if ('-fsyntax-only' in args or '-xc++-header' in args) and '-c' in args:
        i = args.index('-c')
        if i + 1 < len(args):
            candidate = args[i + 1]
            if not candidate.startswith('-') and candidate.endswith(_HEADER_EXTS):
                # Attach this command to the header itself; no need to search
                # for further headers (each header has its own action under
                # layering check).
                return {candidate}, set()
    return _orig_get_files(compile_action)


rcc._get_files = _patched_get_files
# The original stashes config on the function object itself (_get_files.source_extensions etc.)
# Copy those attributes onto the wrapper so the original body can still find them.
_patched_get_files.__dict__.update(getattr(_orig_get_files, '__dict__', {}).copy())

if __name__ == '__main__':
    rcc.main()
