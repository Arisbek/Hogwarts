import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent

BLOCKS = [
    {"id": "math1", "name": "Математика, часть 1", "short": "Мат. 1", "first": 1, "options": "АБВГ", "rows": 6},
    {"id": "math2", "name": "Математика, часть 2", "short": "Мат. 2", "first": 31, "options": "АБВГД", "rows": 8},
    {"id": "analogies", "name": "Аналогии и дополнение предложений", "short": "Аналогии", "first": 1, "options": "АБВГ", "rows": 6},
    {"id": "reading", "name": "Чтение и понимание", "short": "Чтение", "first": 1, "options": "АБВГ", "rows": 6},
    {"id": "grammar", "name": "Практическая грамматика", "short": "Грамматика", "first": 1, "options": "АБВГ", "rows": 6},
]


def section_lines(ink):
    width = ink.shape[1]
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, width // 8), np.uint8))
    rows = np.where((lines > 0).sum(axis=1) > width * 0.4)[0]
    return [int(g.mean()) for g in np.split(rows, np.where(np.diff(rows) > 10)[0] + 1)]


def printed_circles(ink):
    contours, tree = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    found = []
    for contour, node in zip(contours, tree[0]):
        if node[3] != -1 or node[2] == -1:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        hole = cv2.contourArea(contours[node[2]])
        area = cv2.contourArea(contour)
        if 22 <= w <= 42 and 24 <= h <= 42 and hole > 0.4 * area and area > 0.68 * w * h:
            found.append((x + w / 2, y + h / 2, (w + h) / 4))
    return np.array(found)


def split_by_gap(points, axis, gap):
    points = points[np.argsort(points[:, axis])]
    return np.split(points, np.where(np.diff(points[:, axis]) > gap)[0] + 1)


def measure(path):
    gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    circles = printed_circles(ink)
    rows = []
    for row in split_by_gap(circles, 1, 14):
        groups = [g for g in split_by_gap(row, 0, 90) if len(g) in (4, 5)]
        if len(groups) >= 3:
            rows.append(groups)
    if len(rows) != sum(b["rows"] for b in BLOCKS):
        sys.exit(f"Expected {sum(b['rows'] for b in BLOCKS)} answer rows, found {len(rows)}")
    first_row = rows[0][0][0, 1]
    header_bottom = max(y for y in section_lines(ink) if y < first_row)
    blocks = []
    for spec in BLOCKS:
        part, rows = rows[:spec["rows"]], rows[spec["rows"]:]
        columns = []
        for c in range(max(len(r) for r in part)):
            columns.append([[[round(float(x), 1), round(float(y), 1)] for x, y, _ in r[c]] for r in part if c < len(r)])
        if sum(map(len, columns)) != 30 or any(len(q) != len(spec["options"]) for col in columns for q in col):
            sys.exit(f"Block {spec['id']} does not have 30 complete questions")
        blocks.append({k: spec[k] for k in ("id", "name", "short", "first", "options")} | {"columns": columns})
    return {
        "page": [gray.shape[1], gray.shape[0]],
        "header_bottom": header_bottom,
        "radius": round(float(np.median(circles[:, 2])), 1),
        "blocks": blocks,
    }


if __name__ == "__main__":
    layout = measure(ROOT / "template.png")
    (ROOT / "layout.json").write_text(json.dumps(layout, ensure_ascii=False))
    total = sum(len(q) for b in layout["blocks"] for c in b["columns"] for q in c)
    print(f"{total} circles, radius {layout['radius']} px, header ends at {layout['header_bottom']} px")
