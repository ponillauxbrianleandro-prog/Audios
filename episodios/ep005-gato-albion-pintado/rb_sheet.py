"""Quick dev sheet: reference | ours in the reference pose/camera.  python rb_sheet.py [az el dist q]"""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent)); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
import refbench as RB, numpy as np, cv2
from engine.mesh import cat2 as C2
az, el, dist = (float(x) for x in sys.argv[1:4]) if len(sys.argv) > 3 else (40.0, 48.0, 125.0)
q = float(sys.argv[4]) if len(sys.argv) > 4 else 0.7
cat = C2.Cat2()
P = dict(head=(0.0, -0.08, 0.0), look=(1, 0, 0), blink=0.0, mouth=0.0, ear=(0.0, 0.0))
S = int(720 * q / 0.7)
pm, al, cm, meta = RB.render(cat, RB.ref_pose(), P, az, el, dist, S, S, ground=True, style="albion2")
im = cv2.cvtColor(RB.to8(pm), cv2.COLOR_RGB2BGR)
cv2.imwrite(str(RB.CACHE / "rb.png"), im)
ref = cv2.resize(cv2.imread(str(RB.ROOT / "refs/albion/albion_cat.jpg")), (S, S))
cv2.imwrite(str(RB.CACHE / "rb_vs.png"), np.hstack([ref, im]))
print("plates", cat.n_plates)
