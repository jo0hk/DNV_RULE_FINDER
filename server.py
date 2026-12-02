"""
server.py — 웹 화면(web/ 폴더)과 API를 함께 띄우는 서버

    GET  /api/health       chunk 개수, 사용 중인 LLM, 원문 PDF를 열 수 있는지
    POST /api/search       입력 문장 → 관련 발췌문 (LLM 호출 없음, 바로 응답)
    POST /api/answer       입력 문장 → 발췌문 + LLM 답변 + 계산 결과
                           (계산을 먼저 하고, 그 결과와 연결된 구조화된 표를 함께 LLM에 넘긴다)
    POST /api/calc         입력 문장 → LLM이 공식과 입력값을 고르고, 공식 엔진(formulas)이 계산한 단계별 결과만
    GET  /api/pdf/{파일}   규정 원문 PDF (출처 카드의 "Open PDF" 링크용)

실행:  uvicorn server:app --port 8000      → 브라우저에서 http://127.0.0.1:8000
"""
import threading
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import calc
import rag
import tables
from config import ALLOWED_ORIGINS, ANSWER_LIMIT_PER_DAY, BASE_DIR, DEPLOYED, DOCS_DIR
from llm import MODEL, PROVIDER

state = {}
usage = {"day": None, "answer": 0, "calc": 0}      # 오늘 LLM을 몇 번 불렀는지 (답변, 계산 따로)
usage_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    """서버가 뜰 때 DB와 임베딩 모델을 한 번만 불러온다"""
    index = rag.load_index()
    files = {chunk["meta"]["file"] for chunk in index["chunks"].values()}
    state["index"] = index
    state["files"] = {name for name in files if (DOCS_DIR / name).is_file()}   # 실제로 있는 PDF만
    yield


app = FastAPI(title="DNV Rule Finder", lifespan=lifespan)

if ALLOWED_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


class Question(BaseModel):
    question: str = Field(max_length=2000)


def to_table(t):
    """구조화된 표를 화면에 보낼 모양으로 (가로 병합 열은 하나로 합친 상태)"""
    columns, rows = tables.merged_columns(t)
    return {"title": f"Table {t['number']} {t['title']}".strip(), "ref": t["ref"], "pages": t["pages"],
            "columns": columns, "rows": rows, "notes": t["notes"]}


def to_sources(found, linked):
    """chunk들을 화면에 보낼 모양으로 바꾼다. 각 출처에 연결된 표를 붙인다"""
    sources = []
    for number, (chunk, mine) in enumerate(zip(found, linked), start=1):
        meta = chunk["meta"]
        sources.append({
            "number": number, "ref": meta["ref"], "path": meta["path"], "edition": meta["edition"],
            "page": meta["page"], "pdf_page": meta["pdf_page"], "file": meta["file"],
            "text": chunk["text"].partition("\n")[2],      # 첫 줄("ref | path")은 따로 보내므로 뗀다
            "tables": [to_table(t) for t in mine],
        })
    return sources


def clean_question(question):
    question = question.strip()
    if not question:
        raise HTTPException(400, "Please enter a sentence.")
    if rag.HANGUL_RE.search(question):
        raise HTTPException(400, rag.ENGLISH_ONLY)
    return question


def find(question):
    """입력 문장을 검사한 뒤 검색한다. 반환값: (다듬은 문장, 찾은 chunk 목록, chunk마다 연결된 표)"""
    question = clean_question(question)
    found = rag.search(state["index"], question)
    return question, found, rag.tables_for(state["index"], found)


def count_usage(kind):
    """하루 상한을 넘었으면 거절하고, 아니면 오늘 횟수를 하나 올린다 (kind: answer | calc)"""
    if not ANSWER_LIMIT_PER_DAY:
        return
    with usage_lock:
        today = date.today()
        if usage["day"] != today:
            usage.update(day=today, answer=0, calc=0)
        if usage[kind] >= ANSWER_LIMIT_PER_DAY:
            what = "written answers" if kind == "answer" else "calculations"
            raise HTTPException(429, f"The daily limit for {what} has been reached. "
                                     "The retrieved sources are still shown. Please try again tomorrow.")
        usage[kind] += 1


def llm_failed(error):
    print(f"LLM request failed: {error!r}", flush=True)
    # 공개 서버에서는 오류 내용을 밖으로 내보내지 않고 서버 로그에만 남긴다
    detail = "The LLM request failed. Please try again later." if DEPLOYED else f"The LLM request failed: {error}"
    return HTTPException(502, detail)


@app.get("/api/health")
def health():
    return {
        "chunks": len(state["index"]["ids"]),
        "llm": f"{PROVIDER} / {MODEL}" if PROVIDER else None,
        "pdf": bool(state["files"]),
    }


@app.post("/api/search")
def search(body: Question):
    _, found, linked = find(body.question)
    return {"sources": to_sources(found, linked)}


def calc_reply(out):
    """calc.solve() 결과를 화면에 보낼 모양으로"""
    reply = {"status": out["status"], "is_calculation": out.get("is_calculation", True),
             "reason": out.get("reason"), "missing": out.get("missing", []), "refused_by": out.get("by")}
    if out["status"] == "calculated":
        reply["result"] = out["result"].to_dict()
    return reply


@app.post("/api/answer")
def answer(body: Question):
    if not PROVIDER:
        raise HTTPException(503, "No LLM API key is configured in .env.")
    question, found, linked = find(body.question)
    count_usage("answer")
    # 계산을 먼저 한다. 계산 결과는 답변에 넣고 화면의 계산 패널에도 쓴다 (LLM 호출: 계산 1번 + 답변 1번)
    outcome = calc.solve(question)
    if outcome["status"] == "error":            # 계산이 실패해도 답변은 만든다
        print(f"calculation failed: {outcome['reason']}", flush=True)
        outcome = None
    try:
        text = rag.generate(question, found, linked, outcome)
    except (Exception, SystemExit) as error:    # 키 오류, 네트워크 오류, 알 수 없는 LLM_PROVIDER 등
        raise llm_failed(error)
    return {"answer": text, "sources": to_sources(found, linked), "calc": calc_reply(outcome) if outcome else None}


@app.post("/api/calc")
def calculate(body: Question):
    """LLM은 공식과 입력값만 고르고, 계산은 formulas 엔진이 한다 (calc.py)"""
    if not PROVIDER:
        raise HTTPException(503, "No LLM API key is configured in .env.")
    question = clean_question(body.question)
    count_usage("calc")
    out = calc.solve(question)
    if out["status"] == "error":
        raise llm_failed(out["reason"])
    return calc_reply(out)


@app.get("/api/pdf/{name}")
def pdf(name: str):
    # DB에 들어 있고 실제로 있는 PDF 파일 이름만 허용한다 (다른 경로의 파일을 읽지 못하게)
    if name not in state["files"]:
        raise HTTPException(404, "PDF not found.")
    return FileResponse(DOCS_DIR / name, media_type="application/pdf")


# API 경로가 아닌 나머지 주소는 web/ 폴더의 파일을 그대로 보여 준다
app.mount("/", StaticFiles(directory=BASE_DIR / "web", html=True), name="web")
