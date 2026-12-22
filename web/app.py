import base64
import io
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile as StarletteUpload

from grader.config import BLOCKS, LAYOUT, PAGE, QUESTIONS, RADIUS, ROOT
from grader.keyfile import BadKey, key_from_file, key_from_text, write_key

from . import export, grading

app = FastAPI(title="ORT Grader", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "web" / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "web" / "templates")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD = 25 * 1024 * 1024


def home_page(request, error="", typed=None, status=200):
    context = {"blocks": BLOCKS, "error": error, "typed": typed or [""] * len(BLOCKS)}
    return templates.TemplateResponse(request, "home.html", context, status_code=status)


def data_uri(data, kind):
    return f"data:{kind};base64," + base64.b64encode(data).decode()


@app.get("/")
def home(request: Request):
    return home_page(request)


@app.get("/key-template.xlsx")
def key_template():
    out = io.BytesIO()
    write_key(out, [""] * len(QUESTIONS))
    name = quote("Ключ ответов.xlsx")
    return Response(out.getvalue(), media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


@app.post("/grade")
async def grade(request: Request):
    form = await request.form()
    typed = (form.getlist("typed") + [""] * len(BLOCKS))[:len(BLOCKS)]
    key_file = form.get("key_file")
    photos = [p for p in form.getlist("photos") if isinstance(p, StarletteUpload) and p.filename]
    try:
        if isinstance(key_file, StarletteUpload) and key_file.filename:
            key = key_from_file(key_file.filename, await key_file.read())
        else:
            key = key_from_text(typed)
    except BadKey as error:
        return home_page(request, str(error), typed, 400)
    if not photos:
        return home_page(request, "Выберите хотя бы одно фото листа.", typed, 400)
    files = [(p.filename, await p.read()) for p in photos]
    if any(len(data) > MAX_UPLOAD for _, data in files):
        return home_page(request, "Файл больше 25 МБ.", typed, 400)
    test = await run_in_threadpool(grading.grade, key, files)
    sheets = [{"sheet": s, "summary": grading.summary(test, s), "items": grading.details(test, s)} for s in test["sheets"] if s["ok"]]
    context = {"rows": grading.summaries(test), "sheets": sheets, "blocks": BLOCKS, "page": PAGE, "radius": RADIUS,
               "cut": LAYOUT["header_bottom"] - 6, "xlsx": data_uri(export.to_xlsx(test), XLSX),
               "csv": data_uri(export.to_csv(test), "text/csv")}
    return templates.TemplateResponse(request, "results.html", context)
