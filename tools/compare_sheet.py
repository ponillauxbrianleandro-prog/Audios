#!/usr/bin/env python3
"""Side-by-side sheet: our stills next to the Albion reference (git-ignored refs/albion/albion_cat.jpg). Read the PNG as an image.
   python tools/compare_sheet.py out.png still1.png still2.png ...  [--h 720]"""
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def main():
    a = sys.argv[1:]
    h = 720
    if "--h" in a:
        i = a.index("--h"); h = int(a[i + 1]); del a[i:i + 2]
    out, files = a[0], a[1:]
    ims = []
    ref = cv2.imread(str(ROOT / "refs" / "albion" / "albion_cat.jpg"))
    for f in [ref] + [cv2.imread(x) for x in files]:
        if f is None:
            continue
        s = h / f.shape[0]
        ims.append(cv2.resize(f, (int(f.shape[1] * s), h), interpolation=cv2.INTER_AREA))
    cv2.imwrite(out, np.hstack(ims))
    print("->", out)


if __name__ == "__main__":
    main()
