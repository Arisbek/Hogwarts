import json

import cv2
import numpy as np
import pytest

from grader.config import QUESTIONS, RADIUS, ROOT
from grader.page import BadPhoto, estimate_shift
from grader.reader import decode, read_sheet
from tools.make_samples import photograph

GOOD = sorted((ROOT / "samples" / "good").glob("*.jpg"))
BAD = sorted((ROOT / "samples" / "bad").glob("*.jpg"))


def test_layout_has_150_questions_and_630_circles():
    assert len(QUESTIONS) == 150
    assert sum(len(q.centers) for q in QUESTIONS) == 630


@pytest.mark.parametrize("shift", [(0, 0), (25, -20), (-30, 30)])
def test_print_shift_is_not_confused_with_next_option(shift):
    expected = np.concatenate([q.centers for q in QUESTIONS])
    found = expected + np.array(shift, np.float32)
    assert np.abs(estimate_shift(expected, found) - shift).max() < RADIUS * 0.8


@pytest.mark.parametrize("path", GOOD, ids=lambda p: p.stem)
def test_sample_sheet_is_read(path):
    truth = json.loads((ROOT / "samples" / "truth" / f"{path.stem}.json").read_text())["questions"]
    answers = read_sheet(decode(path.read_bytes()))["answers"]
    clear = [(t, a) for t, a in zip(truth, answers) if t["kind"] not in ("light", "faint")]
    assert all((t["state"], t["answer"]) == (a["state"], a["answer"]) for t, a in clear)


@pytest.mark.parametrize("bend", [15, 35])
def test_curled_paper(bend):
    photo = cv2.imread(str(GOOD[0]))
    truth = json.loads((ROOT / "samples" / "truth" / f"{GOOD[0].stem}.json").read_text())["questions"]
    height, width = photo.shape[:2]
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    bent = cv2.remap(photo, x + bend / 2 * np.sin(y / height * np.pi), y + bend * np.sin(x / width * np.pi), cv2.INTER_LINEAR)
    answers = read_sheet(bent)["answers"]
    assert [(a["state"], a["answer"]) for a in answers] == [(t["state"], t["answer"]) for t in truth]


@pytest.mark.parametrize("path", BAD, ids=lambda p: p.stem)
def test_bad_photo_is_never_graded(path):
    with pytest.raises(BadPhoto):
        read_sheet(decode(path.read_bytes()))


def test_blank_sheet_is_all_blank():
    answers = read_sheet(photograph(cv2.imread(str(ROOT / "template.png")), "normal", 7))["answers"]
    assert {a["state"] for a in answers} == {"blank"}


def test_other_paper_is_rejected():
    with pytest.raises(BadPhoto):
        read_sheet(photograph(np.full((3508, 2480, 3), 250, np.uint8), "normal", 7))


def test_not_an_image():
    with pytest.raises(BadPhoto):
        decode(b"hello")
