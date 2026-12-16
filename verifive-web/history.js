/* 저장된 질문·답변 조회 API와 브라우저 표시 형식을 담당하는 독립 스크립트. */
(function attachVeriFiveHistory(global) {
    'use strict';

    const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

    async function parseResponse(response) {
        let data = null;
        try { data = await response.json(); } catch (_) { /* JSON이 아닌 오류 응답 */ }
        if (!response.ok) {
            const detail = data && data.detail;
            throw new Error(typeof detail === 'string' ? detail : '기록을 불러오지 못했습니다.');
        }
        return data;
    }

    async function listHistory(fetchImpl) {
        const fetcher = fetchImpl || global.fetch.bind(global);
        const items = await parseResponse(await fetcher('/api/history'));
        if (!Array.isArray(items)) throw new Error('기록 목록 형식이 올바르지 않습니다.');
        return items;
    }

    async function getHistoryItem(publicId, fetchImpl) {
        if (!UUID_PATTERN.test(String(publicId || ''))) {
            throw new Error('기록 ID가 올바르지 않습니다.');
        }
        const fetcher = fetchImpl || global.fetch.bind(global);
        const item = await parseResponse(await fetcher('/api/history/' + encodeURIComponent(publicId)));
        if (!item || typeof item !== 'object' || !item.result || typeof item.result !== 'object') {
            throw new Error('저장된 답변 형식이 올바르지 않습니다.');
        }
        return item;
    }

    function formatDate(value) {
        if (!value) return '날짜 미확인';
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? '날짜 미확인' : date.toLocaleString('ko-KR');
    }

    global.VeriFiveHistory = Object.freeze({
        listHistory,
        getHistoryItem,
        formatDate,
    });
})(typeof window !== 'undefined' ? window : globalThis);
