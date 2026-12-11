import { answer } from './answer.mjs';
import { explanationInput, explanationRules } from './explain.mjs';
import { version } from './knowledge.mjs';

const copy = {
  en: {
    switchTo: '한국어', intro: 'Ask about the silicon waveguide simulation. Each explanation links to the official Meep docs.',
    back: 'Back to the waveguide tutorial', ask: 'Ask a question', question: 'Your question', submit: 'Ask Meep Helper',
    scope: `Searches selected sections of the Meep ${version} docs. Questions stay in your browser.`,
    examplesLabel: 'Example questions', results: 'Answer', ready: 'Answer ready.',
    next: 'Check in the notebook', sources: 'Official Meep documentation', reference: 'Tutorial reference',
    unknown: 'I couldn’t find a supported answer in the selected Meep sections.',
    narrow: 'Try a question about the spatial grid, the DFT field plot, transmission and reflection, or the source and monitors.',
    examples: [
      ['Grid resolution', 'Why did the reflection change when I doubled the resolution?'],
      ['DFT field', 'What does the DFT field plot at 1,550 nm show?'],
      ['Transmission & reflection', 'How should I read the transmission and reflection percentages?'],
    ],
  },
  ko: {
    switchTo: 'English', intro: '실리콘 도파로 시뮬레이션에 대해 질문해 보세요. 답변에서 Meep 공식 문서를 바로 열 수 있습니다.',
    back: '도파로 실습으로 돌아가기', ask: '질문하기', question: '궁금한 점', submit: 'Meep Helper에 질문하기',
    scope: `Meep ${version} 공식 문서의 관련 절을 검색합니다. 질문은 브라우저 안에서 처리됩니다.`,
    examplesLabel: '예시 질문', results: '답변', ready: '답변이 표시되었습니다.',
    next: '노트북에서 확인하기', sources: 'Meep 공식 문서', reference: '실습 글 근거',
    unknown: '검색한 Meep 공식 문서에서 이 질문에 답할 근거를 찾지 못했습니다.',
    narrow: '격자 해상도, DFT 전기장 그림, 투과·반사 또는 광원과 모니터를 질문해 보세요.',
    examples: [
      ['격자 해상도', '해상도를 두 배로 높였는데 왜 반사율이 달라지나요?'],
      ['DFT 전기장', '1,550 nm DFT 전기장 그림에서 밝은 부분은 무엇인가요?'],
      ['투과·반사', '투과율과 반사율은 결과 표에서 어떻게 읽나요?'],
    ],
  },
};

const element = id => document.getElementById(id);
const create = (tag, text) => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};
const link = ({ name, url }) => {
  const anchor = create('a', name);
  anchor.href = url;
  return anchor;
};

const form = element('ask');
const input = element('question');
const results = element('results');
let uiLanguage = new URLSearchParams(location.search).get('lang') === 'ko' ? 'ko' : 'en';
let lastQuestion = '';
const modelOptions = {
  expectedInputs: [{ type: 'text', languages: ['en'] }],
  expectedOutputs: [{ type: 'text', languages: ['en'] }],
};
const model = globalThis.LanguageModel;

async function addLocalExplanation(question, sections) {
  if (!model) return;
  try {
    if (await model.availability(modelOptions) !== 'available' || question !== lastQuestion || results.lang !== 'en') return;
  } catch {
    return;
  }
  if (element('local-explanation')) return;

  const panel = create('article', '');
  panel.className = 'answer-card';
  panel.id = 'local-explanation';
  const button = create('button', 'Explain another way with on-device AI');
  button.type = 'button';
  const output = create('p', '');
  output.setAttribute('role', 'status');
  panel.append(button, output);
  results.append(panel);
  button.addEventListener('click', async () => {
    button.disabled = true;
    output.textContent = 'Preparing an explanation from the notes above…';
    let session;
    try {
      const signal = AbortSignal.timeout(20000);
      session = await model.create({ ...modelOptions, signal, initialPrompts: [{ role: 'system', content: explanationRules }] });
      const explanation = (await session.prompt(explanationInput(question, sections), { signal })).trim();
      if (!explanation || explanation.length > 850) throw new Error('Unexpected response length');
      output.textContent = explanation;
    } catch {
      output.textContent = 'The on-device explanation is unavailable. The cited answer above is ready to read.';
      button.disabled = false;
    } finally {
      session?.destroy();
    }
  });
}

function showAnswer() {
  const { language, sections } = answer(lastQuestion, uiLanguage);
  const labels = copy[language];
  results.lang = language;
  results.setAttribute('aria-label', labels.results);
  results.replaceChildren();
  if (!sections.length) {
    const card = create('article', '');
    card.className = 'answer-card';
    card.append(create('h2', labels.unknown), create('p', labels.narrow));
    results.append(card);
  }
  for (const section of sections) {
    const card = create('article', '');
    card.className = 'answer-card';
    const references = create('ul', '');
    for (const source of section.sources) {
      const entry = create('li', '');
      const sourceLink = link(source);
      sourceLink.lang = 'en';
      entry.append(sourceLink);
      references.append(entry);
    }
    card.append(create('h2', section.title), create('p', section.answer),
      create('h3', labels.next), create('p', section.check),
      create('h3', labels.sources), references,
      create('h3', labels.reference), link(section.lesson));
    results.append(card);
  }
  results.hidden = false;
  const status = element('status');
  status.lang = language;
  status.textContent = sections.length ? `${labels.ready} ${sections[0].title}` : labels.unknown;
  if (language === 'en' && sections.length) void addLocalExplanation(lastQuestion, sections);
}

function useLanguage() {
  const labels = copy[uiLanguage];
  document.documentElement.lang = uiLanguage;
  element('language').textContent = labels.switchTo;
  element('language').lang = uiLanguage === 'en' ? 'ko' : 'en';
  element('intro').textContent = labels.intro;
  element('lesson').textContent = labels.back;
  element('form-heading').textContent = labels.ask;
  element('prompt').textContent = labels.question;
  element('submit').textContent = labels.submit;
  element('scope').textContent = labels.scope;
  input.placeholder = labels.examples[0][1];

  const examples = element('examples');
  examples.setAttribute('aria-label', labels.examplesLabel);
  examples.replaceChildren(...labels.examples.map(([topic, question]) => {
    const button = create('button', topic);
    button.type = 'button';
    button.addEventListener('click', () => {
      input.value = question;
      form.requestSubmit();
    });
    return button;
  }));
  if (lastQuestion) showAnswer();
}

form.addEventListener('submit', event => {
  event.preventDefault();
  if (!input.value.trim()) return;
  lastQuestion = input.value.trim();
  showAnswer();
});
element('language').addEventListener('click', () => {
  uiLanguage = uiLanguage === 'en' ? 'ko' : 'en';
  useLanguage();
});
element('language').disabled = false;
element('submit').disabled = false;
useLanguage();
