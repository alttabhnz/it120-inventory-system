"""View helpers that turn numbers into SVG path data for the dashboard charts."""


def smooth_path(values, width=600, height=200, top=24, bottom=8, max_value=None):
    """Return the line path, the filled-area path and the point coordinates.

    Uses a Catmull-Rom spline converted to cubic Bézier curves, so the line
    passes through every data point with smooth bends.
    """
    n = len(values)
    if n == 0:
        return {"line": "", "area": "", "points": []}
    peak = max_value or max(values) or 1
    step = width / (n - 1) if n > 1 else 0
    usable = height - top - bottom
    pts = [(round(i * step, 2), round(top + usable - (v / peak) * usable, 2)) for i, v in enumerate(values)]
    d = f"M{pts[0][0]},{pts[0][1]}"
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        c1 = (round(c1[0], 2), round(min(c1[1], height - bottom), 2))
        c2 = (round(c2[0], 2), round(min(c2[1], height - bottom), 2))
        d += f" C{c1[0]},{c1[1]} {c2[0]},{c2[1]} {p2[0]},{p2[1]}"
    area = f"{d} L{pts[-1][0]},{height} L{pts[0][0]},{height} Z"
    return {"line": d, "area": area, "points": pts}
