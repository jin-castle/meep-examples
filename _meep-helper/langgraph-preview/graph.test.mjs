import test from 'node:test';
import assert from 'node:assert/strict';
import { answer, questionLimit } from '../answer.mjs';
import { ask } from './graph.mjs';

const gridEnglish = 'Why did the reflection change when I doubled the resolution?';
const gridKorean = '해상도를 두 배로 높였는데 왜 반사율이 달라지나요?';
const dftKorean = '1,550 nm DFT 전기장 그림에서 밝은 부분은 무엇인가요?';
const powerKorean = '투과율과 반사율은 결과 표에서 어떻게 읽나요?';
const originalAnswers = [
  'How far apart are points on the 50 px/µm grid?',
  gridEnglish,
  gridKorean,
  'Why is there a bright band in the field image?',
  dftKorean,
  'The pulse has passed. Can I shorten the run time?',
  powerKorean,
  'Is the 0.000727% the actual reflection of a real chip?',
  'Is transmission above 100% gain?',
  'Where is the light source in the layout?',
  'How do I read the DFT field plot and the transmission?',
];

test('matches the prior helper for all 11 answerable cases, including every source and tutorial link', async () => {
  for (const question of originalAnswers) {
    const baseline = answer(question);
    const preview = await ask({ question });
    assert.equal(preview.status, 'answer', question);
    assert.equal(preview.language, baseline.language, question);
    assert.deepEqual(preview.sections, baseline.sections, question);
    assert.deepEqual(preview.meta, { searches: 1, rewritten: false }, question);
  }
});

test('preserves non-answer behavior for every input in the twelfth original case', async () => {
  const unrelated = ['How does density-functional theory (DFT) work?', 'VASP DFT 해상도', 'How do I bake bread?', 'xdft'];
  const malformed = ['', 'A'.repeat(questionLimit + 1)];
  for (const question of [...unrelated, ...malformed]) {
    const result = await ask({ question });
    assert.equal(result.status, 'clarify', question);
    assert.deepEqual(result.sections, answer(question).sections, question);
    assert.equal(result.meta.searches, unrelated.includes(question) ? 2 : 0, question);
  }
});

test('English follow-up recovers the reflection reference from the grid question', async () => {
  const question = 'Why did it get smaller at 50?';
  assert.deepEqual(answer(question).sections, []);
  const parent = await ask({ question: gridEnglish });
  const result = await ask({ question, context: parent.context });
  assert.equal(result.sections[0].id, 'convergence');
  assert.match(result.sections[0].check, /R_mode.*1,550 nm/);
  assert.deepEqual(result.context.metrics, ['reflection']);
  assert.deepEqual(result.meta, { searches: 1, rewritten: false, usedContext: true });
});

test('Korean follow-up carries a prior grid/reflection question forward', async () => {
  const question = '50으로 올렸는데 왜 값이 더 작아졌어요?';
  assert.deepEqual(answer(question).sections, []);
  const parent = await ask({ question: gridKorean });
  const result = await ask({ question, context: parent.context });
  assert.equal(result.language, 'ko');
  assert.equal(result.sections[0].id, 'convergence');
  assert.equal(result.meta.usedContext, true);
});

test('the DFT follow-up stays on what the bright area represents', async () => {
  const question = '밝은 부분은 전력인가요?';
  assert.equal(answer(question).sections[0].id, 'power');
  const parent = await ask({ question: dftKorean });
  const result = await ask({ question, context: parent.context });
  assert.equal(result.sections[0].id, 'dft');
  assert.match(result.sections[0].answer, /\|Ey\|/);
  assert.equal(result.meta.usedContext, true);
});

test('disambiguates two metrics, then asks for the run change and uses the reply', async () => {
  const parent = await ask({ question: powerKorean });
  const first = await ask({ question: '그 값이 왜 줄었어요?', context: parent.context });
  assert.equal(first.status, 'clarify');
  assert.match(first.message, /투과율\(T_mode\).*반사율\(R_mode\)/);
  assert.deepEqual(first.sections, []);
  assert.deepEqual(first.meta, { searches: 2, rewritten: true });

  const second = await ask({ question: '반사율이요', context: first.context });
  assert.equal(second.status, 'clarify');
  assert.match(second.message, /어떤 설정/);
  const stillAmbiguous = await ask({ question: '50으로 올렸어요', context: second.context });
  assert.equal(stillAmbiguous.status, 'clarify');
  assert.match(stillAmbiguous.message, /어떤 설정/);
  const third = await ask({ question: '해상도를 50으로 올렸어요', context: stillAmbiguous.context });
  assert.equal(third.status, 'answer');
  assert.equal(third.sections[0].id, 'convergence');
  assert.deepEqual(third.context.metrics, ['reflection']);
  assert.equal(third.meta.usedContext, true);
});

test('one reworded search recovers a citation when the first lookup finds no topic', async () => {
  const question = 'What does the returning fraction mean?';
  assert.deepEqual(answer(question).sections, []);
  const result = await ask({ question });
  assert.equal(result.status, 'answer');
  assert.equal(result.sections[0].id, 'power');
  assert.match(result.sections[0].sources[0].url, /^https:\/\/github\.com\/NanoComp\/meep\/blob\/[a-f\d]{40}\/doc\/docs\//);
  assert.deepEqual(result.meta, { searches: 2, rewritten: true });
});

test('the search stops after one retry when it still lacks relevant evidence', async () => {
  const result = await ask({ question: 'How should I compute sidewall roughness loss?' });
  assert.equal(result.status, 'clarify');
  assert.deepEqual(result.sections, []);
  assert.match(result.message, /Meep documentation/);
  assert.deepEqual(result.meta, { searches: 2, rewritten: true });
});

test('clearing context keeps an independent follow-up from inheriting another chat', async () => {
  const first = await ask({ question: gridEnglish });
  assert.ok(first.context.topic);
  const result = await ask({ question: 'Why did it get smaller at 50?' });
  assert.equal(result.status, 'clarify');
  assert.deepEqual(result.context, {});
});

test('explicit new subjects and out-of-scope questions do not reuse the old answer', async () => {
  const first = await ask({ question: gridEnglish });
  const layout = await ask({ question: 'Where is the light source in that layout?', context: first.context });
  assert.equal(layout.sections[0].id, 'source');
  assert.deepEqual(layout.context.metrics, []);
  const unrelated = await ask({ question: 'What about density-functional theory (DFT)?', context: first.context });
  assert.equal(unrelated.status, 'clarify');
  assert.deepEqual(unrelated.sections, []);
  const unrelatedReference = await ask({ question: 'Does it rain tomorrow?', context: first.context });
  assert.equal(unrelatedReference.status, 'clarify');
  assert.deepEqual(unrelatedReference.sections, []);
});

test('beginner recommendations put the wavelength formula and calculation before the tutorial setting', async () => {
  for (const question of ['해상도는 몇 정도가 적당?', '해상도는 얼마가 적당해?', 'What resolution should I use?']) {
    assert.equal(answer(question).sections[0].id, 'grid');
    const result = await ask({ question });
    const [section] = result.sections;
    assert.equal(result.status, 'answer');
    assert.match(section.answer.split('\n\n')[0], /^.*(?:최소 해상도|minimum resolution) = 8 × n_max ÷ λ₀/);
    assert.match(section.answer.split('\n\n')[2], /8 × 3\.48 ÷ 1\.55 ≈ 17\.96 px\/µm.*18 px\/µm/);
    assert.match(section.answer, /resolution = 50/);
    assert.match(section.answer, /25 px\/µm/);
    assert.match(section.answer, /70 px\/µm/);
    assert.match(section.check, /1,550 nm/);
    assert.match(section.sources[0].url, /\/FAQ\.md#L381-L390$/);
    assert.match(section.lesson.url, /#optional-check-for-a-small-reflection$/);
  }
});

test('a definition question keeps the plain-language definition', async () => {
  const question = '격자 해상도가 뭐예요?';
  const result = await ask({ question });
  assert.deepEqual(result.sections, answer(question).sections);
  assert.match(result.sections[0].title, /해상도란/);
});

test('another model gets the FAQ starting rule and retains that scope in follow-ups', async () => {
  const initial = await ask({ question: '내 3D 모델에서 해상도는 얼마가 적당해?' });
  assert.match(initial.sections[0].answer, /8개 이상/);
  assert.doesNotMatch(initial.sections[0].answer, /50 px/);
  assert.match(initial.sections[0].sources[0].url, /\/FAQ\.md#L436-L439$/);
  const followup = await ask({ question: '그럼 50이면 충분해?', context: initial.context });
  assert.equal(followup.sections[0].title, initial.sections[0].title);
  const tutorialAgain = await ask({ question: '이 실습 해상도는 얼마가 적당해?', context: followup.context });
  assert.match(tutorialAgain.sections[0].answer, /resolution = 50/);
});

test('an abbreviated grid follow-up works without taking over other Meep settings', async () => {
  const tutorial = await ask({ question: '해상도는 얼마가 적당해?' });
  const followup = await ask({ question: '50이면 충분해?', context: tutorial.context });
  assert.match(followup.sections[0].answer, /50이면 충분/);
  const otherModel = await ask({ question: '그럼 3D는?', context: tutorial.context });
  assert.match(otherModel.sections[0].answer, /8개 이상/);
  const runtime = await ask({ question: '그럼 실행 시간은 얼마나 잡아야 해?', context: tutorial.context });
  assert.equal(runtime.sections[0].id, 'time');
  const spectral = await ask({ question: '스펙트럼 해상도는 어느 정도가 적당해?', context: tutorial.context });
  assert.ok(spectral.sections.every(section => !section.answer.includes('resolution = 50')));
});

test('tutorial adequacy distinguishes propagation from weak reflection and shows the wavelength calculation', async () => {
  const first = await ask({ question: '해상도는 얼마가 적당해?' });
  const result = await ask({ question: '50이면 충분해?', context: first.context });
  const [section] = result.sections;
  assert.match(section.answer, /투과율이 약 100%.*50이면 충분.*반사.*70 px\/µm/);
  assert.notEqual(section.answer, first.sections[0].answer);
  assert.match(section.answer, /1,550 nm.*3\.48.*17\.96 px\/µm.*20 nm.*22\.27칸/);
  assert.deepEqual(section.sources.map(source => new URL(source.url).hash), ['#L381-L390', '#L436-L439']);
  assert.ok(section.lesson);
  assert.equal((await ask({ question: '50이면 충분해?' })).status, 'clarify');
});

test('the exact 3D follow-up scopes the answer and retains facts supplied over multiple turns', async () => {
  const tutorial = await ask({ question: '해상도는 얼마가 적당해?' });
  const custom = await ask({ question: '내 3D 모델도 50이면 돼?', context: tutorial.context });
  const [section] = custom.sections;
  assert.equal(custom.context.resolutionScope, 'general');
  assert.match(section.answer, /^파장 기준 최소 해상도 = 8 × n_max ÷ λ₀.*8개 이상.*50 px\/µm.*20 nm.*최단 진공 파장.*최소 구조 치수/s);
  assert.doesNotMatch(section.answer, /1,550|약 100%|70 px/);
  assert.equal(section.lesson, undefined);

  const supplied = await ask({ question: '1,550 nm, n=3.48, 최소 간격 40 nm, 반사율을 보고 싶어.', context: custom.context });
  assert.deepEqual(supplied.context.gridInputs, { candidate: 50, wavelength: 1.55, index: 3.48, feature: 0.04 });
  assert.match(supplied.sections[0].answer, /40 nm 구조에는 약 2칸/);
  assert.match(supplied.sections[0].check, /작은 반사율.*허용 오차/);
  assert.doesNotMatch(supplied.sections[0].answer, /다음 정보/);

  const convergence = await ask({ question: '그러면 수렴했는지는 어떻게 확인해요?', context: supplied.context });
  assert.equal(convergence.sections[0].id, 'convergence');
  assert.match(convergence.sections[0].answer, /두 배.*허용 오차/);
  assert.equal(convergence.sections[0].lesson, undefined);
  assert.deepEqual(convergence.context.gridInputs, supplied.context.gridInputs);

  const other = await ask({ question: '다른 3D 모델은 50이면 충분해?', context: convergence.context });
  assert.deepEqual(other.context.gridInputs, { candidate: 50 });
  assert.doesNotMatch(other.sections[0].answer, /3\.48|40 nm/);
});

test('uses the shortest wavelength in a band and evaluates geometry separately', async () => {
  const finiteGap = await ask({ question: 'For my 3D model at 1.55 to 1.31 µm with n=3.48 and a .04 µm gap, is 50 px/µm enough for reflection?' });
  assert.deepEqual(finiteGap.context.gridInputs, { wavelength: 1.31, index: 3.48, feature: 0.04, candidate: 50 });
  assert.match(finiteGap.sections[0].answer, /1,310 nm.*21\.25 px\/µm.*18\.82 cells.*40 nm feature spans about 2 cells/);

  const low = await ask({ question: 'Is 10 px/µm enough at 450 nm, n=2, for my 3D model?' });
  assert.match(low.sections[0].answer, /450 nm.*35\.56 px\/µm.*2\.25 cells.*falls below/);

  const metal = await ask({ question: 'For my 3D metal model at 500 nm and n=1.4, is 50 px/µm enough?' });
  assert.match(metal.sections[0].answer, /skin depth/);
  assert.doesNotMatch(metal.sections[0].answer, /minimum resolution =|calculation is/);

  const formulaOnly = await ask({ question: '최소 해상도 공식이 뭐야?' });
  assert.match(formulaOnly.sections[0].answer, /^파장 기준 최소 해상도 = 8 × n_max ÷ λ₀/);
  assert.doesNotMatch(formulaOnly.sections[0].answer, /1,550 nm|50 px/);
});

test('uses Vault concept aliases and follows the measurement relationships', async () => {
  const rule = await ask({ question: '파장당 격자 수는 어떻게 정해?' });
  assert.match(rule.sections[0].answer, /8개 이상/);
  const mode = await ask({ question: '모드 분해가 뭐예요?' });
  assert.match(mode.sections[0].answer, /크기를 제곱.*전력/);
  assert.ok(mode.sections[0].sources.some(source => source.url.includes('/Mode_Decomposition.md')));
  const flux = await ask({ question: 'Flux 스펙트럼과 모드 분해는 어떻게 다른가요?' });
  assert.equal(flux.sections[0].id, 'flux');
  assert.match(flux.sections[0].answer, /통과하는 순 전력.*선택한 모드/);

  const field = await ask({ question: dftKorean });
  const power = await ask({ question: '밝은 부분은 전력인가요?', context: field.context });
  assert.match(power.sections[0].answer, /^아니요.*\|Ey\|.*T_mode와 R_mode/);
  assert.equal(power.sections[0].sources.length, 3);

  const both = await ask({ question: powerKorean });
  const reflection = await ask({ question: '그럼 반사율은?', context: both.context });
  assert.match(reflection.sections[0].answer, /R_mode.*뒤로 돌아오는.*앞으로 진행/);
  assert.doesNotMatch(reflection.sections[0].answer, /T_mode/);
});
