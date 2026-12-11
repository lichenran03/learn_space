#!/usr/bin/env python3
"""Generate a clangd-usable compile_commands.json for jemalloc **without**
running autoconf/configure/make.

Why this works:
  * Everything ./configure generates for headers is deterministic template
    work: config headers (``#undef FOO`` -> ``#define FOO``) and ``@var@``
    substitutions.  We emulate a default macOS build (aarch64-apple-darwin,
    clang, all-default options).
  * The only header that genuinely requires a *build* is
    include/jemalloc/internal/private_namespace.h (it is derived from nm(1)
    output of compiled objects).  The upstream build itself compiles all
    src/*.c without it for its symbol-dump objects (C_SYM_OBJS) by passing
    -DJEMALLOC_NO_PRIVATE_NAMESPACE -- we simply do the same for clangd.

Generated files (all already listed in .gitignore):
    include/jemalloc/jemalloc_defs.h
    include/jemalloc/jemalloc_macros.h
    include/jemalloc/jemalloc_protos.h
    include/jemalloc/jemalloc_typedefs.h
    include/jemalloc/jemalloc_rename.h
    include/jemalloc/jemalloc_mangle.h
    include/jemalloc/jemalloc.h
    include/jemalloc/internal/jemalloc_internal_defs.h
    include/jemalloc/internal/jemalloc_preamble.h
    include/jemalloc/internal/public_symbols.txt
    include/jemalloc/internal/public_namespace.h
    include/jemalloc/internal/public_unnamespace.h
    compile_commands.json

Usage:
    python3 gen_compile_commands.py          # generate headers + db
    python3 gen_compile_commands.py --headers-only
    python3 gen_compile_commands.py --db-only
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys

def _detect_root():
    # 依次探测: 环境变量 > 脚本所在目录(脚本放回仓库时) > 当前目录 > ccgen 布局推导
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.environ.get("JEMALLOC_ROOT"),
        here,
        os.getcwd(),
        os.path.join(os.path.dirname(os.path.dirname(here)), "jemalloc"),
    ]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, "include", "jemalloc")):
            return os.path.abspath(c)
    sys.exit("找不到 jemalloc 源码根(需含 include/jemalloc): "
             "设置 JEMALLOC_ROOT、或从 jemalloc 仓库根目录运行")

ROOT = _detect_root()

# ---------------------------------------------------------------------------
# Version (configure reads objroot/VERSION, which is produced from
# `git describe`; we do the same).
# ---------------------------------------------------------------------------

def get_version():
    try:
        out = subprocess.run(
            ["git", "describe", "--abbrev=12"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
    except subprocess.CalledProcessError:
        out = "0.0.0-0-g000000missing_version_try_git_fetch_tags"
    # configure: tr ".g-" " " | awk '{print $N}'
    fields = [f for f in re.split(r"[.g-]+", out) if f]
    if len(fields) < 5:
        raise SystemExit("cannot parse version from %r" % out)
    return {
        "jemalloc_version": out,
        "jemalloc_version_major": fields[0],
        "jemalloc_version_minor": fields[1],
        "jemalloc_version_bugfix": fields[2],
        "jemalloc_version_nrev": fields[3],
        "jemalloc_version_gid": fields[4],
    }


# ---------------------------------------------------------------------------
# Emulated configure results: macOS (aarch64-apple-darwin), clang, defaults.
# ---------------------------------------------------------------------------

# include/jemalloc/internal/jemalloc_internal_defs.h  (config header)
INTERNAL_DEFS = {
    # Public API prefixing: on macho the default prefix is "je_".
    "JEMALLOC_PREFIX": '"je_"',
    "JEMALLOC_CPREFIX": '"JE_"',
    "JEMALLOC_OVERRIDE_VALLOC": None,          # valloc(3) exists on macOS
    "JEMALLOC_PRIVATE_NAMESPACE": '"je_"',

    "LG_VADDR": "48",                          # aarch64, per configure
    "JEMALLOC_GCC_ATOMIC_ATOMICS": None,       # clang __atomic_*
    "JEMALLOC_GCC_U8_ATOMIC_ATOMICS": None,
    "JEMALLOC_HAVE_BUILTIN_CLZ": None,
    "JEMALLOC_OS_UNFAIR_LOCK": None,           # Darwin os_unfair_lock
    "JEMALLOC_HAVE_ISSETUGID": None,
    "JEMALLOC_HAVE_PTHREAD_ATFORK": None,
    "JEMALLOC_HAVE_PTHREAD_SETNAME_NP": None,
    "JEMALLOC_HAVE_PTHREAD_GETNAME_NP": None,
    "JEMALLOC_HAVE_CLOCK_MONOTONIC": None,
    "JEMALLOC_HAVE_MACH_ABSOLUTE_TIME": None,
    "JEMALLOC_HAVE_CLOCK_REALTIME": None,
    "JEMALLOC_HAVE_CLOCK_GETTIME_NSEC_NP": None,
    "JEMALLOC_MALLOC_THREAD_CLEANUP": None,    # Darwin TSD cleanup
    "JEMALLOC_TLS": None,                      # default --enable-tls
    "JEMALLOC_TLS_MODEL": "",                   # used unconditionally in tsd headers
    "LG_HUGEPAGE": "21",                        # 2 MiB (configure default when undetectable)

    "JEMALLOC_STATS": None,                    # default --enable-stats
    "JEMALLOC_FILL": None,                     # default --enable-fill
    "JEMALLOC_CACHE_OBLIVIOUS": None,           # default enabled
    "JEMALLOC_ZONE": None,                     # Darwin zone allocator

    "LG_QUANTUM": "4",
    "LG_PAGE": "14",                           # 16 KiB pages on Apple silicon
    "MIN_LG_PAGE": "14",
    "MAX_LG_PAGE": "14",
    "LG_SIZEOF_INT": "2",
    "LG_SIZEOF_LONG": "3",
    "LG_SIZEOF_LONG_LONG": "3",
    "LG_SIZEOF_INTMAX_T": "3",

    "JEMALLOC_INTERNAL_UNREACHABLE": "__builtin_unreachable",
    "JEMALLOC_INTERNAL_FFSLL": "__builtin_ffsll",
    "JEMALLOC_INTERNAL_FFSL": "__builtin_ffsl",
    "JEMALLOC_INTERNAL_FFS": "__builtin_ffs",
    "JEMALLOC_INTERNAL_POPCOUNTL": "__builtin_popcountl",
    "JEMALLOC_INTERNAL_POPCOUNT": "__builtin_popcount",

    "JEMALLOC_HAVE_MADVISE": None,
    "JEMALLOC_PURGE_MADVISE_FREE": None,        # MADV_FREE works on Darwin
    "JEMALLOC_PURGE_MADVISE_DONTNEED": None,
    "JEMALLOC_HAVE_MPROTECT": None,
    "JEMALLOC_HAVE_POSIX_MADVISE": None,
    "JEMALLOC_HAVE_VM_MAKE_TAG": None,          # Darwin VM_MAKE_TAG
    "JEMALLOC_HAVE_MALLOC_SIZE": None,          # Darwin malloc_size

    "JEMALLOC_HAS_ALLOCA_H": None,
    "JEMALLOC_HAS_RESTRICT": None,
    "JEMALLOC_HAVE_INT128": None,

    "JEMALLOC_HAVE_PTHREAD": None,
    "JEMALLOC_HAVE_DLSYM": None,

    "JEMALLOC_EXPORT": None,                    # default --with-export
    "JEMALLOC_CONFIG_MALLOC_CONF": '""',        # default --with-malloc-conf=""
    "JEMALLOC_ENABLE_CXX": None,                # default --enable-cxx
    "JEMALLOC_HAVE_CXX_EXCEPTIONS": None,
    "JEMALLOC_INFALLIBLE_NEW": "0",
    "JEMALLOC_ZERO_REALLOC_DEFAULT_FREE": None, # default free-on-realloc-ptr-0
}

# include/jemalloc/jemalloc_defs.h  (public config header)
PUBLIC_DEFS = {
    "JEMALLOC_HAVE_ATTR": None,
    "JEMALLOC_HAVE_ATTR_ALLOC_SIZE": None,
    "JEMALLOC_HAVE_ATTR_FORMAT_ARG": None,
    "JEMALLOC_HAVE_ATTR_FORMAT_PRINTF": None,   # printf (not gnu_printf): Apple clang
                                                # warns on gnu_printf (-Wignored-attributes)
    "JEMALLOC_HAVE_ATTR_FALLTHROUGH": None,
    "JEMALLOC_HAVE_ATTR_COLD": None,
    "JEMALLOC_HAVE_ATTR_DEPRECATED": None,
    "JEMALLOC_OVERRIDE_VALLOC": None,
    "JEMALLOC_USABLE_SIZE_CONST": "const",      # macOS malloc_size(const void *)
    "JEMALLOC_USE_CXX_THROW": None,
    "JEMALLOC_CONFIG_ENV": None,                # default --enable-user-config
    "JEMALLOC_CONFIG_FILE": None,
    "JEMALLOC_INFALLIBLE_NEW": "0",
    "LG_SIZEOF_PTR": "3",
}

# Public symbols (base list + what AC_CHECK_FUNC adds on macOS: valloc,
# malloc_size; macOS has no memalign/pvalloc).
PUBLIC_SYMS_BASE = """
aligned_alloc calloc dallocx free free_sized free_aligned_sized mallctl
mallctlbymib mallctlnametomib malloc malloc_conf malloc_conf_2_conf_harder
malloc_message malloc_stats_print malloc_usable_size mallocx nallocx
posix_memalign rallocx realloc sallocx sdallocx xallocx
""".split()

JEMALLOC_PREFIX = "je_"
PRIVATE_NAMESPACE = "je_"
INSTALL_SUFFIX = ""


# ---------------------------------------------------------------------------
# Generation helpers
# ---------------------------------------------------------------------------

def write(path, text):
    abspath = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(abspath), exist_ok=True)
    with open(abspath, "w") as f:
        f.write(text)
    print("wrote %s" % path)


def gen_config_header(in_path, out_path, defines):
    """Emulate an autoconf config header: replace ``#undef X`` lines with
    either ``#define X <val>`` (if chosen) or ``/* #undef X *``."""
    with open(os.path.join(ROOT, in_path)) as f:
        text = f.read()

    def repl(m):
        sym = m.group(1)
        if sym in defines:
            val = defines[sym]
            if val is None:
                return "#define %s" % sym
            return "#define %s %s" % (sym, val)
        return "/* #undef %s */" % sym

    text = re.sub(r"^#undef (\w+).*$", repl, text, flags=re.M)
    write(out_path, text)


def gen_template_header(in_path, out_path, subs):
    """Emulate an AC_CONFIG_FILES template: substitute ``@var@``."""
    with open(os.path.join(ROOT, in_path)) as f:
        text = f.read()
    for var, val in subs.items():
        text = text.replace("@%s@" % var, val)
    if re.search(r"@[A-Za-z_0-9]+@", text):
        leftover = sorted(set(re.findall(r"@[A-Za-z_0-9]+@", text)))
        raise SystemExit("unsubstituted placeholders in %s: %s"
                         % (in_path, leftover))
    write(out_path, text)


def run_script(script, args, out_path):
    """Run one of the repo's own generation scripts, capture stdout."""
    cmd = ["sh", script] + args
    out = subprocess.run(cmd, cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout
    write(out_path, out)


# ---------------------------------------------------------------------------
# Header generation (mimics ./configure on macOS)
# ---------------------------------------------------------------------------

def generate_headers():
    ver = get_version()
    gid = ver["jemalloc_version_gid"]

    # --- config headers -----------------------------------------------------
    gen_config_header("include/jemalloc/jemalloc_defs.h.in",
                      "include/jemalloc/jemalloc_defs.h", PUBLIC_DEFS)
    gen_config_header("include/jemalloc/internal/jemalloc_internal_defs.h.in",
                      "include/jemalloc/internal/jemalloc_internal_defs.h",
                      INTERNAL_DEFS)

    # --- template headers ---------------------------------------------------
    gen_template_header(
        "include/jemalloc/jemalloc_protos.h.in",
        "include/jemalloc/jemalloc_protos.h",
        {"je_": "je_", "install_suffix": INSTALL_SUFFIX})
    gen_template_header(
        "include/jemalloc/jemalloc_macros.h.in",
        "include/jemalloc/jemalloc_macros.h", ver)
    # No @vars@, configure just materializes it.
    gen_template_header(
        "include/jemalloc/jemalloc_typedefs.h.in",
        "include/jemalloc/jemalloc_typedefs.h", {})
    gen_template_header(
        "include/jemalloc/internal/jemalloc_preamble.h.in",
        "include/jemalloc/internal/jemalloc_preamble.h",
        {"private_namespace": PRIVATE_NAMESPACE,
         "install_suffix": INSTALL_SUFFIX})

    # --- public symbol machinery (uses the repo's own scripts) -------------
    syms = PUBLIC_SYMS_BASE + ["valloc", "malloc_size", "smallocx_%s" % gid]
    public_symbols_txt = "\n".join(
        "%s:%s%s" % (n, JEMALLOC_PREFIX, n) for n in syms) + "\n"
    write("include/jemalloc/internal/public_symbols.txt", public_symbols_txt)

    run_script("include/jemalloc/jemalloc_rename.sh",
               ["include/jemalloc/internal/public_symbols.txt"],
               "include/jemalloc/jemalloc_rename.h")
    run_script("include/jemalloc/jemalloc_mangle.sh",
               ["include/jemalloc/internal/public_symbols.txt", "je_"],
               "include/jemalloc/jemalloc_mangle.h")
    run_script("include/jemalloc/internal/public_namespace.sh",
               ["include/jemalloc/internal/public_symbols.txt"],
               "include/jemalloc/internal/public_namespace.h")
    run_script("include/jemalloc/internal/public_unnamespace.sh",
               ["include/jemalloc/internal/public_symbols.txt"],
               "include/jemalloc/internal/public_unnamespace.h")

    # --- amalgamated public header (uses the repo's own script) ------------
    run_script("include/jemalloc/jemalloc.sh", ["./"],
               "include/jemalloc/jemalloc.h")


# ---------------------------------------------------------------------------
# compile_commands.json
# ---------------------------------------------------------------------------

CFLAGS = ["-std=gnu11", "-Iinclude", "-DJEMALLOC_NO_PRIVATE_NAMESPACE"]
CXXFLAGS = ["-std=c++17", "-Iinclude", "-DJEMALLOC_NO_PRIVATE_NAMESPACE"]


def entry(compiler, flags, src):
    return {
        "directory": ROOT,
        "arguments": [compiler] + flags + ["-c", os.path.join(ROOT, src)],
        "file": os.path.join(ROOT, src),
    }


def generate_db():
    entries = []
    for src in sorted(glob.glob(os.path.join(ROOT, "src", "*.c"))):
        rel = os.path.relpath(src, ROOT)
        entries.append(entry("cc", CFLAGS, rel))
    for src in sorted(glob.glob(os.path.join(ROOT, "src", "*.cpp"))):
        rel = os.path.relpath(src, ROOT)
        entries.append(entry("c++", CXXFLAGS, rel))

    out = os.path.join(ROOT, "compile_commands.json")
    with open(out, "w") as f:
        json.dump(entries, f, indent=2)
        f.write("\n")
    print("wrote compile_commands.json (%d entries)" % len(entries))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headers-only", action="store_true",
                    help="only generate the configure-emulated headers")
    ap.add_argument("--db-only", action="store_true",
                    help="only write compile_commands.json")
    args = ap.parse_args()

    if not args.db_only:
        generate_headers()
    if not args.headers_only:
        generate_db()


if __name__ == "__main__":
    sys.exit(main())
