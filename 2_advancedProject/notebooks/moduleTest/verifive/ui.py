from __future__ import annotations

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
                                <input id="compare" type="checkbox" >RAG를 사용하지 않은 답변
                            </label>
                            <label class="check">
                                <input id="compareDb" type="checkbox" >RAG를 사용한 답변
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
                        <p>입력 문장에서 <strong>키워드 추출 ➔ 네이버 뉴스 검색 ➔ 관련 기사 수집·정제 ➔ 청킹 ➔ 임베딩 ➔ 벡터 DB(FAISS, pgvector) 추가</strong>를 수행합니다.</p>
                    </div>

                    <div class="guide-box">
                        <h3>2. 답변 생성</h3>
                        <p>이번 질문으로 수집한 근거 기사 청크만 검색해 <code>RAGGenerator.create_response</code>로 답변을 만들고, <code>[근거 N]</code> 출처와 자동 검사 결과를 결과창에 표시합니다.</p>
                    </div>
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
                    <h3>RAG 를 사용한 답변(DB에 없으면 실시간 답변만 생성)</h3>
                    <div class="answer-box"><p id="dbText" class="pre" style="margin:0"></p></div>
                    <p id="dbMeta" class="src-meta"></p>
                </div>

                <div id="plainBox" hidden style="margin-top: 20px;">
                    <h3>RAG 를 사용하지 않은 답변</h3>
                    <div class="answer-box"><p id="plainText" class="pre" style="margin:0"></p></div>
                </div>

                <div style="margin-top: 20px; border-top: 1px solid var(--line); padding-top: 15px;">
                    <h3>참조 출처 목록</h3>
                    <div id="sourceList" style="margin-top: 8px; font-size: 13px;"></div>
                </div>
            </div>
        </dialog>

        <script>
            const $ = id => document.getElementById(id);

            const TABS = { qa: 'navQa', guide: 'navGuide' };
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

                // RAG 를 사용하지않은 답변
                $('plainBox').hidden = !data.plain_answer;
                if (data.plain_answer) $('plainText').textContent = data.plain_answer;

                // RAG 를 사용한 답변
                $('dbBox').hidden = !data.db_only;
                if (data.db_only) {
                    $('dbText').textContent = data.db_only.answer;
                    $('dbMeta').textContent = data.db_only.insufficient
                        ? data.db_only.insufficient_reason
                        : data.db_only.sources.map(s =>
                            '[근거 ' + s.number + '] ' + (s.published_at || '날짜 미확인') + ' ' + (s.press || '') + ' · ' + s.title
                        ).join('  /  ');
                }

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
        </script>
    </body>
</html>
"""

