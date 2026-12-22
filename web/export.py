import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from grader.config import BLOCKS, QUESTIONS

from .grading import summaries

HEAD = ["Код ученика"] + [b["short"] for b in BLOCKS] + ["Всего", "Без ответа", "Не засчитано", "Примечание"]


def rows(test):
    for s in summaries(test):
        if s["ok"]:
            yield [s["code"], *s["scores"], s["total"], s["blank"], s["rejected"], ""]
        else:
            yield [s["code"]] + [""] * (len(HEAD) - 2) + ["Переснять: " + s["problem"]]


def to_csv(test):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(HEAD)
    writer.writerows(rows(test))
    return out.getvalue().encode("utf-8-sig")


def to_xlsx(test):
    book = Workbook()
    results = book.active
    results.title = "Результаты"
    results.append(HEAD)
    for row in rows(test):
        results.append(row)
    answers = book.create_sheet("Ответы")
    answers.append(["Раздел", "Вопрос", "Ключ"] + [s["code"] for s in summaries(test) if s["ok"]])
    finals = [s["answers"] for s in test["sheets"] if s["ok"]]
    marks = {"blank": "–", "rejected": "×"}
    fills = {"good": PatternFill("solid", fgColor="CDEBD6"), "bad": PatternFill("solid", fgColor="F6CFCB"),
             "blank": PatternFill("solid", fgColor="E3E5E8"), "rejected": PatternFill("solid", fgColor="FBDDB0")}
    for q, right in zip(QUESTIONS, test["key"]):
        answers.append([BLOCKS[q.block]["name"], q.number, right] + [f[q.index]["answer"] or marks[f[q.index]["state"]] for f in finals])
        for c, f in enumerate(finals):
            item = f[q.index]
            kind = ("good" if item["answer"] == right else "bad") if item["state"] == "accepted" else item["state"]
            answers.cell(q.index + 2, c + 4).fill = fills[kind]
    for sheet in book:
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "B2"
        for i in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(i)].width = 14
    results.column_dimensions[get_column_letter(len(HEAD))].width = 60
    answers.column_dimensions["A"].width = 38
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
