import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Question:
    index: int
    block: int
    column: int
    number: int
    options: str
    centers: np.ndarray


SETTINGS = json.loads((ROOT / "settings.json").read_text())
LAYOUT = json.loads((ROOT / "layout.json").read_text())
PAGE = tuple(LAYOUT["page"])
RADIUS = LAYOUT["radius"]
BLOCKS = LAYOUT["blocks"]


def build_questions():
    questions = []
    column_id = 0
    for b, block in enumerate(BLOCKS):
        number = block["first"]
        for column in block["columns"]:
            for centers in column:
                questions.append(Question(len(questions), b, column_id, number, block["options"], np.array(centers, np.float32)))
                number += 1
            column_id += 1
    return questions


QUESTIONS = build_questions()
