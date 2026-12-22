from .marks import CIRCLE, EMPTY, SQUARE, UNRECOGNIZED

ACCEPTED = "accepted"
BLANK = "blank"
REJECTED = "rejected"


def decide(marks):
    used = [m for m in marks if m != EMPTY]
    circles = used.count(CIRCLE)
    squares = used.count(SQUARE)
    if not used:
        return BLANK, None, "Нет ответа"
    if UNRECOGNIZED in used:
        return REJECTED, None, "Отметка не похожа ни на круг, ни на квадрат"
    if circles == 1 and squares == 0:
        return ACCEPTED, marks.index(CIRCLE), ""
    if circles == 1 and squares == 1:
        return ACCEPTED, marks.index(SQUARE), "Исправление квадратом"
    if squares == 0:
        return REJECTED, None, f"Закрашено кружков: {circles}"
    if circles == 0:
        return REJECTED, None, "Квадрат без закрашенного кружка"
    return REJECTED, None, "Больше одного исправления"


def is_correct(state, answer, key):
    return state == ACCEPTED and answer == key


def block_scores(answers, key, blocks, count):
    scores = [0] * count
    for (state, answer), right, block in zip(answers, key, blocks):
        scores[block] += is_correct(state, answer, right)
    return scores
