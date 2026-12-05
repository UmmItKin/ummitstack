#!/usr/bin/env python3
"""Usage: move.py X Y [--seconds S] [--dry-run]
Glides the cursor once from where it is to X Y on Hyprland, along a curve that starts and ends slowly. No click, no repeat.
Exit 0 arrived. 1 hyprctl is missing or the cursor did not move. 2 wrong usage or X Y is off every screen.
3 stopped because the cursor was moved by someone else.
"""
import json, math, random, shutil, subprocess, sys, time

RATE = 50
SLACK = 4
FORMS = (lambda x, y: ["dispatch", "hl.dsp.cursor.move({ x = %d, y = %d })" % (x, y)],
         lambda x, y: ["dispatch", "movecursor", str(x), str(y)])


def die(code, why):
    print(why, file=sys.stderr)
    sys.exit(code)


def hypr(*args):
    r = subprocess.run(["hyprctl", *args], capture_output=True, text=True)
    return r.stdout


def position():
    try:
        x, y = hypr("cursorpos").split(",")
        return int(float(x)), int(float(y))
    except ValueError:
        die(1, "hyprctl cursorpos gave no position; is this a Hyprland session?")


def screens():
    try:
        out = []
        for m in json.loads(hypr("monitors", "-j")):
            w, h = m["width"] / m["scale"], m["height"] / m["scale"]
            if m.get("transform", 0) % 2:
                w, h = h, w
            out.append((m["x"], m["y"], m["x"] + w, m["y"] + h))
        return out
    except (ValueError, KeyError, TypeError):
        die(1, "hyprctl monitors could not be read")


def inside(p, rects):
    return any(a <= p[0] < c and b <= p[1] < d for a, b, c, d in rects)


def duration(start, end):
    return min(0.6, 0.08 + 0.09 * math.log2(math.dist(start, end) / 40 + 1))


def path(start, end, rects, steps):
    dx, dy = end[0] - start[0], end[1] - start[1]
    bend = random.choice((-1, 1)) * random.uniform(0.12, 0.27)
    c1 = (start[0] + dx * 0.3 - dy * bend, start[1] + dy * 0.3 + dx * bend)
    c2 = (start[0] + dx * 0.7 - dy * bend * 0.6, start[1] + dy * 0.7 + dx * bend * 0.6)
    points = []
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * t * (t * (t * 6 - 15) + 10)
        u = 1 - e
        p = tuple(round(u ** 3 * start[k] + 3 * u * u * e * c1[k] + 3 * u * e * e * c2[k] + e ** 3 * end[k]) for k in (0, 1))
        if inside(p, rects):
            points.append(p)
    points[-1:] = [end]
    return points


def near(a, b):
    return math.dist(a, b) <= SLACK


def main():
    a = sys.argv[1:]
    dry = "--dry-run" in a
    a = [x for x in a if x != "--dry-run"]
    seconds = None
    try:
        if "--seconds" in a:
            k = a.index("--seconds")
            seconds = float(a[k + 1])
            del a[k:k + 2]
        if len(a) != 2 or not (seconds is None or 0.1 <= seconds <= 3):
            raise ValueError
        end = (int(a[0]), int(a[1]))
    except (ValueError, IndexError):
        die(2, __doc__)
    if not shutil.which("hyprctl"):
        die(1, "hyprctl is not installed; this works on Hyprland only")
    rects = screens()
    if not inside(end, rects):
        die(2, "that point is not on any screen: %s" % ", ".join("%d,%d to %d,%d" % (x, y, w - 1, h - 1) for x, y, w, h in rects))
    start = position()
    if seconds is None:
        seconds = duration(start, end)
    points = path(start, end, rects, max(10, int(seconds * RATE)))
    if dry:
        print("would move from %d,%d to %d,%d in %.2f s, %d steps" % (*start, *end, seconds, len(points)))
        return
    form, last = None, start
    began = time.monotonic()
    for i, p in enumerate(points, 1):
        if not near(position(), last):
            die(3, "stopped: the cursor was moved by someone else")
        if form is None:
            if math.dist(p, last) <= SLACK and p != end:
                continue
            for candidate in FORMS:
                hypr(*candidate(*p))
                if position() == p:
                    form = candidate
                    break
                if not near(position(), last):
                    die(3, "stopped: the cursor was moved by someone else")
            if form is None:
                die(1, "the cursor did not move with either dispatch syntax")
        else:
            hypr(*form(*p))
        last = p
        time.sleep(max(0, began + seconds * i / len(points) - time.monotonic()))
    got = position()
    if not near(got, end):
        die(1, "the cursor ended at %d,%d, not %d,%d" % (*got, *end))
    print("moved from %d,%d to %d,%d" % (*start, *got))


if __name__ == "__main__":
    main()
