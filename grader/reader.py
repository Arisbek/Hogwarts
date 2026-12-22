import cv2
import numpy as np

from .config import LAYOUT, PAGE, QUESTIONS
from .marks import binarize, read_mark
from .page import BadPhoto, locate_options
from .rules import decide


def decode(data):
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise BadPhoto("Файл не открывается как фотография. Нужен JPG или PNG.")
    return image


def read_sheet(image):
    page, gray, matrix, corners, centers, share = locate_options(image)
    ink = binarize(gray)
    answers = []
    position = 0
    for q in QUESTIONS:
        points = centers[position:position + len(q.centers)]
        position += len(q.centers)
        marks = [read_mark(ink, p) for p in points]
        state, option, reason = decide([m[0] for m in marks])
        answers.append({
            "state": state,
            "answer": None if option is None else q.options[option],
            "reason": reason,
            "marks": [m[0] for m in marks],
            "fills": [round(m[1], 3) for m in marks],
            "shapes": [m[2] and {k: round(float(v), 3) for k, v in m[2].items()} for m in marks],
            "centers": [[round(float(x), 1), round(float(y), 1)] for x, y in points],
        })
    return {"answers": answers, "circles_found": share, "page": page, "ink": ink, "photo": image, "corners": corners, "matrix": matrix}


def hide_header(result):
    limit = LAYOUT["header_bottom"] - 6
    page, ink, photo = result["page"].copy(), result["ink"].copy(), result["photo"].copy()
    page[:limit] = 235
    ink[:limit] = 0
    box = np.array([[[0, 0], [PAGE[0], 0], [PAGE[0], limit], [0, limit]]], np.float32)
    area = cv2.perspectiveTransform(box, np.linalg.inv(result["matrix"]))
    cv2.fillPoly(photo, np.round(area).astype(np.int32), (235, 235, 235))
    return photo, page, ink


def step_images(result):
    photo, page, ink = hide_header(result)
    thickness = max(4, photo.shape[0] // 300)
    cv2.polylines(photo, [np.round(result["corners"]).astype(np.int32)], True, (60, 170, 20), thickness)
    for corner in result["corners"]:
        cv2.circle(photo, tuple(int(v) for v in corner), thickness * 3, (30, 60, 220), -1)
    return {"photo": photo, "page": page, "ink": 255 - ink}
