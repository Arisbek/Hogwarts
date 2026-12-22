from itertools import product

import pytest

from grader.marks import CIRCLE, EMPTY, SQUARE, UNRECOGNIZED
from grader.rules import ACCEPTED, BLANK, REJECTED, block_scores, decide


@pytest.mark.parametrize("size", [4, 5])
def test_every_combination(size):
    for marks in product((EMPTY, CIRCLE, SQUARE, UNRECOGNIZED), repeat=size):
        state, option, _ = decide(list(marks))
        used = sorted(m for m in marks if m != EMPTY)
        if not used:
            assert (state, option) == (BLANK, None)
        elif used == [CIRCLE]:
            assert (state, option) == (ACCEPTED, marks.index(CIRCLE))
        elif used == [CIRCLE, SQUARE]:
            assert (state, option) == (ACCEPTED, marks.index(SQUARE))
        else:
            assert (state, option) == (REJECTED, None)


def test_only_accepted_correct_answers_score():
    answers = [(ACCEPTED, "А"), (ACCEPTED, "Б"), (BLANK, None), (REJECTED, None), (ACCEPTED, "Г")]
    assert block_scores(answers, ["А", "А", "А", "А", "Г"], [0, 0, 0, 0, 1], 2) == [1, 1]
