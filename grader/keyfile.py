import csv
import io

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from .config import BLOCKS, QUESTIONS

LOOKALIKE = str.maketrans({"A": "А", "B": "В"})


class BadKey(Exception):
    pass


def check_key(letters):
    letters = [str(v or "").strip().upper().translate(LOOKALIKE) for v in letters]
    if len(letters) != len(QUESTIONS):
        raise BadKey(f"В ключе должно быть {len(QUESTIONS)} ответов, найдено {len(letters)}.")
    for q, letter in zip(QUESTIONS, letters):
        if len(letter) != 1 or letter not in q.options:
            shown = letter or "пусто"
            raise BadKey(f"{BLOCKS[q.block]['name']}, вопрос {q.number}: «{shown}». Допустимы буквы {', '.join(q.options)}.")
    return letters


def key_from_text(parts):
    letters = []
    for block, text in zip(BLOCKS, parts):
        found = [c for c in text if c.isalpha()]
        if len(found) != 30:
            raise BadKey(f"{block['name']}: нужно 30 ответов, введено {len(found)}.")
        letters += found
    return check_key(letters)


def decode_csv(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251")


def key_from_file(name, data):
    try:
        if name.lower().endswith(".xlsx"):
            rows = [[c for c in row] for row in load_workbook(io.BytesIO(data), read_only=True, data_only=True).active.iter_rows(values_only=True)]
        elif name.lower().endswith(".csv"):
            text = decode_csv(data)
            rows = list(csv.reader(io.StringIO(text), delimiter=";" if ";" in text.splitlines()[0] else ","))
        else:
            raise BadKey("Нужен файл Excel (.xlsx) или CSV.")
    except BadKey:
        raise
    except Exception:
        raise BadKey("Файл ключа не читается. Проверьте, что это Excel (.xlsx) или CSV.")
    rows = [r for r in rows if any(str(c or "").strip() for c in r)]
    return check_key([r[-1] for r in rows[1:]])


def write_key(target, key):
    book = Workbook()
    sheet = book.active
    sheet.title = "Ключ"
    sheet.append(["Раздел", "Вопрос", "Ответ"])
    for q, letter in zip(QUESTIONS, key):
        sheet.append([BLOCKS[q.block]["name"], q.number, letter])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.column_dimensions["A"].width = 38
    book.save(target)
