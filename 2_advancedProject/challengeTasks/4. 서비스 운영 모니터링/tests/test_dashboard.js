import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const html = readFileSync(new URL('../dashboard.html', import.meta.url), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const context = {};
vm.runInNewContext(script.split('async function refresh')[0], context);

test('완료 시각은 저장된 UTC 값을 UTC+9로 변환해 표시한다', () => {
  assert.equal(
    context.formatFinishedAt('2026-12-16T00:00:01+00:00'),
    '2026-12-16 09:00:01',
  );
  assert.equal(
    context.formatFinishedAt('2026-12-17T08:26:24.760606+00:00'),
    '2026-12-17 17:26:24',
  );
  assert.match(html, /완료 시각\(UTC\+9\)/);
});

test('완료 시각이 없거나 잘못된 경우에는 빈 날짜 대신 대시를 표시한다', () => {
  assert.equal(context.formatFinishedAt(null), '—');
  assert.equal(context.formatFinishedAt(''), '—');
  assert.equal(context.formatFinishedAt('invalid-date'), '—');
});
