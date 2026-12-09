const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'ui', 'conversation_session.js'), 'utf8');

function browser({ blocked = false } = {}) {
    const values = new Map();
    let sequence = 0;
    const context = {
        crypto: { randomUUID: () => `uuid-${++sequence}` },
        localStorage: {
            getItem: key => {
                if (blocked) throw new Error('blocked');
                return values.get(key) || null;
            },
            setItem: (key, value) => {
                if (blocked) throw new Error('blocked');
                values.set(key, value);
            },
            removeItem: key => {
                if (blocked) throw new Error('blocked');
                values.delete(key);
            },
        },
    };
    context.globalThis = context;
    vm.createContext(context);
    vm.runInContext(source, context);
    return context;
}

test('같은 브라우저는 저장된 session_id를 재사용한다', () => {
    const context = browser();
    const api = context.VeriFiveConversation;
    assert.equal(api.getSessionId(), 'uuid-1');
    assert.equal(api.getSessionId(), 'uuid-1');
});

test('새 대화로 바꾸면 다른 session_id가 발급된다', () => {
    const context = browser();
    const api = context.VeriFiveConversation;
    assert.equal(api.getSessionId(), 'uuid-1');
    assert.equal(api.resetSessionId(), 'uuid-2');
    assert.equal(api.getSessionId(), 'uuid-2');
});

test('localStorage가 막혀도 페이지 내 세션은 유지된다', () => {
    const context = browser({ blocked: true });
    const api = context.VeriFiveConversation;
    assert.equal(api.getSessionId(), 'uuid-1');
    assert.equal(api.getSessionId(), 'uuid-1');
    assert.equal(api.resetSessionId(), 'uuid-2');
});
