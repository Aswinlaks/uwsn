#!/usr/bin/env python3
"""Categorical palette check (all pairs): OKLab colour difference (x100) for normal vision and simulated protanopia,
deuteranopia and tritanopia (Machado et al. 2009, severity 1), and WCAG contrast against the white surface.
Targets: normal dE >= 15 (hard floor); colour-blind dE >= 8 (6-8 only with secondary encoding: markers, labels);
contrast >= 3:1 for marks (below: WARN, needs direct labels or a table). Usage: palette_check.py hex1,hex2,..."""
import itertools, sys
import numpy as np

MACHADO = {
    "protan": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "deutan": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
    "tritan": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]),
}


def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def oklab(rgb):
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return M2 @ np.cbrt(M1 @ np.clip(rgb, 0, 1))


def contrast(h):
    L = float(np.array([0.2126, 0.7152, 0.0722]) @ lin(h))
    return 1.05 / (L + 0.05)


def check(hexes):
    ok = True
    print("contrast on white:", ", ".join(f"{h} {contrast(h):.2f}{' WARN' if contrast(h) < 3 else ''}" for h in hexes))
    worst = {k: (99, None) for k in ("normal", *MACHADO)}
    for a, b in itertools.combinations(hexes, 2):
        row = []
        for k in ("normal", *MACHADO):
            la, lb = (lin(a), lin(b)) if k == "normal" else (MACHADO[k] @ lin(a), MACHADO[k] @ lin(b))
            d = 100 * float(np.linalg.norm(oklab(la) - oklab(lb)))
            row.append(f"{k} {d:5.1f}"); worst[k] = min(worst[k], (d, f"{a}/{b}"))
        print(f"{a} {b}: " + "  ".join(row))
    for k, (d, pair) in worst.items():
        floor = 15 if k == "normal" else 6
        status = "FAIL" if d < floor else ("PASS" if k == "normal" or d >= 8 else "FLOOR (needs secondary encoding)")
        ok &= status != "FAIL"
        print(f"worst {k}: {d:.1f} ({pair}) {status}")
    return ok


if __name__ == "__main__":
    sys.exit(0 if check(sys.argv[1].split(",")) else 1)
