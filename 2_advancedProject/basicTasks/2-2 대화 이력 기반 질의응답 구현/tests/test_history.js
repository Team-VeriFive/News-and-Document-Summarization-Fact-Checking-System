const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'ui', 'history.js'), 'utf8');
const PUBLIC_ID = '018f2f3c-1234-7abc-8def-0123456789ab';

function browser() {
    const context = {};
    context.globalThis = context;
    vm.createContext(context);
    vm.runInContext(source, context);
    return context.VeriFiveHistory;
}

function response(data, ok = true) {
    return { ok, json: async () => data };
}

test('저장된 질문·답변 목록을 최신순 API에서 가져온다', async () => {
    const api = browser();
    const calls = [];
    const items = await api.listHistory(async url => {
        calls.push(url);
        return response([{ id: PUBLIC_ID, question: '저장된 질문' }]);
    });
    assert.deepEqual(calls, ['/api/history']);
    assert.equal(items.length, 1);
    assert.equal(items[0].question, '저장된 질문');
});

test('기록 하나를 ID로 조회하며 새 질문 API를 호출하지 않는다', async () => {
    const api = browser();
    const calls = [];
    const item = await api.getHistoryItem(PUBLIC_ID, async url => {
        calls.push(url);
        return response({ question: '저장된 질문', result: { answer: '저장된 답변' } });
    });
    assert.deepEqual(calls, ['/api/history/' + PUBLIC_ID]);
    assert.equal(item.result.answer, '저장된 답변');
});

test('잘못된 기록 ID는 네트워크 요청 전에 거부한다', async () => {
    const api = browser();
    let called = false;
    await assert.rejects(
        api.getHistoryItem('../api/ask', async () => { called = true; }),
        /기록 ID/,
    );
    assert.equal(called, false);
});

test('목록 API 오류는 서버의 설명을 유지한다', async () => {
    const api = browser();
    await assert.rejects(
        api.listHistory(async () => response({ detail: 'DB 연결 실패' }, false)),
        /DB 연결 실패/,
    );
});

test('잘못된 목록과 상세 응답 형식을 거부한다', async () => {
    const api = browser();
    await assert.rejects(api.listHistory(async () => response({ items: [] })), /목록 형식/);
    await assert.rejects(
        api.getHistoryItem(PUBLIC_ID, async () => response({ question: '답변 누락' })),
        /답변 형식/,
    );
});

test('날짜가 없거나 잘못됐으면 미확인으로 표시한다', () => {
    const api = browser();
    assert.equal(api.formatDate(null), '날짜 미확인');
    assert.equal(api.formatDate('not-a-date'), '날짜 미확인');
    assert.notEqual(api.formatDate('2026-12-16T06:18:51+00:00'), '날짜 미확인');
});

test('실제 HTTP 서버에서 목록과 상세를 GET으로 조회한다', async t => {
    const http = require('node:http');
    const api = browser();
    const calls = [];
    const server = http.createServer((request, reply) => {
        calls.push({ method: request.method, url: request.url });
        reply.setHeader('Content-Type', 'application/json; charset=utf-8');
        if (request.method === 'GET' && request.url === '/api/history') {
            reply.end(JSON.stringify([{ id: PUBLIC_ID, question: 'HTTP 저장 질문' }]));
        } else if (request.method === 'GET' && request.url === '/api/history/' + PUBLIC_ID) {
            reply.end(JSON.stringify({ question: 'HTTP 저장 질문', result: { answer: 'HTTP 저장 답변' } }));
        } else {
            reply.statusCode = 404;
            reply.end(JSON.stringify({ detail: '허용하지 않는 경로' }));
        }
    });
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    t.after(() => new Promise(resolve => server.close(resolve)));

    const baseUrl = 'http://127.0.0.1:' + server.address().port;
    const httpFetch = url => fetch(baseUrl + url);
    const items = await api.listHistory(httpFetch);
    const item = await api.getHistoryItem(PUBLIC_ID, httpFetch);

    assert.equal(items[0].question, 'HTTP 저장 질문');
    assert.equal(item.result.answer, 'HTTP 저장 답변');
    assert.deepEqual(calls, [
        { method: 'GET', url: '/api/history' },
        { method: 'GET', url: '/api/history/' + PUBLIC_ID },
    ]);
});
