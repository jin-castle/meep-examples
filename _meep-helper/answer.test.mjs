import test from 'node:test';
import assert from 'node:assert/strict';
import { answer, questionLimit } from './answer.mjs';

const cases = [
  ['How far apart are points on the 50 px/µm grid?', 'grid', /20 nm/, 'Python_Tutorials/Basics.md'],
  ['Why did the reflection change when I doubled the resolution?', 'convergence', /tolerance/, 'FAQ.md'],
  ['해상도를 두 배로 높였는데 왜 반사율이 달라지나요?', 'convergence', /허용 오차/, 'FAQ.md'],
  ['Why is there a bright band in the field image?', 'dft', /\|Ey\|/, 'Python_User_Interface.md'],
  ['1,550 nm DFT 전기장 그림에서 밝은 부분은 무엇인가요?', 'dft', /주파수/, 'Python_User_Interface.md'],
  ['The pulse has passed. Can I shorten the run time?', 'time', /too early/, 'FAQ.md'],
  ['투과율과 반사율은 결과 표에서 어떻게 읽나요?', 'power', /같은 기준/, 'Mode_Decomposition.md'],
  ['Is the 0.000727% the actual reflection of a real chip?', 'baseline', /2D/, 'FAQ.md'],
  ['Is transmission above 100% gain?', 'baseline', /numerical error/, 'FAQ.md'],
  ['Where is the light source in the layout?', 'source', /−5 µm/, 'Python_User_Interface.md'],
];

for (const [question, topic, excerpt, file] of cases) {
  test(question, () => {
    const result = answer(question);
    assert.equal(result.language, /[가-힣]/.test(question) ? 'ko' : 'en');
    const [first] = result.sections;
    assert.equal(first.id, topic);
    assert.match(first.answer, excerpt);
    assert.ok(first.sources.some(source => source.url.includes(file)));
    assert.ok(first.sources.every(source => source.url.startsWith('https://github.com/NanoComp/meep/blob/da896e5cb4952d44e52f697e56c70262320f908c/')));
    assert.match(first.lesson.url, /^https:\/\/materialagenteer\.tistory\.com\/1#/);
  });
}

test('Combines two relevant explanations', () => {
  const result = answer('How do I read the DFT field plot and the transmission?');
  assert.deepEqual(result.sections.map(section => section.id), ['dft', 'power']);
});

test('Does not invent answers for unrelated questions', () => {
  for (const question of ['How does density-functional theory (DFT) work?', 'VASP DFT 해상도', 'How do I bake bread?', 'xdft', '', 'A'.repeat(questionLimit + 1)]) {
    assert.deepEqual(answer(question).sections, []);
  }
});
