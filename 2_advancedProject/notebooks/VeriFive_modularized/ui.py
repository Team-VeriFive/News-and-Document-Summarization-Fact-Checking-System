import os, queue, re, threading, time, traceback, uuid
from pathlib import Path
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from pydantic import BaseModel
from pyngrok import ngrok
from google.colab import userdata
from rag import CITATION, CITATION_BLOCK
from evaluation import EvalLog

# CELL 24. UI 구현부
# ──────────────── 요청 모델·설정 ────────────────
class AskInput(BaseModel):
    question: str
    compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성
    compare_db: bool = False   # 최신 수집 없이 DB 기사만으로 답한 RAG도 생성

ASK_CONFIG = {"related_top_k": 4, "related_min_score": 0.2}   # CELL 16와 같은 값
SNIPPET_CHARS = 220              # 결과창에 보여 줄 참조 구절 길이
MAX_QUESTION_CHARS = 2000        # 질문 최대 길이

HTML = r"""
<html lang="ko">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>VeriFive - 근거 기반 경제 뉴스 챗봇</title>
        <style>
            :root {
                --bg: #eff7f3;
                --panel: #f7fbf9;
                --ink: #103a2d;
                --muted: #718079;
                --green: #006b4f;
                --line: #d5e5dd;
                --mint: #d9efe5
            }

            * { box-sizing: border-box }

            body {
                margin: 0;
                background: var(--bg);
                color: var(--ink);
                font: 14px/1.7 Arial,'Noto Sans KR','Malgun Gothic',sans-serif
            }

            button, input, select, textarea { font: inherit; color: inherit }
            button { cursor: pointer }
            button:disabled { cursor: wait; opacity: .6 }

            button, select, input[type="text"] {
                border: 1px solid var(--line);
                border-radius: 6px;
                background: var(--panel);
                padding: 9px 13px
            }

            button.primary {
                background: var(--green);
                border-color: var(--green);
                color: white;
                font-weight: 700
            }

            header {
                height: 74px;
                background: var(--panel);
                border-bottom: 1px solid var(--line);
                display: flex; align-items: center; justify-content: space-between;
                padding: 0 30px
            }

            .brand { display: flex; gap: 10px; align-items: center }
            .logo {
                background: #092e21; color: white;
                font: 700 27px Georgia,serif;
                width: 37px; height: 37px; border-radius: 8px;
                display: grid; place-items: center
            }

            .brand strong { display: block; font-size: 19px; line-height: 1.2 }
            .brand small { color: var(--muted); font-size: 11px }

            .shell { display: flex; min-height: calc(100vh - 118px) }

            aside {
                width: 230px; flex-shrink: 0;
                background: var(--panel); border-right: 1px solid var(--line);
                padding: 25px 16px; display: flex; flex-direction: column;
                justify-content: space-between
            }

            .nav { display: grid; gap: 7px }
            .nav button {
                width: 100%; display: flex; align-items: center; gap: 10px;
                border: 0; background: none; text-align: left;
                color: #65746d; padding: 12px; border-radius: 6px;
            }
            .nav button.active { background: var(--mint); color: var(--ink); font-weight: 700 }
            .nav .count { margin-left: auto }

            main {
                width: min(1100px, 100%);
                padding: 46px 58px 65px;
                margin: 0 auto;
                display: flex;
                flex-direction: column;
                justify-content: center;
                min-height: calc(100vh - 74px);
            }
            .pre { white-space: pre-wrap }

            .page { display: none; width: 100%; }
            .page.active { display: block; }

            .hero h1 {
                font: 38px/1.35 Georgia,'Noto Serif KR','Batang',serif;
                margin: 11px 0 15px; letter-spacing: -1.5px; font-weight: 500
            }

            .hero p { color: var(--muted); margin: 0 0 29px; font-size: 13px }

            .question-panel {
                padding: 18px 0 20px;
                border-top: 1px solid var(--line);
                border-bottom: 1px solid var(--line)
            }

            textarea, input[type="text"] {
                display: block; width: 100%;
                padding: 13px; border: 1px solid #7d8d85; border-radius: 6px;
                background: var(--panel); margin-top: 8px
            }
            textarea { min-height: 125px; resize: vertical; }

            .under { display: flex; justify-content: flex-end; align-items: center; margin: 7px 0 20px }
            .under span { color: var(--muted); font-size: 11px }

            .submit-row { display: flex; justify-content: space-between; align-items: center; margin-top: 10px }
            .check { display: flex; gap: 8px; align-items: center }

            .guide-box {
                background: var(--panel);
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 20px;
            }
            .guide-box h3 { margin-top: 0; color: var(--green); }
            code { background: #e2ede8; padding: 2px 6px; border-radius: 4px; font-size: 13px; }

            dialog {
                width: min(850px, calc(100% - 30px));
                background: var(--panel);
                border: 1px solid var(--line);
                border-radius: 12px;
                padding: 26px;
                color: var(--ink);
                box-shadow: 0 20px 90px #103a2d30;
            }
            dialog::backdrop { background: #09291f66 }

            .metrics { display: grid; grid-template-columns: repeat(4,1fr); border-block:1px solid var(--line); margin: 22px 0 }
            .metric { padding: 13px; border-right: 1px solid var(--line) }
            .metric:last-child { border: 0 }
            .metric span { display: block; font-size: 11px; color: var(--muted) }
            .metric strong { font-size: 18px }
            .answer-grid { display: grid; grid-template-columns: 1fr; gap: 26px }

            .spinner {
                display: inline-block; width: 15px; height: 15px;
                border: 2px solid var(--line); border-top-color: var(--green);
                border-radius: 50%; animation: spin .7s linear infinite;
                vertical-align: middle; margin-right: 8px
            }
            @keyframes spin { to { transform: rotate(360deg) } }

            .progress-box { margin-top: 22px }
            .progress-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 8px }
            .progress-head strong { font-size: 22px; color: var(--green) }
            .progress-track { height: 12px; background: var(--mint); border-radius: 999px; overflow: hidden }
            .progress-fill { height: 100%; width: 0; background: var(--green); border-radius: 999px; transition: width .5s ease }
            .progress-fill.error { background: #b3261e }

            .toast {
                position: fixed; right: 24px; bottom: 24px; z-index: 1000;
                background: var(--green); color: #fff; padding: 14px 20px; border-radius: 8px;
                box-shadow: 0 8px 30px #103a2d40; font-weight: 700;
                opacity: 0; transform: translateY(12px); transition: .3s; pointer-events: none
            }
            .toast.show { opacity: 1; transform: none }
            .toast.error { background: #b3261e }

            [hidden] { display: none !important }
            .dlg-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px }
            .dlg-head h2 { margin: 0 }
            .state-box { text-align: center; padding: 40px 0 }
            .state-box.err { color: #b3261e; font-weight: 700; background: #fdecea; border-radius: 8px; padding: 18px }
            .answer-box { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 16px 18px }
            .ans-line { margin: 0 0 10px }
            .ans-line:last-child { margin-bottom: 0 }
            .cite {
                display: inline-block; margin-left: 4px; padding: 0 7px;
                font-size: 11px; font-weight: 700; line-height: 20px;
                color: var(--green); background: var(--mint);
                border: 1px solid var(--green); border-radius: 999px
            }
            .notice { background: #fff6e0; border: 1px solid #f0d58a; color: #6b4e00; border-radius: 8px; padding: 12px 14px; margin: 12px 0 }
            .notice.warn { background: #fdecea; border-color: #f2b8b5; color: #8c1d18 }
            .src-item { border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; background: #fff }
            .src-item.flash { box-shadow: 0 0 0 3px #00b37a66 }
            .src-head { display: flex; gap: 8px; align-items: baseline }
            .badge { flex-shrink: 0; font-size: 11px; font-weight: 700; color: #fff; background: var(--green); border-radius: 4px; padding: 1px 7px }
            .badge.gray { background: #718079 }
            .src-title { font-weight: 700; color: var(--ink); word-break: break-all }
            .src-meta { color: var(--muted); font-size: 12px; margin-top: 2px }
            details { margin-top: 6px }
            summary { cursor: pointer; font-size: 12px; color: var(--green) }
            .snippet { margin: 6px 0 0; padding: 6px 10px; border-left: 3px solid var(--line); color: #4b5a53; font-size: 12px; white-space: pre-wrap }

                        .notice.info { background: #eaf4ef; border-color: var(--line); color: var(--ink) }
            .verdict { display: flex; align-items: center; gap: 14px; padding: 16px 20px; border-radius: 8px; border: 1px solid; margin-bottom: 18px }
            .verdict .v-emoji { font-size: 34px; line-height: 1 }
            .verdict .v-label { font-size: 20px; font-weight: 700 }
            .verdict .v-desc { font-size: 12px; opacity: .8 }
            .verdict.TRUE { background: #e6f5ed; border-color: #7fcba3; color: #0f5c3b }
            .verdict.FALSE { background: #fdecea; border-color: #f2b8b5; color: #8c1d18 }
            .verdict.INSUFFICIENT { background: #fff6e0; border-color: #f0d58a; color: #6b4e00 }
            .progress-box { margin-top: 0; text-align: left }
        </style>
    </head>
    <body>
        <header>
            <div class="brand">
                <span class="logo">V</span>
                <div>
                    <strong>VeriFive</strong>
                    <small>근거 기반 뉴스 챗봇</small>
                </div>
            </div>
        </header>

        <div class="shell">
            <aside>
                <nav class="nav">
                    <button id="navQa" class="active" onclick="switchTab('qa')">▤ 질의응답</button>
                    <button id="navGuide" onclick="switchTab('guide')">📘 연결가이드</button>
                    <button id="navEval" onclick="switchTab('evalPage')">📊 평가</button>
                </nav>
            </aside>
            <main>
                <!-- 1. 질의응답 화면 -->
                <section id="qa" class="page active">
                    <div class="hero">
                        <div class="eyebrow">EVIDENCE CONSOLE</div>
                        <h1>궁금한 내용을 입력하면,<br>네이버 뉴스에서 근거를 찾아 답합니다.</h1>
                        <p>입력한 문장에서 키워드를 뽑아 관련 기사를 수집하고, 그 기사들을 근거로 답변과 출처를 보여줍니다.</p>
                    </div>

                    <form id="questionForm" class="question-panel">
                        <label for="question">확인하고 싶은 내용 (질문 또는 주장)</label>
                        <textarea id="question" maxlength="2000" placeholder="예) 컨닝 전문 조직이 있어?" required></textarea>

                        <div class="under">
                            <span id="charCount">0 / 2,000</span>
                        </div>

                        <div class="submit-row">
                            <label class="check">
                                <input id="compare" type="checkbox" checked>일반 LLM과 비교
                            </label>
                            <label class="check">                                                         <!-- ★ 이 3줄 추가 -->
                                <input id="compareDb" type="checkbox">DB 보관 기사만 쓴 RAG와 비교
                            </label>
                            <button class="primary" id="generateButton" type="submit">➤ 근거 수집 및 답변 생성</button>
                        </div>
                    </form>
                </section>

                <!-- 2. 연결가이드 화면 -->
                <section id="guide" class="page">
                    <div class="hero">
                        <div class="eyebrow">BACKEND PIPELINE GUIDE</div>
                        <h1>입력 문장에서 답변까지<br>처리되는 순서</h1>
                        <p>질문 하나가 들어오면 서버에서 아래 순서로 처리하고, 진행률을 결과창에 보여줍니다.</p>
                    </div>

                    <div class="guide-box">
                        <h3>1. 근거 수집 (`/api/ask`)</h3>
                        <p>입력 문장에서 <strong>키워드 추출 ➔ 네이버 뉴스 검색 ➔ 관련 기사 수집·정제 ➔ 청킹 ➔ 임베딩 ➔ 벡터 DB(FAISS) 추가</strong>를 수행합니다.</p>
                    </div>

                    <div class="guide-box">
                        <h3>2. 답변 생성</h3>
                        <p>이번 질문으로 수집한 근거 기사 청크만 검색해 <code>RAGGenerator.create_response</code>로 답변을 만들고, <code>[근거 N]</code> 출처와 자동 검사 결과를 결과창에 표시합니다.</p>
                    </div>
                </section>

                <!-- 3. 평가 화면 -->
                <section id="evalPage" class="page">
                    <div class="hero">
                        <div class="eyebrow">EVALUATION</div>
                        <h1>일반 LLM과 근거 기반 답변,<br>수치로 비교하기</h1>
                        <p>질문을 한 줄에 하나씩 입력하세요(최대 2000개). 정답 문장이 있으면 질문 뒤에 <code>|||</code>로 이어 붙이면 정답 유사도도 계산합니다.</p>
                    </div>
                    <form id="evalForm" class="question-panel">
                        <textarea id="evalInput" placeholder="질문 1&#10;질문 2 ||| 정답 문장"></textarea>
                        <div class="submit-row">
                            <span id="evalStatus" style="color:var(--muted);font-size:12px"></span>
                            <button class="primary" id="evalButton" type="submit">▶ 평가 실행</button>
                        </div>
                    </form>
                    <div id="evalSummary" hidden style="margin-top:22px"></div>
                </section>
            </main>
        </div>

        <!-- 결과 전용 모달 팝업창 -->
        <dialog id="resultDialog">
            <div class="dlg-head">
                <h2>분석 결과 및 출처</h2>
                <button type="button" id="closeDialogBtn">닫기 ✕</button>
            </div>

            <div id="loadingState" class="state-box">
                <div class="progress-box">
                    <div class="progress-head">
                        <span id="progressStage">준비 중</span>
                        <strong id="progressPct">0%</strong>
                    </div>
                    <div class="progress-track"><div id="progressBar" class="progress-fill"></div></div>
                </div>
            </div>
            <div id="errorState" class="state-box err" hidden></div>

            <div id="result" hidden>
                <div id="kwNote" class="notice info" hidden></div>

                <div class="metrics">
                    <div class="metric"><span>인용된 출처</span><strong id="metricSourceCount">0</strong></div>
                    <div class="metric"><span>참조된 구절</span><strong id="metricChunkCount">0개</strong></div>
                    <div class="metric"><span>인용 검사</span><strong id="citeState">-</strong></div>
                    <div class="metric"><span>생성 시간</span><strong id="modelState">-</strong></div>
                </div>

                <div id="insufficientNote" class="notice" hidden></div>
                <div id="verdictBox" class="verdict" hidden>
    <span id="verdictEmoji" class="v-emoji"></span>
    <div>
        <div id="verdictLabel" class="v-label"></div>
        <div id="verdictDesc" class="v-desc"></div>
    </div>
</div>

                <h3>실시간 답변</h3>
                <div id="answerBox" class="answer-box"></div>
                <div id="checkErrors" class="notice warn" hidden></div>

                 <div id="dbBox" hidden style="margin-top: 20px;">
                    <h3>RAG를 사용한 답변(DB에 없으면 실시간 답변만 생성)</h3>
                    <div class="answer-box"><p id="dbText" class="pre" style="margin:0"></p></div>
                    <p id="dbMeta" class="src-meta"></p>
                </div>

                <div id="plainBox" hidden style="margin-top: 20px;">
                    <h3>RAG를 사용하지 않은 답변</h3>
                    <div class="answer-box"><p id="plainText" class="pre" style="margin:0"></p></div>
                </div>

                 <div id="claimEvidenceBox" hidden style="margin-top: 20px;">
                    <h3>주장별 근거 검색</h3>
                    <p class="src-meta">유사도는 관련 문단을 찾는 점수이며 참·거짓 판정값이 아닙니다.</p>
                    <div id="claimEvidenceList"></div>
                </div>

                <div id="evalBox" hidden style="margin-top: 20px;">
                    <h3>평가 지표</h3>
                    <div id="evalTable" class="answer-box"></div>
                </div>

                <div style="margin-top: 20px; border-top: 1px solid var(--line); padding-top: 15px;">
                    <h3>참조 출처 목록</h3>
                    <div id="sourceList" style="margin-top: 8px; font-size: 13px;"></div>
                </div>
            </div>
        </dialog>

        <script>
            const $ = id => document.getElementById(id);

            const TABS = { qa: 'navQa', guide: 'navGuide', evalPage: 'navEval' };
            function switchTab(tabName) {
                Object.keys(TABS).forEach(name => {
                    $(name).classList.toggle('active', name === tabName);
                    $(TABS[name]).classList.toggle('active', name === tabName);
                });
            }

            $('question').addEventListener('input', () => {
                $('charCount').textContent = $('question').value.length.toLocaleString() + ' / 2,000';
            });
            $('closeDialogBtn').addEventListener('click', () => $('resultDialog').close());

            // 서버가 준 값은 모두 textContent로만 넣어 XSS를 막습니다.
            function el(tag, cls, text) {
                const e = document.createElement(tag);
                if (cls) e.className = cls;
                if (text !== undefined && text !== null) e.textContent = text;
                return e;
            }
            function safeUrl(u) {
                u = u || '';
                return (u.startsWith('http://') || u.startsWith('https://')) ? u : null;
            }
            function jumpToSource(n) {
                const t = $('src-' + n);
                if (!t) return;
                t.scrollIntoView({ behavior: 'smooth', block: 'center' });
                t.classList.add('flash');
                setTimeout(() => t.classList.remove('flash'), 1600);
            }
            function setProgress(pct, stage) {
                $('progressBar').style.width = pct + '%';
                $('progressPct').textContent = pct + '%';
                $('progressStage').textContent = stage;
            }

            function renderSourceItem(s) {
                const item = el('div', 'src-item');
                item.id = 'src-' + s.number;
                const head = el('div', 'src-head');
                head.appendChild(el('span', 'badge', '근거 ' + s.number));
                const url = safeUrl(s.url);
                if (url) {
                    const a = el('a', 'src-title', s.title || '(제목 없음)');
                    a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer';
                    head.appendChild(a);
                } else {
                    head.appendChild(el('span', 'src-title', s.title || '(제목 없음)'));
                }
                item.appendChild(head);
                item.appendChild(el('div', 'src-meta', [s.press, s.published_at].filter(Boolean).join(' · ')));
                if (s.snippets && s.snippets.length) {
                    const d = el('details');
                    d.appendChild(el('summary', null, '참조 구절 ' + s.snippets.length + '개 보기'));
                    s.snippets.forEach(t => d.appendChild(el('blockquote', 'snippet', t)));
                    item.appendChild(d);
                }
                return item;
            }

            // ── 평가 지표 표시 (label, 키, 형식, RAG 전용 여부)
            const EVAL_ROWS = [
                ['근거 충족률 (답변 문장이 근거와 일치)', 'support_rate', 'pct', false],
                ['평균 근거 유사도', 'mean_support', 'num', false],
                ['질문 관련도', 'answer_relevancy', 'num', false],
                ['인용 정확도', 'citation_precision', 'pct', true],
                ['인용 포함 비율', 'citation_coverage', 'pct', true],
                ['정답 유사도 (정답 입력 시)', 'ref_sim', 'num', false],
                ['생성 시간(초)', 'generation_ms', 'sec', false],
            ];
            function fmtMetric(v, kind) {
                if (v === null || v === undefined) return '-';
                if (kind === 'pct') return (v * 100).toFixed(0) + '%';
                if (kind === 'sec') return (v / 1000).toFixed(1);
                return Number(v).toFixed(2);
            }
            function makeTable(headers, rows) {
                const t = el('table');
                t.style.cssText = 'width:100%;border-collapse:collapse;font-size:13px';
                const addRow = (cells, tag) => {
                    const tr = el('tr');
                    cells.forEach((c, i) => {
                        const cell = el(tag, null, c);
                        cell.style.cssText = 'padding:6px 8px;border-bottom:1px solid var(--line);text-align:' + (i ? 'right' : 'left');
                        tr.appendChild(cell);
                    });
                    t.appendChild(tr);
                };
                addRow(headers, 'th');
                rows.forEach(r => addRow(r, 'td'));
                return t;
            }
            function metricRows(rag, plain, overall) {
                const rows = EVAL_ROWS.map(([label, key, kind, ragOnly]) =>
                    [label, fmtMetric(rag ? rag[key] : null, kind), ragOnly ? '-' : fmtMetric(plain ? plain[key] : null, kind)]);
                rows.push(['RAG 종합점수 (가중 평균)', fmtMetric(overall, 'num'), '-']);
                return rows;
            }
            function renderEval(ev) {
                const box = $('evalBox');
                if (!ev) { box.hidden = true; return; }
                box.hidden = false;
                const t = $('evalTable');
                t.replaceChildren();
                t.appendChild(makeTable(['지표', '근거 기반(RAG)', '일반 LLM'], metricRows(ev.rag, ev.plain, ev.rag.overall)));
                                if (ev.rag.insufficient) t.appendChild(el('p', 'src-meta', '⚠ 근거 부족으로 RAG 답변 지표를 계산하지 않았습니다.'));
                const c = ev.comparison || {};
                if (c.support_gain !== null && c.support_gain !== undefined) {
                    t.appendChild(el('p', 'src-meta', '근거 충족률 차이: ' + (c.support_gain * 100).toFixed(0) + '%p · 일반 LLM 답변 중 근거로 확인되지 않은 문장: '
                        + fmtMetric(c.plain_unsupported_rate, 'pct')));
                }
                const bad = (ev.rag.unsupported_claims || []);
                if (bad.length) t.appendChild(el('p', 'src-meta', '근거 미확인 문장(RAG): ' + bad.join(' / ')));
            }

            function renderResult(data) {
                const sources = data.sources || [];
                const v = data.validation || {};
                const errs = v.errors || [];

                $('sourceList').previousElementSibling.textContent =
                    data.insufficient ? '검색된 기사 (답변에는 사용되지 않음)' : '참조 출처 목록';

                // 검색 키워드·수집 현황
                const kw = $('kwNote');
                if ((data.keywords || []).length) {
                    kw.textContent = '검색 키워드: ' + data.keywords.join(', ') + ' · 수집한 관련 기사 ' + (data.related_found || 0) + '건';
                    kw.hidden = false;
                } else {
                    kw.hidden = true;
                }
                // 사실 여부 배지 (⭕ / ❌ / 🔺)
const VERDICT_DESC = {
    TRUE: '수집한 근거 기사가 입력한 내용을 뒷받침합니다.',
    FALSE: '수집한 근거 기사가 입력한 내용과 다르게 보도하고 있습니다.',
    INSUFFICIENT: '수집한 근거만으로는 사실 여부를 판단할 수 없습니다.',
};
const cv = data.claim_verdict;
const vb = $('verdictBox');
if (cv && VERDICT_DESC[cv.verdict]) {
    vb.className = 'verdict ' + cv.verdict;     // 서버 값이 아닌 고정 키만 클래스로 사용
    $('verdictEmoji').textContent = cv.emoji;
    $('verdictLabel').textContent = cv.label;
    $('verdictDesc').textContent = VERDICT_DESC[cv.verdict];
    vb.hidden = false;
} else {
    vb.hidden = true;
}

                      // 요약 지표
                $('metricSourceCount').textContent = data.insufficient ? 0 : (data.source_count ?? sources.length);
                $('metricChunkCount').textContent = (data.insufficient ? 0 : (data.chunk_count ?? 0)) + '개';
                $('citeState').textContent = data.insufficient ? '해당 없음' : (v.ok ? '통과' : ('확인 필요 (' + errs.length + ')'));
                $('modelState').textContent = (data.generation_ms != null) ? (data.generation_ms / 1000).toFixed(1) + '초' : '-';

                // 근거 부족 안내
                const note = $('insufficientNote');
                note.hidden = !data.insufficient;
                if (data.insufficient) note.textContent = data.insufficient_reason || '수집한 근거 기사만으로는 답할 수 없습니다.';

                // 답변 (문장 + [근거 N] 배지)
                const box = $('answerBox');
                box.replaceChildren();
                (data.answer_lines || []).forEach(line => {
                    const p = el('p', 'ans-line');
                    p.appendChild(document.createTextNode(line.text + ' '));
                    (line.cites || []).forEach(n => {
                        const b = el('button', 'cite', '근거 ' + n);
                        b.type = 'button';
                        b.addEventListener('click', () => jumpToSource(n));
                        p.appendChild(b);
                    });
                    box.appendChild(p);
                });
                if (!box.childNodes.length) box.textContent = data.answer || '';

                // 자동 검사 경고
                const ce = $('checkErrors');
                ce.hidden = data.insufficient || !errs.length;
                if (!ce.hidden) ce.textContent = '⚠ 자동 검사 경고: ' + errs.join(' / ');

                // RAG를 사용하지 않은 답변
                $('plainBox').hidden = !data.plain_answer;
                if (data.plain_answer) $('plainText').textContent = data.plain_answer;

                // DB 보관 기사만 쓴 RAG 답변
                $('dbBox').hidden = !data.db_only;
                if (data.db_only) {
                    $('dbText').textContent = data.db_only.answer;
                    $('dbMeta').textContent = data.db_only.insufficient
                        ? data.db_only.insufficient_reason
                        : data.db_only.sources.map(s =>
                            '[근거 ' + s.number + '] ' + (s.published_at || '날짜 미확인') + ' ' + (s.press || '') + ' · ' + s.title
                        ).join('  /  ');
                }
                // 주장별 근거 검색 답변
                // $('claimEvidenceBox').hidden = !$('claimEvidence').checked;
                renderEval(data.evaluation);


                // 출처 목록
                const list = $('sourceList');
                list.replaceChildren();
                if (sources.length) {
                    sources.forEach(s => list.appendChild(renderSourceItem(s)));
                } else {
                    list.textContent = '인용된 출처가 없습니다.';
                    list.style.color = 'var(--muted)';
                }
            }

            // 작업 진행률 조회 (서버가 근거 수집→임베딩→답변 생성을 순서대로 처리)
            async function pollAsk(jobId, onProgress) {
                let failures = 0;
                while (true) {
                    await new Promise(resolve => setTimeout(resolve, 700));
                    try {
                        const res = await fetch('/api/ask/status/' + jobId);
                        const job = await res.json();
                        if (!res.ok) throw new Error(job.detail || '상태 조회 실패');
                        failures = 0;
                        setProgress(job.percent, job.stage);
                        if (onProgress) onProgress(job.percent, job.stage);
                        if (job.status === 'done') return job.result;
                        if (job.status === 'error') throw new Error(job.error || '처리 중 오류 발생');
                    } catch (error) {
                        if (error.message && !(error instanceof TypeError)) throw error;
                        if (++failures >= 5) throw new Error('서버와 통신할 수 없습니다.');
                    }
                }
            }

                        let asking = false;
            $('questionForm').addEventListener('submit', async event => {
                event.preventDefault();
                if (asking) return;
                const question = $('question').value.trim();
                if (!question) return;

                asking = true;
                const btn = $('generateButton');
                btn.disabled = true;
                $('result').hidden = true;
                $('errorState').hidden = true;
                $('loadingState').hidden = false;
                setProgress(0, '요청 전송 중');
                if (!$('resultDialog').open) $('resultDialog').showModal();

                try {
                    const res = await fetch('/api/ask', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ question: question, compare: $('compare').checked, compare_db: $('compareDb').checked })
                    });
                    let data = null;
                    try { data = await res.json(); } catch (_) { /* JSON이 아닌 응답 */ }
                    if (!res.ok) throw new Error((data && data.detail) || ('서버 오류 (HTTP ' + res.status + ')'));

                    const result = await pollAsk(data.job_id);
                    renderResult(result);
                    $('loadingState').hidden = true;
                    $('result').hidden = false;
                } catch (error) {
                    console.error(error);
                    $('loadingState').hidden = true;
                    $('errorState').textContent = '❌ ' + (error.message || '오류가 발생했습니다.');
                    $('errorState').hidden = false;
                } finally {
                    asking = false;
                    btn.disabled = false;
                }
            });

            function renderBatch(r) {
                const box = $('evalSummary');
                box.replaceChildren();
                box.hidden = false;
                const s = r.summary || {}, rag = s.rag || {}, plain = s.plain || {};

                box.appendChild(el('h3', null, '평가 결과 (질문 ' + (s.n || 0) + '개)'));
                const rows = EVAL_ROWS.map(([label, key, kind, ragOnly]) =>
                    [label, fmtMetric(rag[key], kind), ragOnly ? '-' : fmtMetric(plain[key], kind)]);
                rows.push(['RAG 종합점수 (가중 평균)', fmtMetric(rag.overall, 'num'), '-']);
                box.appendChild(makeTable(['지표', '근거 기반(RAG)', '일반 LLM'], rows));

                box.appendChild(el('p', 'src-meta',
                    '근거 부족 비율: ' + fmtMetric(s.insufficient_rate, 'pct') +
                    ' · 자동 검사 통과율: ' + fmtMetric(s.validator_ok_rate, 'pct') +
                    ' · RAG가 더 높은 질문 비율: ' + fmtMetric(s.support_win_rate, 'pct') +
                    ' (비교 ' + (s.n_compared || 0) + '건)'));

                const detail = (r.rows || []).map(x => x.error
                    ? [x.question, '오류', '-', '-', x.error]
                    : [x.question, x.status, fmtMetric(x.rag_support, 'pct'), fmtMetric(x.plain_support, 'pct'), x.reason || '']);
                box.appendChild(el('h3', null, '질문별 결과'));
                const wrap = el('div');
                wrap.style.overflowX = 'auto';
                wrap.appendChild(makeTable(['질문', '상태', 'RAG 충족률', '일반 LLM 충족률', '비고'], detail));
                box.appendChild(wrap);

                if (r.csv) {
                    const id = r.csv.replace('eval_batch_', '').replace('.csv', '');
                    const a = el('a', null, 'CSV 내려받기');
                    a.href = '/api/eval/csv/' + id;
                    const p = el('p');
                    p.appendChild(a);
                    box.appendChild(p);
                }
            }

            let evaluating = false;
            $('evalForm').addEventListener('submit', async event => {
                event.preventDefault();
                if (evaluating) return;
                const items = $('evalInput').value.split(String.fromCharCode(10))
                    .map(l => l.trim()).filter(Boolean)
                    .map(l => {
                        const i = l.indexOf('|||');
                        return i < 0 ? { question: l }
                                     : { question: l.slice(0, i).trim(), reference: l.slice(i + 3).trim() };
                    })
                    .filter(it => it.question);
                if (!items.length) { $('evalStatus').textContent = '질문을 입력해주세요.'; return; }

                evaluating = true;
                $('evalButton').disabled = true;
                $('evalSummary').hidden = true;
                $('evalStatus').textContent = '평가 요청 중...';
                try {
                    const res = await fetch('/api/eval/batch', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ items: items })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.detail || ('서버 오류 (HTTP ' + res.status + ')'));
                    const result = await pollAsk(data.job_id, (pct, stage) => {
                        $('evalStatus').textContent = pct + '% · ' + (stage || '');
                    });
                    $('evalStatus').textContent = '완료';
                    renderBatch(result);
                } catch (error) {
                    console.error(error);
                    $('evalStatus').textContent = '❌ ' + (error.message || '오류가 발생했습니다.');
                } finally {
                    evaluating = false;
                    $('evalButton').disabled = false;
                }
            });
        </script>
    </body>
</html>
"""

# ════════════════════════════════════════════════════════════════════
# 이 셀의 전체 구조
#   1) 작업 상태 저장소(jobs)와 작업 큐(_job_queue) 준비
#   2) 근거 수집 파이프라인(EvidencePipeline) 조립
#   3) DB 전용 RAG(스냅샷) 기능
#   4) 질문 처리 로직 (수집 → 검색 → 답변 → 판정 → 평가)
#   5) FastAPI 엔드포인트
#   6) uvicorn 서버 + ngrok 터널 실행, 메인 스레드에서 GPU 작업 처리
#
# ※ queue, time, uuid, re, os, traceback, threading, faiss, uvicorn, ngrok,
#   FastAPI 등은 앞 셀에서 import 되어 있다고 가정합니다.
# ════════════════════════════════════════════════════════════════════

# ──────────────── 작업 큐: GPU를 쓰는 모든 처리는 모델을 적재한 메인 스레드에서 순서대로 (셀 맨 아래 참고) ────────────────

def _set(job_id, **kw):
    """jobs[job_id]의 상태 값(percent, stage, status 등)을 갱신하는 헬퍼."""
    jobs[job_id].update(kw)

def _fmt_date(value):
    """'2026-11-20T09:30:00' 같은 날짜를 '2026-11-20 09:30' 형태로 다듬는다. 값이 없거나 '미확인'이면 빈 문자열."""
    value = str(value or "")
    return value[:16].replace("T", " ") if value and value != "미확인" else ""

# ── DB 전용 RAG: 최신 수집 없이, 서버 시작 시점까지 쌓인 기사로만 답한다 ──
# 고정된 기사 ID 집합. None이면 제한 없이 DB 전체를 검색한다는 뜻.
DB_SNAPSHOT_IDS = None

def freeze_db_snapshot():
    """지금까지 저장된 기사 ID를 고정한다. DB 전용 검색은 이 범위만 본다."""
    global DB_SNAPSHOT_IDS
    DB_SNAPSHOT_IDS = set(pipeline.repository.known_article_ids())
    return len(DB_SNAPSHOT_IDS)

def _answer_db_only(text):
    """네이버 검색·수집 없이 스냅샷 DB만 검색해 같은 프롬프트로 RAG 답변을 만든다."""
    # 스냅샷이 없으면 None(전체 검색), 있으면 정렬된 리스트로 변환
    ids = None if DB_SNAPSHOT_IDS is None else sorted(DB_SNAPSHOT_IDS)
    retrieved = vector_search_manager.search(
        query=text,
        vector_store=pipeline.repository.store,
        article_ids=ids,
        top_k=ASK_CONFIG["related_top_k"],
        min_score=ASK_CONFIG["related_min_score"],
    )
    rag = _get_generator().create_response(text, retrieved)   # 근거 없으면 모델 호출 없이 '근거 부족'
    return rag, retrieved


def _db_only_payload(rag, retrieved):
    """DB 전용 답변을 UI로 보낼 형식으로 변환한다. (필요한 키만 추려서 반환)"""
    p = _to_ui_payload(rag, retrieved, None, 0.0, {})
    if p["insufficient"]:   # 기존 문구는 '네이버 검색 실패' 기준이라 교체
        p["insufficient_reason"] = "저장된 DB에서 이 질문과 관련된 근거를 찾지 못했습니다. (최신 수집 없이 DB만 사용)"
    return {k: p[k] for k in ("answer", "answer_lines", "insufficient",
                              "insufficient_reason", "sources", "source_count")}


def _score_db_only(text, rag, retrieved, db_rag):
    """DB 전용 답변을 '최신 수집 근거'에 대고 채점한다 (일반 LLM과 같은 잣대)."""
    if db_rag.get("insufficient_evidence"):   # DB 답변이 '근거 부족'이면 채점할 내용이 없음
        return None
    try:
        # db_rag를 plain 자리(비교 대상)에 넣어 최신 근거(retrieved) 기준으로 채점
        return evaluate_case(text, rag, retrieved, db_rag, model)["plain"]
    except Exception:
        traceback.print_exc()
        return None


def _collect_evidence(job_id, text, qid):
    """UI 쪽 역할: 캐시 확인, 진행률 표시, 전역 상태 동기화. 실제 처리는 pipeline.run()."""
    global vector_store
    if qid in query_cache:                                          # 같은 질문을 다시 한 경우
        _set(job_id, percent=50, stage="이전에 수집한 근거 기사를 재사용합니다")
        return query_cache[qid]

    def progress(percent, stage=None):
        # 파이프라인이 호출하는 콜백. 진행률과 단계 문구를 jobs에 반영
        _set(job_id, percent=percent, **({"stage": stage} if stage else {}))

    # 키워드 추출 → 네이버 수집 → 청킹 → 임베딩 → 저장까지 한 번에 실행
    info = pipeline.run(text, qid, on_progress=progress)

    vector_store = pipeline.repository.store                        # 누적 벡터 DB 동기화
    related_articles.extend(info.pop("_used_articles", []))         # 사용된 기사 목록은 전역에 누적하고 info에서는 제거
    query_cache[qid] = info                                         # 다음 같은 질문을 위해 캐시
    return info

# def _search_evidence(text, article_ids, top_k, min_score):
#     """이번 질문에 연결된 기사(article_ids)의 청크만 검색한다.
#     파이프라인은 청크에 질문 ID를 달지 않으므로 FAISS 전체 검색 후 article_id로 거른다."""
#     store = pipeline.repository.store
#     if store is None or store["index"].ntotal == 0:      # DB가 비어 있으면 검색 불가
#         return []
#     if article_ids is not None and not article_ids:      # ★ 변경: 빈 목록만 '검색 불가' (None은 전체 허용)
#         return []
#     # 질문을 임베딩하고, 저장된 벡터와 같게 L2 정규화 (내적 = 코사인 유사도)
#     q = model.encode([text], convert_to_numpy=True, show_progress_bar=False).astype("float32")
#     faiss.normalize_L2(q)     # 저장된 벡터와 같은 L2 정규화

#     # 인덱스 전체(ntotal)를 점수순으로 받아온 뒤, 아래에서 기사 ID로 필터링
#     scores, idxs = store["index"].search(q, store["index"].ntotal)
#     allowed = None if article_ids is None else set(article_ids)   # ★ 변경: None이면 필터 없음
#     out = []
#     for score, i in zip(scores[0], idxs[0]):
#         if i < 0:                 # FAISS가 채우지 못한 자리(-1)는 건너뜀
#             continue
#         if score < min_score:  # 내적 점수는 내림차순이라 여기서 중단
#             break
#         chunk = store["chunks"][i]
#         if allowed is not None and chunk.get("article_id") not in allowed:   # ★ 변경: 허용된 기사가 아니면 제외
#             continue
#         meta = chunk.get("metadata") or {}
#         # 메타데이터와 청크 정보를 합치고 점수·검색 그룹 표시를 추가
#         out.append({**meta, **chunk, "score": float(score),
#                     "retrieval_group": "related", "source_type": "related"})
#         if len(out) >= top_k:     # 필요한 개수만큼 모이면 종료
#             break
#     return out


def _answer_question(job_id, text, compare):
    """근거 수집 → 검색 → RAG 답변(+일반 LLM 답변). (rag, retrieved, plain, info) 반환."""
    # 질문 ID: 공백 정리 + 대소문자 무시 → 같은 질문이면 같은 ID가 되어 캐시가 적중
    qid = " ".join(text.split()).casefold()

    info = _collect_evidence(job_id, text, qid)

    # 이번 질문으로 수집한 근거 기사 청크만 검색
    _set(job_id, percent=80, stage="관련 구절 검색 중")
    retrieved = vector_search_manager.search(
        query=text,
        vector_store=pipeline.repository.store,
        article_ids=info.get("article_ids", []),
        top_k=ASK_CONFIG["related_top_k"],
        min_score=ASK_CONFIG["related_min_score"],
    )

    # 근거 기반 답변 (근거가 없으면 모델을 호출하지 않고 '근거 부족' 반환)
    _set(job_id, percent=85, stage="근거 기반 답변 생성 중 (첫 실행은 모델 적재로 오래 걸릴 수 있습니다)")
    gen = _get_generator()
    rag = gen.create_response(text, retrieved)
    plain = None
    if compare:   # 비교 옵션이 켜져 있으면 근거 없는 일반 LLM 답변도 생성
        _set(job_id, percent=95, stage="일반 LLM 답변 생성 중")
        plain = gen.create_plain_response(text)
    return rag, retrieved, plain, info

def _evaluate(text, rag, retrieved, plain, reference=None, raise_errors=False):
    """평가가 실패해도 답변 표시는 막지 않는다. 성공하면 누적 기록(eval_log)에도 남긴다."""
    try:
        ev = evaluate_case(text, rag, retrieved, plain, model, reference=reference)
        eval_log.add(ev)       # 누적 평가 기록에 추가 (/api/eval/summary에서 평균 계산)
        return ev
    except Exception:
        traceback.print_exc()
        if raise_errors:                      # 배치 평가에서는 실제 오류 내용을 행에 표시
            raise
        return None

# ──────────────── 질문 주장 판정 (⭕ / ❌ / 🔺) ────────────────

# 판정 결과별 이모지와 라벨
VERDICT_META = {
    "TRUE":         {"emoji": "⭕", "label": "사실"},
    "FALSE":        {"emoji": "❌", "label": "사실 아님"},
    "INSUFFICIENT": {"emoji": "🔺", "label": "근거 부족"},
}

# 판정용 시스템 프롬프트: 질문 속 '주장'을 답변이 긍정/부정/확정불가 중 어떻게 다루는지 한 단어로 분류
VERDICT_SYSTEM_PROMPT = """당신은 사실 검증 판정기입니다.
[질문]에 포함된 '주장'을 [근거 기반 답변]이 어떻게 다루는지 분석해 아래 4가지 중 하나로만 분류하세요.

[분류 기준]
- TRUE: [근거 기반 답변]이 질문의 모든 주장을 '사실이다', '맞다', '존재한다', '발생했다'고 명확히 뒷받침하는 경우.
- FALSE: [근거 기반 답변]이 질문의 주장 중 하나 이상을 '사실과 다르다', '반대다', '아니다'라고 밝히거나, 주장과 양립할 수 없는 반대 사실을 근거로 제시한 경우.
- INSUFFICIENT: [근거 기반 답변]이 '확인되지 않는다', '보도가 없다', '단정할 수 없다'고 답했거나, 질문과 다른 주제만 다루어 참/거짓을 확정할 수 없는 경우.
- NONE: 질문이 '어떻게', '왜', '무엇을', '얼마나' 등 참/거짓이나 존재 여부를 묻지 않는 단순 정보 탐색형 질문인 경우.

[핵심 판정 규칙]
1. 판정 기준: 답변 문장의 분위기가 아니라 '질문 속 주장'의 성립 여부를 기준으로 판정하세요.
2. 복합 주장 우선순위: 질문에 주장이 둘 이상이면 아래 순서를 엄격히 따르세요.
   - 하나라도 반대로 보도되었다고 밝히면 → FALSE
   - 반박은 없으나 하나라도 확인되지 않았다고 하면 → INSUFFICIENT
   - 모든 주장이 근거로 확인되면 → TRUE
3. 부정적 어휘 함정 주의: 답변에 '부정행위', '허위', '사기', '논란' 같은 부정적 단어가 있더라도, 질문이 묻는 핵심 사건이나 대상이 '실제로 존재한다/발생했다'고 확인해 준 것이면 FALSE가 아니라 TRUE입니다.
4. 언급 없음과 거짓 구분: 근거에 보도가 없다는 이유만으로 FALSE로 판정하지 마세요. 확인 불가나 주제 이탈은 반드시 INSUFFICIENT입니다.
5. 추론 금지: 답변에 적혀 있지 않은 외부 지식이나 사실을 임의로 보태어 판정하지 마세요.

[판정 예시]
- 질문: "A가 B했다는 게 사실이야?" / 답변: "근거 기사에 따르면 A는 B하지 않았습니다." → FALSE
- 질문: "A가 다른 회사 대표로 옮겼어?" / 답변: "A는 원래 회사 대표로 복귀한 것으로 보도되었습니다." → FALSE
- 질문: "컨닝 전문 조직이 실제로 있어?" / 답변: "수사 결과 부정행위를 도운 컨닝 전문 조직이 적발되었습니다." → TRUE
- 질문: "A가 B했다는 게 사실이야?" / 답변: "수집한 기사에서는 A가 B했다는 보도가 확인되지 않습니다." → INSUFFICIENT
- 질문: "A가 B했다는 게 사실이야?" / 답변: "근거 기사에서는 A가 C를 제안했다는 내용만 다뤘습니다." → INSUFFICIENT
- 질문: "기준금리가 왜 올랐어?" / 답변: "물가 상승을 억제하기 위해 금리를 인상했습니다." → NONE

반드시 영어 단어 TRUE, FALSE, INSUFFICIENT, NONE 중 한 단어만 출력하세요."""

# 모델 출력에서 판정 단어를 찾는 정규식
_VERDICT_WORD = re.compile(r"\b(TRUE|FALSE|INSUFFICIENT|NONE)\b")


def _judge_claim(text, rag, payload):
    """TRUE/FALSE/INSUFFICIENT 중 하나의 dict를 반환. 판정 대상이 아니거나 실패하면 None(배지 숨김)."""
    # 근거 기사 없음 / 유사도 미달 / 모델이 '근거 부족'으로 답함 → LLM 호출 없이 🔺
    if payload["insufficient"]:
        return {"verdict": "INSUFFICIENT", **VERDICT_META["INSUFFICIENT"]}

    # 답변에서 [근거 N] 인용 표기를 제거해 판정 모델에 깨끗한 문장만 전달
    clean = CITATION.sub("", rag.get("answer", "")).strip()
    try:
        # 답변 생성에 쓰는 같은 모델을 재사용해 판정 (system + user 메시지)
        raw, _ = _get_generator()._generate([
            {"role": "system", "content": VERDICT_SYSTEM_PROMPT},
            {"role": "user", "content": f"[질문]\n{text}\n\n[근거 기반 답변]\n{clean}"},
        ])
    except Exception:
        traceback.print_exc()          # 판정이 실패해도 답변 표시는 막지 않는다
        return None

    m = _VERDICT_WORD.search(raw.upper())   # 출력에서 판정 단어 추출
    print(f"[판정 디버그] raw={raw!r} → {m.group(1) if m else None}")
    if not m or m.group(1) == "NONE":       # 판정 불가이거나 서술형 질문이면 배지를 숨김
        return None
    return {"verdict": m.group(1), **VERDICT_META[m.group(1)]}

def _run_job(job_id, text, compare):
    """질문 1개를 처음부터 끝까지 처리하는 단일 작업. 결과는 jobs[job_id]["result"]에 저장."""
    started = time.perf_counter()    # 전체 소요 시간 측정 시작
    _set(job_id, status="running", percent=2, stage="처리 시작")

    db_rag = db_retrieved = None
    if jobs[job_id].get("compare_db"):                    # ★ 추가: 수집 '전'에 실행
        # 수집 전에 돌리는 이유: 수집이 끝나면 새 기사가 DB에 섞이지만, 스냅샷 ID로 제한하므로 안전하게 비교 가능
        _set(job_id, percent=3, stage="DB 보관 기사만으로 답변 생성 중")
        db_rag, db_retrieved = _answer_db_only(text)

    # 최신 수집 근거 기반 RAG 답변(+선택적으로 일반 LLM 답변)
    rag, retrieved, plain, info = _answer_question(job_id, text, compare)
    # 결과를 UI 응답 형식으로 변환
    result = _to_ui_payload(rag, retrieved, plain, (time.perf_counter() - started) * 1000, info)
    if db_rag is not None:                                # ★ 추가
        result["db_only"] = _db_only_payload(db_rag, db_retrieved)

    _set(job_id, percent=98, stage="사실 여부 판정 중")
    result["claim_verdict"] = _judge_claim(text, rag, result)   # ⭕/❌/🔺 배지

    result["evaluation"] = _evaluate(text, rag, retrieved, plain)   # 답변 품질 지표 계산
    if db_rag is not None and result["evaluation"]:       # ★ 추가
        result["evaluation"]["db_only"] = _score_db_only(text, rag, retrieved, db_rag)
    _set(job_id, status="done", percent=100, stage="완료", result=result)


# 평가 묶음 한 번에 처리할 수 있는 최대 질문 수
MAX_EVAL_BATCH = 2000


def _batch_row(ev, info):
    """배치 평가에서 질문 1개의 결과를 표의 한 행(dict)으로 만든다."""
    rag = ev["rag"]
    if rag.get("insufficient"):
        status = "근거 부족"
        # 근거 부족의 원인을 세 가지로 구분
        if rag.get("n_chunks", 0) == 0 and info.get("found", 0) == 0:
            reason = "관련 기사를 수집하지 못함"
        elif rag.get("n_chunks", 0) == 0:
            reason = f"기사 {info.get('found', 0)}건 수집, 유사도 기준({ASK_CONFIG['related_min_score']}) 미달"
        else:
            reason = "모델이 근거만으로 답할 수 없다고 판단"
    elif rag.get("support_rate") is None:
        status, reason = "채점 불가", "답변에서 채점할 문장을 찾지 못함"
    else:
        status, reason = "정상", ""
    return {"question": ev["question"], "status": status, "reason": reason,
            "rag_support": rag["support_rate"],                        # 근거 지지율(RAG)
            "plain_support": (ev["plain"] or {}).get("support_rate"),  # 근거 지지율(일반 LLM)
            "citation_precision": rag.get("citation_precision"),       # 인용 정확도
            "overall": rag.get("overall")}                             # 종합 점수


def _run_batch(job_id, items):
    """질문 여러 개를 차례로 처리해 평균 지표를 만든다. 질문마다 임시 작업 기록을 만들어 진행 표시를 분리한다."""
    n = len(items)
    batch_log, rows = EvalLog(None), []     # 이번 배치 전용 평가 기록(파일 저장 없이 메모리만)
    _set(job_id, status="running", percent=1, stage=f"평가 시작 (0/{n})")
    for i, item in enumerate(items, 1):
        q = " ".join(str(item.get("question", "")).split())                    # 질문 공백 정리
        ref = " ".join(str(item.get("reference") or "").split()) or None       # (선택) 정답 문장
        _set(job_id, percent=int(100 * (i - 1) / n), stage=f"평가 중 ({i}/{n}) {q[:30]}")
        # _answer_question이 진행률을 기록할 임시 job을 만들어, 배치 전체 진행률과 섞이지 않게 한다
        tmp = "b" + uuid.uuid4().hex[:10]
        jobs[tmp] = {"status": "running", "percent": 0, "stage": "", "error": None, "result": None}
        try:
            rag, retrieved, plain, info = _answer_question(tmp, q, True)   # 배치는 항상 일반 LLM과 비교
            ev = _evaluate(q, rag, retrieved, plain, reference=ref, raise_errors=True)
            batch_log.add(ev)
            rows.append(_batch_row(ev, info))
        except Exception as e:
            traceback.print_exc()
            rows.append({"question": q, "error": f"{type(e).__name__}: {e}"})   # 실패한 질문은 오류 행으로 기록하고 계속 진행
        finally:
            jobs.pop(tmp, None)     # 임시 job 정리
    csv_path = None
    if batch_log.records:
        csv_path = batch_log.to_csv(f"eval_batch_{job_id}.csv")   # 결과 CSV 저장
    _set(job_id, status="done", percent=100, stage="완료",
         result={"summary": batch_log.summary(), "rows": rows, "csv": csv_path})


def _worker(q):
    """작업 큐 소비자. 메인 스레드에서 실행되며 작업을 하나씩 순서대로 처리한다."""
    while True:
        task = q.get()
        if task is None:      # None은 종료 신호
            break
        job_id, payload, compare = task
        try:
            if isinstance(payload, dict):                 # 평가 묶음 작업
                _run_batch(job_id, payload["items"])
            else:                                         # 일반 질문 작업
                _run_job(job_id, payload, compare)
        except Exception as e:
            # 어떤 단계에서 실패했는지 stage와 함께 에러 메시지에 담아 UI로 전달
            traceback.print_exc()
            failed_at = jobs[job_id].get("stage") or ""
            _set(job_id, status="error", stage="실패", error=f"[{failed_at}] {type(e).__name__}: {e}")


# ──────────────── RAG 결과 → UI 응답 형식 ────────────────
def _answer_lines(answer):
    """답변을 문장 단위로 나누고, 끝의 [근거 N] 묶음을 번호 목록으로 분리한다(CELL 15의 정규식 재사용)."""
    out = []
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = CITATION_BLOCK.search(line)   # 줄 끝의 [근거 1][근거 2] 묶음 찾기
        if m:
            # 인용 번호를 추출하되 중복은 제거하고 순서는 유지
            cites = list(dict.fromkeys(int(n) for n in CITATION.findall(m.group(0))))
            out.append({"text": line[:m.start()].strip(), "cites": cites})
        else:
            out.append({"text": line, "cites": []})
    return out


def _to_ui_payload(rag, retrieved, plain, elapsed_ms, info):
    """RAG 결과를 프론트엔드가 쓰는 JSON 구조로 변환한다."""
    # chunk_id → 청크 본문 매핑 (출처 스니펫 만들 때 사용)
    text_by_chunk = {c.get("chunk_id"): c.get("text", "") for c in retrieved}

    def snippet(cid):
        # 청크 본문을 SNIPPET_CHARS 길이로 잘라 미리보기로 사용
        t = text_by_chunk[cid].strip()
        return t[:SNIPPET_CHARS] + ("…" if len(t) > SNIPPET_CHARS else "")

    # 출처(기사) 목록: 번호, 제목, 언론사, 날짜, URL, 인용된 구절 미리보기
    sources = [{
        "number": s.get("number"),
        "title": s.get("title") or "미확인",
        "press": s.get("press") if s.get("press") != "미확인" else "",
        "published_at": _fmt_date(s.get("published_at")),
        "url": s.get("url") or "",
        "snippets": [snippet(cid) for cid in s.get("chunk_ids", []) if cid in text_by_chunk],
    } for s in rag.get("sources", [])]

    gen = rag.get("generation") or {}      # 생성 메타데이터(소요 시간, 모델명 등)
    val = rag.get("validation") or {}      # 자동 검증 결과
    insufficient = bool(rag.get("insufficient_evidence"))

    # '근거 부족'일 때 사용자에게 보여줄 이유 문구를 상황별로 결정
    reason = ""
    if insufficient:
        if not retrieved and info.get("found", 0) == 0:
            reason = ("네이버 뉴스 검색에서 근거로 쓸 기사를 찾지 못했습니다. "
                      "키워드: " + ",".join(info.get("keywords", [])) + " — 표현을 바꾸거나 더 구체적으로 입력해 보세요.")
        elif not retrieved:
            reason = (f"관련 기사 {info.get('found', 0)}건을 수집했지만 입력과의 유사도 기준"
                      f"({ASK_CONFIG['related_min_score']})을 넘는 구절이 없습니다.")
            if info.get("failed"):
                reason += f" (처리 실패 기사 {len(info['failed'])}건)"
        else:
            reason = "수집한 근거 기사만으로는 질문에 직접 답할 수 없다고 모델이 판단했습니다."

    return {
        "question": rag.get("question"),
        "answer": rag.get("answer", ""),
        "answer_lines": [] if insufficient else _answer_lines(rag.get("answer", "")),  # 문장별 + 인용 번호
        "insufficient": insufficient,
        "insufficient_reason": reason,
        "sources": sources,
        "source_count": len(sources),
        "chunk_count": sum(len(s.get("chunk_ids", [])) for s in rag.get("sources", [])),
        "keywords": info.get("keywords", []),          # 질문에서 뽑은 검색 키워드
        "queries": info.get("queries", []),            # 실제 네이버에 보낸 검색어
        "related_found": info.get("found", 0),         # 수집된 기사 수
        "validation": {"ok": bool(val.get("auto_checks_ok", True)), "errors": val.get("errors", []),
                       "checked_lines": val.get("checked_lines", 0)},
        "generation_ms": gen.get("generation_time_ms") if gen else None,
        "total_ms": round(elapsed_ms, 1),
        "model": gen.get("model") if gen else None,
        "truncated": bool(gen.get("truncated")) if gen else False,   # 답변이 길이 제한으로 잘렸는지
        "plain_answer": plain.get("answer") if plain else None,      # 일반 LLM 비교 답변
    }


# ──────────────── FastAPI ────────────────
app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def index():
    """메인 화면: 앞 셀에서 정의한 HTML 문자열을 그대로 반환."""
    return HTML


@app.exception_handler(Exception)
async def all_errors(request, exc):
    """처리되지 않은 모든 예외를 콘솔에 출력하고, 500 + 오류 내용을 JSON으로 반환."""
    traceback.print_exc()
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.post("/api/ask")
def ask(body: AskInput):
    """질문을 받아 작업 큐에 넣고 job_id를 즉시 반환한다. (실제 처리는 백그라운드 워커)"""
    question = " ".join((body.question or "").split())   # 공백 정리
    if not question:
        raise HTTPException(status_code=400, detail="내용을 입력해주세요.")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(status_code=400, detail=f"{MAX_QUESTION_CHARS:,}자 이내로 입력해주세요.")
    if len(jobs) > 100:                                   # 오래된 작업 기록 정리
        for old_id in list(jobs)[:50]:
            jobs.pop(old_id, None)
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                "result": None, "compare_db": body.compare_db}   # ★ compare_db 추가
    _job_queue.put((job_id, question, body.compare))
    return {"job_id": job_id}


@app.get("/api/ask/status/{job_id}")
def ask_status(job_id: str):
    """프론트엔드가 폴링하는 진행 상태 조회. 완료되면 result에 최종 결과가 들어 있다."""
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    return job


class EvalBatchInput(BaseModel):
    """배치 평가 요청 본문."""
    items: list[dict]            # [{"question": "...", "reference": "(선택) 정답 문장"}]


@app.post("/api/eval/batch")
def eval_batch(body: EvalBatchInput):
    """여러 질문을 한 번에 평가하는 작업을 큐에 등록한다."""
    items = [it for it in body.items if " ".join(str(it.get("question", "")).split())]   # 빈 질문 제거
    if not items:
        raise HTTPException(status_code=400, detail="질문을 한 개 이상 입력해주세요.")
    if len(items) > MAX_EVAL_BATCH:
        raise HTTPException(status_code=400, detail=f"한 번에 {MAX_EVAL_BATCH}개까지 평가할 수 있습니다.")
    if any(len(str(it.get("question", ""))) > MAX_QUESTION_CHARS for it in items):
        raise HTTPException(status_code=400, detail=f"질문은 {MAX_QUESTION_CHARS:,}자 이내로 입력해주세요.")
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None, "result": None}
    _job_queue.put((job_id, {"items": items}, True))   # payload가 dict이면 워커가 배치 작업으로 처리
    return {"job_id": job_id}

@app.post("/api/db/freeze")
def db_freeze():
    """스냅샷을 현재 DB 기준으로 다시 고정한다."""
    return {"snapshot_articles": freeze_db_snapshot()}


@app.get("/api/eval/summary")
def eval_summary():
    """지금까지 UI에서 처리한 모든 질문의 누적 평균 지표."""
    return eval_log.summary()



@app.get("/api/eval/csv/{job_id}")
def eval_csv(job_id: str):
    """배치 평가 결과 CSV 다운로드. job_id를 정규식으로 검증해 경로 조작(path traversal)을 막는다."""
    path = f"eval_batch_{job_id}.csv"
    if not re.fullmatch(r"[0-9a-f]{12}", job_id) or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="CSV 파일을 찾을 수 없습니다.")
    return FileResponse(path, filename=path, media_type="text/csv")

def configure(*, pipeline_obj, embedding_model, search_manager, get_generator, evaluate_fn, evaluation_log):
    global pipeline, model, vector_search_manager, vector_store, repository
    global _get_generator, evaluate_case, eval_log, jobs, query_cache, related_articles, _job_queue
    pipeline = pipeline_obj
    model = embedding_model
    vector_search_manager = search_manager
    _get_generator = get_generator
    evaluate_case = evaluate_fn
    eval_log = evaluation_log
    # 작업 상태 저장소. {job_id: {"status", "percent", "stage", "error", "result", ...}}
    # 프론트엔드가 /api/ask/status/{job_id}를 폴링해서 진행률을 읽어가는 곳입니다.
    jobs = {}

    # 질문별 수집 결과 캐시. 셀을 다시 실행해도 기존 캐시를 유지하려고 globals()에서 먼저 찾습니다.
    # 같은 질문이 다시 들어오면 네이버 재수집을 생략합니다.
    query_cache = globals().get("query_cache") or {}   # {질문 ID: 수집 결과 요약} 같은 질문은 네이버 재수집 생략

    # 이번 세션에서 사용된 관련 기사 목록(누적). 셀 재실행 시 이미 있으면 덮어쓰지 않습니다.
    if "related_articles" not in globals():
        related_articles = []

    # 작업 큐: API 스레드가 작업을 넣고, 메인 스레드의 _worker가 하나씩 꺼내 처리합니다.
    _job_queue = queue.Queue()
    repository = pipeline.repository
    vector_store = repository.store                            # 다른 셀이 쓰는 전역과 동기화
    # 서버 시작 시점의 DB 상태를 스냅샷으로 고정하고 건수를 출력
    print(f"DB 스냅샷 기사 {freeze_db_snapshot()}건 고정")

def run_server():
    global server, tunnel
    # ──────────────── 서버 실행 및 ngrok 터널링 ────────────────
    # 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
    _prev = globals().get("server")
    if _prev is not None:
        _prev.should_exit = True
        time.sleep(1)

    # uvicorn 서버를 만들고 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워둠)
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()

    ###
    if not Path("~/.config/ngrok/ngrok.yml").expanduser().exists():
        ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
    ###

    # ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.

    for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
        ngrok.disconnect(t.public_url)
    tunnel = ngrok.connect(8000)                             # 8000 포트를 외부 공개 URL로 연결
    print("접속 주소:", tunnel.public_url)
    print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

    # GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리합니다.
    # vLLM이 프로세스 안에서 실행 중이라(멀티프로세싱 꺼짐) 다른 스레드에서 호출하면 CUDA 오류가 날 수 있습니다.
    try:
        _worker(_job_queue)          # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
    except KeyboardInterrupt:        # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
        pass
    finally:
        server.should_exit = True    # uvicorn 서버 종료 신호
        try:
            ngrok.disconnect(tunnel.public_url)   # 터널 해제
        except Exception:
            pass
        print("서버를 종료했습니다.")
