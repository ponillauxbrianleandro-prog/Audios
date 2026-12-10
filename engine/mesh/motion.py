"""Choreography of the Short as a deterministic per-frame timeline: cat path, gait blend, gaze / blink / ears / mouth, camera moves.

Everything is precomputed once (`build_timeline`) so frames can be rendered independently (and resumed) by worker processes.
World: metres-ish in cm, street along +z, cat faces local +x; yaw psi turns the cat so that forward = (cos psi, 0, -sin psi).
"""
from __future__ import annotations

import numpy as np

from . import cat as CT

FPS = 30
SHOT_FRAMES = [150, 102, 240, 180]                         # round 3 (ep004): 0-5 s hero | 5-8.4 s run away (was 6 s in ep003) | 8.4-16.4 s run toward camera | 16.4-22.4 s stop and look
SHOT2_NOMINAL = 6.0                                        # shot 2 choreography is authored for 6 s; it is time-scaled to the shortened length
SHOT_START = np.cumsum([0] + SHOT_FRAMES)
N_FRAMES = int(SHOT_START[-1])


def ease(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return np.asarray(a, np.float64) * (1 - t) + np.asarray(b, np.float64) * t


def fwd(psi):
    return np.array([np.cos(psi), 0.0, -np.sin(psi)])


def keys(t, kf):
    """piecewise smooth interpolation through [(t, value), ...]"""
    ts = np.array([k[0] for k in kf]); vs = np.array([np.atleast_1d(k[1]) for k in kf], np.float64)
    i = int(np.clip(np.searchsorted(ts, t, side="right") - 1, 0, len(ts) - 2))
    f = ease((t - ts[i]) / max(ts[i + 1] - ts[i], 1e-9))
    r = vs[i] * (1 - f) + vs[i + 1] * f
    return r if r.size > 1 else float(r[0])


def blink_curve(t, times, dur=0.20):
    b = 0.0
    for t0 in times:
        x = (t - t0) / dur
        if 0 <= x <= 1:
            b = max(b, np.sin(np.pi * x) ** 1.2)
    return b


def _solve_stop_exp(freq=1.9, t_start=5.9, dur=1.6, target=0.55):
    """exponent p of the deceleration (1-ease)^p so that the trot phase after the stop is `target` (both diagonals on the ground, feet +-11.7 cm from home)."""
    n = 4000; x = (np.arange(n) + 0.5) / n; base = 1 - ease(x)
    lo, hi = 0.6, 3.0
    for _ in range(60):
        p = (lo + hi) / 2
        ph = t_start * freq + freq * dur * float((base ** p).mean())
        # total phase must end at k + target; pick k so p stays close to 1
        goal = np.round(ph - target) + target
        if ph > goal: lo = p
        else: hi = p
    return (lo + hi) / 2


STOP_EXP = _solve_stop_exp()


def pulse(t, t0, dur):
    x = (t - t0) / dur
    return float(np.sin(np.pi * x)) if 0 <= x <= 1 else 0.0


# ---------------------------------------------------------------------------- per-shot definitions
def shot_state(shot, tl, st):
    """Returns the controls for local time tl (seconds) of the shot. `st` carries cat pos/yaw between calls (integrated by the caller)."""
    c = dict(kind="idle", amp=1.0, speed_cmd=None, dpsi=0.0, turn=0.0, look_target=None, ears=(0.0, 0.0), mouth=0.0, blink_times=[], cam=None, wind=0.4, focus=None)
    return c


def build_timeline():
    frames = []
    pos = np.array([0.0, 0.0, 0.0]); psi = np.pi / 2
    gphase = 0.0                                          # gait time accumulator (seconds of cycle time)
    head_prev = np.zeros(3); look_prev = np.array([1.0, 0, 0])
    for f in range(N_FRAMES):
        shot = int(np.searchsorted(SHOT_START, f, side="right"))
        tl = (f - SHOT_START[shot - 1]) / FPS
        dur = SHOT_FRAMES[shot - 1] / FPS
        ts = SHOT2_NOMINAL / dur if shot == 2 else 1.0                   # choreography clock (keys, gaze, blinks) runs faster in the shortened shot 2
        tlw, durw = tl * ts, dur * ts
        first = f == SHOT_START[shot - 1]
        if first:                                          # (re)place the cat at the start of each shot
            if shot == 1:
                pos = np.array([40.0, 0.0, 330.0]); psi = np.radians(112)
            elif shot == 2:
                pos = np.array([-30.0, 0.0, 700.0]); psi = -np.pi / 2
            elif shot == 3:
                pos = np.array([60.0, 0.0, 2150.0]); psi = np.pi / 2
            elif shot == 4:
                pos = np.array([pos[0], 0.0, pos[2]]); psi = np.radians(112)
            gphase = 0.0
        # ---------------- gait command
        kind, amp, turn, wind, rate = "idle", 1.0, 0.0, 0.5, 1.0
        if shot == 2:
            kind = "trot"; turn = 0.5 * np.sin(tlw * 1.1)
            psi += np.radians(14) * np.cos(tlw * 0.9) * (1 / FPS) * 0.6
        elif shot == 3:
            x = np.clip((tl - 5.9) / 1.6, 0, 1)             # slow down for the stop: cadence falls, stride stays => stance feet never slip; the
            sp_f = (1.0 - ease(x)) ** STOP_EXP                # exponent is solved so the cycle halts exactly in a "both diagonals planted" pose
            kind = "trot"; amp = 1.0; rate = max(0.0, sp_f); turn = 0.4 * np.sin(tl * 0.8) * (1.0 - ease(x))
            psi += np.radians(10) * np.cos(tl * 0.7) * (1 / FPS) * 0.7
        pose_move = CT.gait_pose(gphase, "trot", amp=1.0, turn=turn) if kind == "trot" else CT.gait_pose(tl, "idle")
        pose = pose_move
        speed = pose_move["speed"] * rate if kind == "trot" else 0.0
        if kind == "trot":
            gphase += (1 / FPS) * rate
        step = fwd(psi) * speed / FPS
        pos = pos + step
        vel_local = np.array([speed, 0.0, 0.0])
        # ---------------- gaze targets
        head_w = pos + np.array([0, 44.0, 0]) + fwd(psi) * 30
        cam = camera(shot, tlw, pos, psi, durw)
        targets = gaze_target(shot, tlw, pos, psi, cam)
        d = targets - head_w
        Rinv = CT.Ry(psi).T
        dl = Rinv @ d
        hy = np.arctan2(-dl[2], dl[0]); hp = np.arctan2(dl[1], np.hypot(dl[0], dl[2]))
        hy_t = np.clip(hy, -1.25, 1.25); hp_t = np.clip(hp, -0.5, 0.6)
        # spring-damped head, eyes a bit faster
        k = 1 - np.exp(-FPS * 0.0 - 7.0 / FPS * 1.0)
        head = head_prev + (np.array([hy_t, hp_t, 0.0]) - head_prev) * k
        head_prev = head
        resid = np.array([hy_t - head[0], hp_t - head[1]])
        look = np.array([np.cos(np.clip(resid[1], -0.45, 0.45)) * np.cos(np.clip(resid[0], -0.5, 0.5)), np.sin(np.clip(resid[1], -0.45, 0.45)),
                         -np.cos(np.clip(resid[1], -0.45, 0.45)) * np.sin(np.clip(resid[0], -0.5, 0.5))])
        blink = blink_curve(tlw, BLINKS[shot])
        ears = (0.35 * pulse(tlw, *EARS[shot][0]) if EARS[shot][0] else 0.0, 0.3 * pulse(tlw, *EARS[shot][1]) if EARS[shot][1] else 0.0)
        mouth = 0.0
        if shot == 4:
            mouth = 0.85 * max(pulse(tl, 2.3, 0.7), 0.7 * pulse(tl, 3.1, 0.6))
        roll = 0.03 * np.sin(tl * 1.3)
        frames.append(dict(f=f, shot=shot, tl=tl, pos=pos.copy(), psi=psi, pose=pose, vel=vel_local, head=(float(head[0]), float(head[1]), float(roll) * 0.5), look=look,
                           blink=blink, ear=ears, mouth=mouth, cam=cam, wind=wind + 0.4 * np.sin(tl * 0.9), speed=speed,
                           key_cam=None))
    return frames


BLINKS = {1: [1.5, 3.5, 4.55], 2: [1.2, 3.8], 3: [0.9, 3.1, 6.2], 4: [0.7, 2.0, 4.1, 5.5]}
EARS = {1: [(2.5, 0.5), (2.55, 0.45)], 2: [(2.0, 0.5), None], 3: [None, (3.6, 0.5)], 4: [(1.5, 0.5), (3.2, 0.5)]}


def gaze_target(shot, tl, pos, psi, cam):
    camp = np.asarray(cam["pos"])
    ahead = pos + fwd(psi) * 400 + np.array([0, 40.0, 0])
    if shot == 1:
        aside = pos + np.array([300.0, 70.0, 200.0])
        w = ease((tl - 0.9) / 0.7)
        return lerp(aside, camp + np.array([0, -4.0, 0]), w)
    if shot == 2:
        w = max(pulse(tl, 1.3, 2.0), ease((tl - 4.3) / 0.7))
        return lerp(ahead, camp + np.array([0, -4.0, 0]), ease(w))
    if shot == 3:
        palm = pos + np.array([-420.0, 180.0, 160.0]) + fwd(psi) * 200
        w1 = pulse(tl, 1.6, 1.5); w2 = ease((tl - 4.6) / 0.8)
        tgt = lerp(ahead, palm, ease(w1))
        return lerp(tgt, camp + np.array([0, -3.0, 0]), w2)
    left = pos + np.array([260.0, 60.0, -80.0]); right = pos + np.array([-260.0, 90.0, 40.0])
    if tl < 1.2:
        return left
    if tl < 2.2:
        return lerp(left, right, ease((tl - 1.2) / 0.5))
    return lerp(right, camp + np.array([0, -3.0, 0]), ease((tl - 2.2) / 0.6))


def camera(shot, tl, pos, psi, dur):
    """dict(pos, target, fov, roll, focus)."""
    f = fwd(psi); side = np.array([-f[2], 0, f[0]]) * 0 + np.cross([0, 1, 0], f)          # side = up x forward (cat's left)
    head = pos + np.array([0, 40.0, 0]) + f * 24
    body = pos + np.array([0, 26.0, 0])
    sh = 0.35 * np.array([np.sin(tl * 5.1), np.sin(tl * 6.3 + 1), 0.0])
    if shot == 1:
        e = ease(tl / dur)
        p = pos + f * lerp(210, 128, e) + side * lerp(-70, -32, e) + np.array([0, lerp(52, 44, e), 0]) + sh
        return dict(pos=p, target=head + np.array([0, -1.0, 0]) + side * lerp(0, 4, e), fov=lerp(44, 36, e), roll=0.02 * np.sin(tl), focus=np.linalg.norm(p - head))
    if shot == 2:
        e = ease(tl / dur)
        th = np.radians(keys(tl, [(0.0, -166.0), (1.6, -152.0), (3.6, -118.0), (6.0, -64.0)]))      # rear-left -> side -> front-left 3/4 (tracking arc)
        r = lerp(205, 165, e)
        p = pos + (f * np.cos(th) - side * np.sin(th)) * r + np.array([0, lerp(46, 34, e), 0]) + sh * 2
        return dict(pos=p, target=body + f * 10 + np.array([0, 12.0, 0]), fov=48, roll=0.0, focus=np.linalg.norm(p - body))
    if shot == 3:
        e = ease(tl / dur)
        th = np.radians(lerp(8, 34, e))
        r = lerp(235, 140, e)
        p = pos + (f * np.cos(th) + side * np.sin(th)) * r + np.array([0, lerp(48, 36, e), 0]) + sh
        return dict(pos=p, target=pos + np.array([0, lerp(30, 38, e), 0]) + f * 10, fov=lerp(46, 40, e), roll=-0.03 * np.sin(tl * 0.7), focus=np.linalg.norm(p - head))
    e = ease(tl / dur)
    p = pos + f * lerp(190, 110, e) + side * lerp(-60, -25, e) + np.array([0, lerp(42, 40, e), 0]) + sh * 0.6
    return dict(pos=p, target=head + np.array([0, lerp(2.0, -2.0, e), 0]) + side * 2, fov=lerp(42, 34, e), roll=0.0, focus=np.linalg.norm(p - head))
