import csv
import json
import random
from pathlib import Path

import cv2
import numpy as np

from grader.config import PAGE, QUESTIONS, RADIUS, ROOT
from grader.keyfile import write_key
from grader.marks import CIRCLE, EMPTY, SQUARE, UNRECOGNIZED
from grader.rules import decide

OUT = ROOT / "samples"
DIFFICULT = ["corrected", "blank", "two_circles", "square_alone", "two_squares", "dash", "faint", "light"]
SHEETS = [
    ("A-101", "normal", 0.90, 8),
    ("A-102", "angle", 0.75, 12),
    ("A-103", "shadow", 0.60, 16),
    ("A-104", "upside_down", 0.82, 12),
    ("A-105", "shifted_print", 0.70, 12),
    ("A-106", "normal", 0.45, 20),
]


def plan_sheet(rng, key, skill, difficult):
    special = dict(zip(rng.sample(range(150), difficult), (DIFFICULT * 10)[:difficult]))
    plan = []
    for q, right in zip(QUESTIONS, key):
        correct = q.options.index(right)
        others = [i for i in range(len(q.options)) if i != correct]
        choice = correct if rng.random() < skill else rng.choice(others)
        other = rng.choice([i for i in range(len(q.options)) if i != choice])
        third = rng.choice([i for i in range(len(q.options)) if i not in (choice, other)])
        kind = special.get(q.index, "normal")
        marks = [EMPTY] * len(q.options)
        style = ["none"] * len(q.options)
        if kind in ("normal", "light"):
            marks[choice], style[choice] = CIRCLE, "light" if kind == "light" else "circle"
        elif kind == "corrected":
            marks[other], style[other] = CIRCLE, "circle"
            marks[choice], style[choice] = SQUARE, "square"
        elif kind == "two_circles":
            for i in (choice, other):
                marks[i], style[i] = CIRCLE, "circle"
        elif kind == "square_alone":
            marks[choice], style[choice] = SQUARE, "square"
        elif kind == "two_squares":
            marks[choice], style[choice] = CIRCLE, "circle"
            for i in (other, third):
                marks[i], style[i] = SQUARE, "square"
        elif kind == "dash":
            marks[choice], style[choice] = UNRECOGNIZED, "dash"
        elif kind == "faint":
            style[choice] = "faint"
        state, option, _ = decide(marks)
        plan.append({"kind": kind, "style": style, "state": state, "answer": None if option is None else q.options[option]})
    return plan


def draw_mark(sheet, center, style, rng):
    scale = 4
    half = 40
    canvas = np.zeros((2 * half * scale,) * 2, np.uint8)
    middle = np.array([half, half]) * scale + np.array([rng.uniform(-2, 2), rng.uniform(-2, 2)]) * scale
    r = RADIUS * scale
    turn = rng.uniform(-0.12, 0.12)
    if style in ("circle", "light", "faint"):
        t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        wobble = 1 + 0.04 * np.sin(2 * t + rng.uniform(0, 6)) + 0.025 * np.sin(5 * t + rng.uniform(0, 6))
        shape = np.stack([np.cos(t), np.sin(t)], 1) * (r * rng.uniform(0.98, 1.1) * wobble)[:, None]
    else:
        w, h = (rng.uniform(1.08, 1.2), rng.uniform(1.08, 1.2)) if style == "square" else (1.35, 0.72)
        shape = np.array([[-w, -h], [w, -h], [w, h], [-w, h]]) * r + np.array([[rng.uniform(-3, 3) for _ in range(2)] for _ in range(4)])
    rotate = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    cv2.fillPoly(canvas, [np.round(shape @ rotate.T + middle).astype(np.int32)], 255)
    alpha = cv2.resize(canvas, (2 * half,) * 2, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    noise = np.random.default_rng(rng.randrange(10**9)).normal(0, 1, alpha.shape).astype(np.float32)
    grain = 1 + 0.1 * cv2.GaussianBlur(noise, (3, 3), 0)
    darkness = {"faint": 0.04, "light": 0.45}.get(style, rng.uniform(0.78, 0.92))
    alpha = np.clip(alpha * darkness * grain, 0, 1)[..., None]
    x, y = np.round(center).astype(int)
    area = sheet[y - half:y + half, x - half:x + half]
    area[:] = np.clip(area * (1 - alpha) + np.array([70, 45, 40], np.float32) * alpha, 0, 255)


def draw_sheet(plan, rng):
    sheet = cv2.imread(str(ROOT / "template.png"))
    for q, item in zip(QUESTIONS, plan):
        for center, style in zip(q.centers, item["style"]):
            if style != "none":
                draw_mark(sheet, center, style, rng)
    return sheet


def photograph(sheet, condition, seed):
    rng = np.random.default_rng(seed)
    width, height = 3000, 4000
    corners = np.array([[290, 260], [2720, 290], [2740, 3720], [260, 3700]], np.float32) + rng.uniform(-35, 35, (4, 2)).astype(np.float32)
    if condition == "angle":
        corners = np.array([[520, 420], [2440, 360], [2790, 3560], [230, 3690]], np.float32)
    if condition == "steep":
        corners = np.array([[900, 900], [2100, 900], [2850, 3500], [150, 3500]], np.float32)
    if condition == "cropped":
        corners += np.array([0, 620], np.float32)
    if condition == "upside_down":
        corners = np.roll(corners, 2, axis=0)
    if condition == "shifted_print":
        sheet = cv2.warpAffine(sheet, np.float32([[1, 0.003, 22], [-0.003, 1, -18]]), PAGE, borderValue=(250, 250, 250))
    grain = cv2.resize(rng.normal(0, 9, (height // 8, width // 60, 1)).astype(np.float32), (width, height))
    desk = np.clip(np.array([62, 84, 112], np.float32) + grain[..., None], 0, 255)
    source = np.array([[0, 0], [PAGE[0], 0], [PAGE[0], PAGE[1]], [0, PAGE[1]]], np.float32)
    matrix = cv2.getPerspectiveTransform(source, corners)
    warped = cv2.warpPerspective(sheet, matrix, (width, height), flags=cv2.INTER_AREA).astype(np.float32)
    mask = cv2.warpPerspective(np.ones(sheet.shape[:2], np.float32), matrix, (width, height))[..., None]
    photo = desk * (1 - mask) + warped * np.array([0.90, 0.94, 0.96], np.float32) * mask
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    light = 1.0 - 0.18 * x / width - 0.12 * y / height
    if condition == "shadow":
        edge = 1 / (1 + np.exp(-(x + 0.5 * y - 2500) / 70))
        light *= 1 - 0.48 * edge
    photo *= light[..., None]
    if condition == "glare":
        spot = np.exp(-(((x - 1900) / 520) ** 2 + ((y - 2300) / 420) ** 2) ** 2)
        photo += 330 * spot[..., None]
    if condition == "blurred":
        kernel = np.zeros((41, 41), np.float32)
        cv2.line(kernel, (3, 12), (37, 28), 1, 2)
        photo = cv2.filter2D(photo, -1, kernel / kernel.sum())
    photo = cv2.GaussianBlur(photo, (0, 0), 1.1)
    photo += rng.normal(0, 3.5, photo.shape).astype(np.float32)
    photo = np.clip(photo, 0, 255).astype(np.uint8)
    return cv2.resize(photo, (720, 960), interpolation=cv2.INTER_AREA) if condition == "small" else photo


def save(path, photo):
    cv2.imwrite(str(path), photo, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main():
    for folder in ("good", "bad", "truth"):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026)
    key = [rng.choice(q.options) for q in QUESTIONS]
    write_key(OUT / "answer_key.xlsx", key)
    for number, (code, condition, skill, difficult) in enumerate(SHEETS):
        plan = plan_sheet(rng, key, skill, difficult)
        sheet = draw_sheet(plan, rng)
        save(OUT / "good" / f"{code}.jpg", photograph(sheet, condition, number))
        (OUT / "truth" / f"{code}.json").write_text(json.dumps({"condition": condition, "questions": plan}, ensure_ascii=False))
        with open(OUT / "truth" / f"{code}.csv", "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["block", "question", "type", "state", "answer"])
            writer.writerows([q.block + 1, q.number, p["kind"], p["state"], p["answer"] or ""] for q, p in zip(QUESTIONS, plan))
        if number == 0:
            for condition in ("blurred", "cropped", "glare", "steep", "small"):
                save(OUT / "bad" / f"{condition}.jpg", photograph(sheet, condition, 50))
    print(f"{len(SHEETS)} sheets and 5 bad photos saved in {OUT}")


if __name__ == "__main__":
    main()
