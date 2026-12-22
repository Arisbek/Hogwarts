import base64
import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from grader.config import ROOT
from grader.keyfile import BadKey, check_key, key_from_file, key_from_text
from web.app import app

SAMPLES = ROOT / "samples"


@pytest.fixture
def client():
    return TestClient(app)


def photo(path, name=None):
    return ("photos", (name or path.name, path.read_bytes(), "image/jpeg"))


def test_key_checks():
    assert key_from_text(["аб вг" * 7 + "аб"] * 5)[:4] == list("АБВГ")
    assert check_key(["A"] * 149 + ["B"])[-1] == "В"
    for broken in (["А"] * 149, ["Д"] + ["А"] * 149, [""] + ["А"] * 149):
        with pytest.raises(BadKey):
            check_key(broken)
    with pytest.raises(BadKey):
        key_from_file("key.xlsx", b"broken")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1251"])
@pytest.mark.parametrize("separator", [";", ","])
def test_csv_key(encoding, separator):
    lines = [separator.join(["Раздел", "Вопрос", "Ответ"])] + [separator.join(["Тест", str(i), "Г"]) for i in range(150)]
    assert key_from_file("key.csv", "\r\n".join(lines).encode(encoding)) == ["Г"] * 150


def test_teacher_workflow(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = {p for p in ROOT.rglob("*") if ".venv" not in p.parts and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts}
    key = ("key_file", ("key.xlsx", (SAMPLES / "answer_key.xlsx").read_bytes()))
    files = [key, photo(SAMPLES / "good" / "A-101.jpg"), photo(SAMPLES / "good" / "A-101.jpg"), photo(SAMPLES / "bad" / "blurred.jpg", "A-107.jpg")]
    page = client.post("/grade", files=files)
    assert page.status_code == 200
    assert "A-101 (2)" in page.text and "Переснять." in page.text and page.text.count('class="sheet"') == 2
    data = page.text.split('href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,')[1].split('"')[0]
    rows = list(load_workbook(io.BytesIO(base64.b64decode(data))).active.values)
    assert [r[0] for r in rows[1:]] == ["A-101", "A-101 (2)", "A-107"] and rows[1][6] == rows[2][6]
    after = {p for p in ROOT.rglob("*") if ".venv" not in p.parts and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts}
    assert after == before and not any(tmp_path.iterdir())


def test_form_errors(client):
    assert client.get("/").status_code == 200
    assert client.post("/grade", data={"typed": ["А" * 30] * 5}).status_code == 400
    assert "Выберите" in client.post("/grade", data={"typed": ["А" * 30] * 5}).text
    assert client.post("/grade", files=[photo(SAMPLES / "good" / "A-101.jpg")], data={"typed": ["А"] * 5}).status_code == 400
