"""Front-facing bust of round 6: the same recipe as the profile cat - a FAT naked body painted with volume (wide skull, full cheeks, chin pouch, chest mass, shoulders) + the blunt-lobed coat on top.
Local space = bust.py's (head centre 0,0, +x right, y down, ~600 px wide); the frame `bust.Frame` gives the tilt/offset/scale. `coat=False` gives the "body only" test."""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import Polygon

from . import body as BD, bust as B, draw2d as D

E = BD.ellipse


def _T(F, shape):
    """Transform a shapely shape with the bust frame (a similarity: stays valid)."""
    if shape.geom_type == "Polygon":
        return Polygon(F(np.array(shape.exterior.coords)))
    return Polygon(F(np.array(max(shape.geoms, key=lambda g: g.area).exterior.coords)))


def build(pose, ox=0.0, oy=0.0, s=1.0, coat=True, coat_fn=None):
    F = B.Frame(pose, ox, oy, s)
    out = []
    sec = getattr(pose, "sec", None) or {}
    jc = float(sec.get("cheek", 0.0))
    jb = float(sec.get("chest", 0.0))
    br = 1.0 + 0.012 * pose.breath

    def lobe(shape, top, bot, name, **kw):
        out.append(dict(kind="lobe", shape=_T(F, shape), top=top, bot=bot, name=name, kw=kw))

    # chest + shoulders: wide mass under the head (it breathes and jiggles)
    chest = BD.blob([E(0, 430 + jb, 470, 300 * br), E(-330, 380 + jb, 230, 200 * br), E(330, 380 + jb, 230, 200 * br)], close=40)
    lobe(chest, D.mix(D.air(0.16), D.PALE, 0.22), D.air(0.46), "chest", bulge=0.95, facets=12, seed=31, shadow=False)
    if coat_fn:
        out += coat_fn("chest", F, pose)
        out += coat_fn("chin", F, pose)
    # ears behind the head: tall, pointed, soft
    for sgn, tw in ((1, pose.ear_r), (-1, pose.ear_l)):
        er = lambda pts, tw=tw, sgn=sgn: B._twitch(pts, tw * 7.0 * sgn, (sgn * 200.0, -150.0))
        outer = er([(sgn * 100, -150), (sgn * 172, -352), (sgn * 282, -150), (sgn * 296, -50)])
        ear = BD.smooth(Polygon(outer), 4).buffer(12, 8)
        lobe(ear, D.air(0.08), D.air(0.36), f"ear_{'l' if sgn < 0 else 'r'}", bulge=1.0, facets=4, seed=40 + sgn, shadow=False)
        inner = er([(sgn * 150, -164), (sgn * 184, -292), (sgn * 244, -158)])
        out.append(dict(kind="ear_inner", pts=F(inner)))
        tuft = er([(sgn * 168, -200), (sgn * 192, -266), (sgn * 218, -196)])
        out.append(dict(kind="tuft", pts=F(tuft)))
    # head: wide skull + full cheeks + chin pouch (cheeks jiggle)
    head = BD.blob([E(0, -30, 300, 222), E(-196, 86 + jc, 166, 150 + 0.4 * abs(jc)), E(196, 86 + jc, 166, 150 + 0.4 * abs(jc)), E(0, 150 + 0.5 * jc, 206, 112)], close=40)
    lobe(head, D.air(0.08), D.air(0.30), "head", bulge=0.96, facets=16, seed=33, bounce=0.34)
    for sgn in (-1, 1):
        out.append(dict(kind="patch", pts=F([(sgn * 60, -118), (sgn * 130, -148), (sgn * 190, -110), (sgn * 120, -96)]), c=D.light_of(D.PALE, 0.2), a=0.85))
    if coat_fn:
        out += coat_fn("top", F, pose)
    pad = BD.blob([E(-50, 126, 72, 54), E(50, 126, 72, 54), E(0, 152, 70, 50)], close=14)
    lobe(pad, D.mix(D.PALE, D.air(0.14), 0.18), D.mix(D.PALE, D.air(0.42), 0.5), "muzzle", bulge=1.0, facets=5, seed=34, shadow=False)
    if coat_fn:
        out += coat_fn("cheek", F, pose)
    out.append(dict(kind="bust_face", F=F, pose=pose, s=s))
    return out


def draw_all(cv, items):
    from . import cat_side as CS
    for it in items:
        k = it["kind"]
        if k == "bust_face":
            B.draw_face(cv, it["F"], it["pose"], it["s"])
        elif k == "tuft":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.light_of(D.PALE, 0.3), D.PALE, 90, 0.95)
        elif k == "patch":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), it["c"], alpha=it["a"])
        elif k == "ear_inner":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.mix(D.air(0.02), D.PALE, 0.55), D.mix(D.air(0.05), D.ORANGE, 0.25), 90)
        else:
            CS.draw_all(cv, [it])
