"""Kinetic subtitles (skia) and cut whip/flash shared by the Shorts. Colours are passed in (poster palette for ep003)."""
from __future__ import annotations

import os

import cv2
import numpy as np
import skia


def _font(size, weight="Black"):
    for fam in (f"/usr/share/fonts/opentype/inter/InterDisplay-{weight}.otf", f"/usr/share/fonts/opentype/inter/Inter-{weight}.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(fam):
            return skia.Font(skia.Typeface.MakeFromFile(fam), size)
    return skia.Font(None, size)


def ease_back(x):
    c1, c3 = 1.70158, 2.70158
    x = float(np.clip(x, 0, 1))
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def subtitles(tabs, q, SUBS, STYLE, W=1080, H=1920):
    surf = skia.Surface(int(W * q), int(H * q))
    cv = surf.getCanvas()
    cv.clear(skia.ColorTRANSPARENT)
    cv.scale(q, q)
    for (t0, t1, words, y, size) in SUBS:
        if not (t0 <= tabs <= t1 + 0.25):
            continue
        if y > 1400:                                                       # end card: dark pill behind the text for legibility
            pa = float(np.clip((tabs - t0) / 0.3, 0, 1))
            pp = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(0.10, 0.03, 0.20, 0.72 * pa))
            cv.drawRoundRect(skia.Rect.MakeXYWH(70, y - 105, W - 140, 330), 60, 60, pp)
        font = _font(size)
        wh_ = []
        for w_, st in words:
            wh_.append(font.measureText(w_))
        gap = size * 0.26
        lines, cur, curw = [], [], 0
        for i, (w_, st) in enumerate(words):
            ww = wh_[i]
            if cur and curw + gap + ww > W - 150:
                lines.append((cur, curw)); cur, curw = [], 0
            cur.append(i); curw += (gap if cur[:-1] else 0) + ww
        lines.append((cur, curw))
        yy = y
        for li, (idxs, lw) in enumerate(lines):
            x = (W - lw) / 2
            for i in idxs:
                w_, st = words[i]
                tin = t0 + 0.07 * i + (0.12 * li)
                p = (tabs - tin) / 0.26
                if p < 0:
                    x += wh_[i] + gap
                    continue
                s = 0.35 + 0.65 * ease_back(p)
                out = 0.0 if tabs <= t1 else min((tabs - t1) / 0.22, 1)
                alpha = (1 - out) * min(p * 3, 1)
                dy = -out * 40
                cx, cy = x + wh_[i] / 2, yy + li * size * 1.12 + dy
                rot = np.sin(i * 1.7 + li) * 2.5 * (1 - min(p, 1))
                cv.save()
                cv.translate(cx, cy)
                cv.rotate(rot)
                cv.scale(s, s)
                col = STYLE[st]
                tp = skia.Paint(AntiAlias=True)
                glow = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(col[0], col[1], col[2], 0.55 * alpha), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 18))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, glow)
                st_p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=size * 0.16, StrokeJoin=skia.Paint.kRound_Join, Color4f=skia.Color4f(0.10, 0.02, 0.18, alpha))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, st_p)
                tp.setColor4f(skia.Color4f(col[0], col[1], col[2], alpha))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, tp)
                cv.restore()
                x += wh_[i] + gap
    a = np.array(surf.makeImageSnapshot(), copy=True).astype(np.float32) / 255.0      # premultiplied, skia N32 = BGRA on little-endian
    return a[..., [2, 1, 0, 3]]


def cut_fx(img, fidx, cuts, whip=(1.0, 0.55, 0.85)):
    """Whip + flash around the three hard cuts."""
    for cut in cuts:
        d = fidx - cut
        if -3 <= d < 4:
            k = 1.0 - abs(d + 0.5) / 3.5
            kk = int(max(1, 90 * k)) | 1
            img = cv2.blur(img, (kk, 1))
            img = img + k * 0.35 * np.array(whip, np.float32)
    return np.clip(img, 0, 1)


