import base64
import re

import cv2

from grader.config import BLOCKS, QUESTIONS
from grader.page import BadPhoto
from grader.reader import decode, read_sheet, step_images
from grader.rules import ACCEPTED, BLANK, REJECTED, block_scores, is_correct


def student_code(filename, used):
    stem = re.sub(r"\.[^.]+$", "", filename or "")
    code = re.sub(r"[^\w\- ]", "-", stem).strip("- ")[:30] or "Лист"
    base, number = code, 2
    while code in used:
        code = f"{base} ({number})"
        number += 1
    return code


def jpeg(image):
    data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


def images(result):
    steps = step_images(result)
    for name in steps:
        scale = 1400 / max(steps[name].shape[:2])
        steps[name] = cv2.resize(steps[name], None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return {name: jpeg(image) for name, image in steps.items()}


def grade_sheet(index, code, data):
    sheet = {"id": f"s{index}", "code": code, "ok": False, "problem": "", "answers": [], "images": {}}
    try:
        result = read_sheet(decode(data))
    except BadPhoto as error:
        sheet["problem"] = str(error)
        return sheet
    sheet.update(ok=True, answers=result["answers"], images=images(result))
    return sheet


def grade(key, photos):
    used = set()
    sheets = []
    for index, (filename, data) in enumerate(photos):
        code = student_code(filename, used)
        used.add(code)
        sheets.append(grade_sheet(index, code, data))
    return {"name": "Результаты", "key": key, "sheets": sorted(sheets, key=lambda s: s["code"])}


def color(state, answer, right):
    if state == ACCEPTED:
        return "correct" if is_correct(state, answer, right) else "wrong"
    return state


def summary(test, sheet):
    if not sheet["ok"]:
        return {"id": sheet["id"], "code": sheet["code"], "ok": False, "problem": sheet["problem"]}
    answers = sheet["answers"]
    scores = block_scores([(a["state"], a["answer"]) for a in answers], test["key"], [q.block for q in QUESTIONS], len(BLOCKS))
    states = [a["state"] for a in answers]
    return {"id": sheet["id"], "code": sheet["code"], "ok": True, "scores": scores, "total": sum(scores),
            "blank": states.count(BLANK), "rejected": states.count(REJECTED)}


def summaries(test):
    return [summary(test, s) for s in test["sheets"]]


def details(test, sheet):
    items = []
    for q, read, right in zip(QUESTIONS, sheet["answers"], test["key"]):
        items.append({"index": q.index, "number": q.number, "block": BLOCKS[q.block]["name"], "options": q.options, "right": right,
                      "state": read["state"], "answer": read["answer"], "color": color(read["state"], read["answer"], right),
                      "reason": read["reason"], "centers": read["centers"], "marks": read["marks"], "fills": read["fills"],
                      "shapes": read["shapes"]})
    return items
