/* VeriFive 기존 결과 모달 UI에 대화 세션 ID를 더하는 독립 스크립트. */
(function attachConversationSession(global) {
    'use strict';

    const STORAGE_KEY = 'verifive.conversation.session_id.v1';
    let volatileSessionId = null;

    function createSessionId() {
        if (global.crypto && typeof global.crypto.randomUUID === 'function') {
            return global.crypto.randomUUID();
        }
        const random = Math.random().toString(36).slice(2, 12);
        return 'session-' + Date.now().toString(36) + '-' + random;
    }

    function saveSessionId(sessionId) {
        volatileSessionId = sessionId;
        try {
            global.localStorage.setItem(STORAGE_KEY, sessionId);
        } catch (_) {
            // localStorage가 막힌 환경에서도 페이지가 유지되는 동안은 같은 세션 사용
        }
        return sessionId;
    }

    function getSessionId() {
        try {
            const saved = global.localStorage.getItem(STORAGE_KEY);
            if (saved) return saveSessionId(saved);
        } catch (_) {
            // 아래 volatile 값으로 계속 동작
        }
        return volatileSessionId || saveSessionId(createSessionId());
    }

    function resetSessionId() {
        volatileSessionId = null;
        try {
            global.localStorage.removeItem(STORAGE_KEY);
        } catch (_) {
            // 저장소 접근 실패 시에도 새 세션은 생성
        }
        return getSessionId();
    }

    global.VeriFiveConversation = Object.freeze({
        getSessionId,
        resetSessionId,
        createSessionId,
    });
})(typeof window !== 'undefined' ? window : globalThis);
