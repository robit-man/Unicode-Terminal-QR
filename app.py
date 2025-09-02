#!/usr/bin/env python3
"""
qr_term.py — Self-contained terminal QR code generator.

• On first run, bootstraps a venv named ./qr_venv, installs deps, and re-runs itself inside the venv.
• By default prints a high-contrast, scannable QR using Unicode block characters (best readability).
• Use --ascii to force pure ASCII rendering.

Examples:
  python3 qr_term.py "https://example.com"
  python3 qr_term.py --ascii --error H --quiet 4 --scale 2 "WIFI:S:MySSID;T:WPA;P:mypassword;;"
  python3 qr_term.py   # will prompt for input
"""
from __future__ import annotations
import os, sys, subprocess, argparse

VENV_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qr_venv")

def venv_python_path(venv_dir: str) -> str:
    return os.path.join(venv_dir, "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")

def in_our_venv(venv_dir: str) -> bool:
    try:
        return os.path.exists(os.path.join(venv_dir, "pyvenv.cfg")) and \
               os.path.realpath(sys.prefix) == os.path.realpath(venv_dir)
    except Exception:
        return False

def ensure_venv_and_reexec():
    if in_our_venv(VENV_DIR):
        return

    if not os.path.exists(VENV_DIR):
        print(f"[setup] Creating virtual environment at: {VENV_DIR}")
        subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])

    py = venv_python_path(VENV_DIR)

    try:
        print("[setup] Upgrading pip…")
        subprocess.check_call([py, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
    except subprocess.CalledProcessError:
        print("[warn] Could not upgrade pip (continuing).")

    print("[setup] Installing required packages (qrcode)…")
    subprocess.check_call([py, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", "qrcode"])

    print("[setup] Entering venv and launching…\n")
    os.execv(py, [py, __file__, *sys.argv[1:]])

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Print a QR code directly in your terminal.")
    p.add_argument("text", nargs="?", help="Text/URL to encode (if omitted, you'll be prompted).")
    # FIX: use store_true for boolean flag
    p.add_argument("--ascii", action="store_true",
                   help="Force pure ASCII rendering (## and spaces).")
    p.add_argument("--error", choices=list("LMQH"), default="H",
                   help="Error correction level: L (7%), M (15%), Q (25%), H (30%) [default: H].")
    p.add_argument("--version", type=int, default=0,
                   help="QR version (1–40). 0 = automatic sizing [default: 0].")
    p.add_argument("--quiet", type=int, default=4,
                   help="Quiet-zone (border) width in modules [default: 4].")
    p.add_argument("--scale", type=int, default=1,
                   help="Scale factor to enlarge output (>=1).")
    p.add_argument("--invert", action="store_true",
                   help="Invert (swap black/white). Useful for light terminals.")
    return p.parse_args()

def main():
    ensure_venv_and_reexec()

    import qrcode
    from qrcode.constants import ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q, ERROR_CORRECT_H

    args = parse_args()

    data = args.text
    if not data:
        try:
            data = input("Enter the text/URL to encode as QR: ").strip()
        except KeyboardInterrupt:
            print("\nAborted.")
            sys.exit(1)
    if not data:
        print("No input provided. Exiting.")
        sys.exit(1)

    ec_map = {"L": ERROR_CORRECT_L, "M": ERROR_CORRECT_M, "Q": ERROR_CORRECT_Q, "H": ERROR_CORRECT_H}
    err = ec_map.get(args.error.upper(), ERROR_CORRECT_H)

    qr = qrcode.QRCode(
        version=None if args.version == 0 else args.version,
        error_correction=err,
        box_size=1,
        border=max(0, args.quiet),
    )
    qr.add_data(data)
    qr.make(fit=(args.version == 0))
    matrix = qr.get_matrix()

    scale = max(1, int(args.scale))
    use_ascii = bool(args.ascii)

    def pix(val: bool) -> bool:
        return not val if args.invert else val

    def disable_wrap():
        try:
            if sys.stdout.isatty():
                sys.stdout.write("\x1b[?7l")
        except Exception:
            pass

    def enable_wrap():
        try:
            if sys.stdout.isatty():
                sys.stdout.write("\x1b[?7h")
        except Exception:
            pass

    try:
        disable_wrap()

        if not use_ascii:
            block_full = "█"
            block_up   = "▀"
            block_down = "▄"
            blank      = " "

            h = len(matrix)
            w = len(matrix[0]) if h else 0

            print()
            for y in range(0, h, 2):
                top = matrix[y]
                bottom = matrix[y + 1] if (y + 1) < h else [False] * w

                line_chars = []
                for x in range(w):
                    t = pix(top[x])
                    b = pix(bottom[x])
                    if t and b:   ch = block_full
                    elif t:       ch = block_up
                    elif b:       ch = block_down
                    else:         ch = blank
                    line_chars.append(ch * scale)
                line = "".join(line_chars)
                for _ in range(scale):
                    print(line)
            print()
        else:
            dark = "##"
            light = "  "
            print()
            for row in matrix:
                scaled_row = "".join((dark if pix(cell) else light) * scale for cell in row)
                for _ in range(scale):
                    print(scaled_row)
            print()

        sys.stdout.flush()
        print("↑ Point your camera here. (Tip: enlarge with --scale or use --ascii for strict ASCII.)")

    finally:
        enable_wrap()

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print(f"[error] A setup command failed with exit code {e.returncode}.")
        print("        If you're offline, connect and re-run; otherwise, try:")
        print(f"        {sys.executable} -m venv {VENV_DIR!r} && {venv_python_path(VENV_DIR)!r} -m pip install qrcode")
        sys.exit(1)
