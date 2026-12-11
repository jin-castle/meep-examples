const copy = {
  en: {
    open: 'Open Meep Helper', close: 'Close Meep Helper', launcher: 'Ask Meep Helper',
    subtitle: 'Meep 1.33.0 official docs', translate: '한국어',
    welcome: 'Hi! Ask me about the waveguide simulation, or pick a question to get started.',
    starterLabel: 'Example questions', conversation: 'Conversation', input: 'Your question',
    placeholder: 'Ask a question or follow up…', send: 'Send question', reset: 'New chat',
    local: 'Local preview · This tab remembers the conversation', browser: 'This conversation stays in your browser tab.',
    searching: 'Looking in the Meep docs…', error: 'Meep Helper couldn’t answer just now. Try again.',
    official: 'Official Meep documentation', lesson: 'Tutorial reference', check: 'Try in the notebook', modelCheck: 'Check your model',
    examples: [
      ['Grid resolution', 'What resolution should I use?'],
      ['DFT field', 'What does the DFT field plot at 1,550 nm show?'],
      ['Transmission & reflection', 'How do I read the transmission and reflection results?'],
    ],
    followups: {
      grid: ['Is 50 enough?', 'Is 50 enough?'],
      convergence: ['Ask how to verify convergence', 'How can I check if it has converged?'],
      dft: ['Ask about the bright band', 'What does that bright band mean?'],
      power: ['Ask why a value dropped', 'Why did that number drop?'],
    },
  },
  ko: {
    open: 'Meep Helper 열기', close: 'Meep Helper 닫기', launcher: 'Meep Helper에 질문하기',
    subtitle: 'Meep 1.33.0 공식 문서', translate: 'English',
    welcome: '안녕하세요! 도파로 시뮬레이션에 대해 묻거나 예시 질문을 골라 보세요.',
    starterLabel: '예시 질문', conversation: '대화', input: '궁금한 점',
    placeholder: '질문을 입력하세요…', send: '질문 보내기', reset: '새 대화',
    local: '로컬 미리보기 · 이 탭에서 대화가 이어져요', browser: '대화는 이 브라우저 탭에만 남아요.',
    searching: 'Meep 공식 문서에서 찾는 중…', error: 'Meep Helper가 응답을 완료하지 못했어요. 다시 보내 보세요.',
    official: 'Meep 공식 문서', lesson: '실습 글 근거', check: '노트북에서 확인하기', modelCheck: '내 모델에서 확인하기',
    examples: [
      ['격자 해상도', '해상도는 얼마가 적당해?'],
      ['DFT 전기장', '1,550 nm DFT 전기장 그림은 무엇을 보여 주나요?'],
      ['투과·반사', '투과율과 반사율은 결과 표에서 어떻게 읽나요?'],
    ],
    followups: {
      grid: ['50이면 충분해?', '50이면 충분해?'],
      convergence: ['수렴 확인 방법 이어 묻기', '그러면 수렴했는지는 어떻게 확인해요?'],
      dft: ['밝은 부분 이어 묻기', '그러면 밝은 띠는 무슨 뜻이에요?'],
      power: ['줄어든 값 이어 묻기', '그 값이 왜 줄었어요?'],
    },
  },
};

const id = name => document.getElementById(name);
const launcher = id('launcher');
const helper = id('helper');
const textbox = id('question');
const form = id('chat-form');
const conversation = id('conversation');
const transcript = id('transcript');
const query = new URLSearchParams(location.search);
const published = typeof MEEP_HELPER_STATIC !== 'undefined';
const embedded = published && query.get('embed') === '1';
let language = query.get('lang') === 'ko' ? 'ko' : 'en';
let context;
let request;
let turns = [];

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function sourceLink(source) {
  if (typeof source?.name !== 'string' || typeof source.url !== 'string') return null;
  let url;
  try {
    url = new URL(source.url);
  } catch {
    return null;
  }
  const official = url.hostname === 'github.com' && url.pathname.startsWith('/NanoComp/meep/');
  const docs = url.hostname === 'meep.readthedocs.io';
  const lesson = url.hostname === 'materialagenteer.tistory.com' && url.pathname === '/1';
  const lessonFiles = url.hostname === 'github.com' && url.pathname.startsWith('/jin-castle/meep-examples/');
  if (url.protocol !== 'https:' || url.username || url.password || url.port || !(official || docs || lesson || lessonFiles)) return null;
  const anchor = element('a', source.name);
  anchor.href = url.href;
  anchor.target = '_blank';
  anchor.rel = 'noopener noreferrer';
  return anchor;
}

function addSection(parent, section, labels) {
  const block = element('section', '', 'answer-section');
  block.append(element('h3', section.title), ...section.answer.split('\n\n').map(paragraph => element('p', paragraph)));
  if (section.check) {
    const check = element('p', '', 'answer-check');
    check.append(element('strong', (section.lesson ? labels.check : labels.modelCheck) + ' · '), document.createTextNode(section.check));
    block.append(check);
  }
  const links = (section.sources || []).map(sourceLink).filter(Boolean);
  if (links.length) {
    const list = element('ul', '', 'citation-list');
    for (const link of links) {
      const item = element('li');
      item.append(link);
      list.append(item);
    }
    block.append(element('h4', labels.official, 'citation-title'), list);
  }
  const lesson = sourceLink(section.lesson);
  if (lesson) {
    const reference = element('p', '', 'lesson-reference');
    reference.append(document.createTextNode(labels.lesson + ' · '), lesson);
    block.append(reference);
  }
  parent.append(block);
}

function renderTurn(turn) {
  const article = element('article', '', `message message-${turn.role}`);
  article.lang = turn.language;
  if (turn.role === 'user') {
    article.textContent = turn.question;
  } else if (turn.error) {
    article.classList.add('message-error');
    article.textContent = copy[turn.language].error;
  } else if (turn.reply.status === 'clarify') {
    article.append(element('p', turn.reply.message));
  } else {
    for (const section of turn.reply.sections) addSection(article, section, copy[turn.language]);
  }
  transcript.append(article);
  return article;
}

function scrollDown() {
  if (!helper.hidden) conversation.scrollTop = conversation.scrollHeight;
}

function showReply(article) {
  if (!article || helper.hidden) return;
  const start = article.getBoundingClientRect().top - conversation.getBoundingClientRect().top;
  const end = conversation.scrollHeight - conversation.clientHeight;
  conversation.scrollTop = Math.min(conversation.scrollTop + start - 10, end);
}

function setOpen(open, focus = true) {
  helper.hidden = !open;
  launcher.setAttribute('aria-expanded', String(open));
  launcher.setAttribute('aria-label', open ? copy[language].close : copy[language].open);
  if (open) {
    if (focus) id('helper-title').focus({ preventScroll: true });
    scrollDown();
  } else {
    if (focus) launcher.focus({ preventScroll: true });
  }
}

function quickQuestion([caption, question]) {
  const choice = element('button', caption, 'starter');
  choice.type = 'button';
  choice.disabled = Boolean(request);
  choice.addEventListener('click', () => {
    textbox.value = question;
    form.requestSubmit();
  });
  return choice;
}

function renderStarters() {
  const labels = copy[language];
  const starters = id('starters');
  const latest = turns.at(-1)?.reply;
  const followup = latest?.context?.resolutionScope === 'general' ? undefined : labels.followups[latest?.sections[0]?.id];
  starters.replaceChildren(...labels.examples.map(quickQuestion));
  id('followup')?.remove();
  if (!request && followup) {
    const next = element('div', '', 'starters');
    next.id = 'followup';
    next.append(quickQuestion(followup));
    transcript.after(next);
  }
}

function updateControls() {
  const active = Boolean(request);
  id('send').disabled = active;
  id('reset').disabled = !turns.length;
  id('pending-status').textContent = active ? copy[language].searching : '';
  renderStarters();
}

function setLanguage(next) {
  language = next;
  const labels = copy[language];
  helper.lang = language;
  launcher.lang = language;
  launcher.setAttribute('aria-label', helper.hidden ? labels.open : labels.close);
  id('launcher-hint').textContent = labels.launcher;
  id('close').setAttribute('aria-label', labels.close);
  id('helper-subtitle').textContent = labels.subtitle;
  id('translate').textContent = labels.translate;
  id('translate').lang = language === 'en' ? 'ko' : 'en';
  id('welcome').textContent = labels.welcome;
  id('starters').setAttribute('aria-label', labels.starterLabel);
  transcript.setAttribute('aria-label', labels.conversation);
  id('input-label').textContent = labels.input;
  textbox.placeholder = labels.placeholder;
  id('send').setAttribute('aria-label', labels.send);
  id('reset').textContent = labels.reset;
  id('local-note').textContent = published ? labels.browser : labels.local;
  updateControls();
}

async function getReply(input, signal) {
  if (published) {
    const { ask } = await import('../graph.mjs');
    return ask(input);
  }
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
    signal,
  });
  if (!response.ok) throw new Error('Unexpected reply status');
  return response.json();
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const question = textbox.value.trim();
  if (!question || request) return;
  const answerLanguage = /[가-힣]/.test(question) ? 'ko' : language;
  const active = new AbortController();
  request = active;
  const user = { role: 'user', question, language: answerLanguage };
  turns.push(user);
  renderTurn(user);
  textbox.value = '';
  updateControls();
  scrollDown();
  let answer;
  try {
    const reply = await getReply({ question, language: answerLanguage, context }, active.signal);
    if (!['answer', 'clarify'].includes(reply.status) || !Array.isArray(reply.sections)) throw new Error('Unexpected reply format');
    if (request !== active) return;
    context = reply.context;
    const turn = { role: 'helper', language: reply.language === 'ko' ? 'ko' : 'en', reply };
    turns.push(turn);
    answer = renderTurn(turn);
  } catch {
    if (request !== active) return;
    const turn = { role: 'helper', language: answerLanguage, error: true };
    turns.push(turn);
    answer = renderTurn(turn);
    if (!textbox.value) textbox.value = question;
  } finally {
    if (request === active) {
      request = undefined;
      updateControls();
      showReply(answer);
    }
  }
});

textbox.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault();
    form.requestSubmit();
  }
});
launcher.addEventListener('click', () => setOpen(helper.hidden));
id('close').addEventListener('click', () => setOpen(false));
id('translate').addEventListener('click', () => setLanguage(language === 'en' ? 'ko' : 'en'));
id('reset').addEventListener('click', () => {
  request?.abort();
  request = undefined;
  context = undefined;
  turns = [];
  transcript.replaceChildren();
  textbox.value = '';
  updateControls();
  textbox.focus();
  conversation.scrollTop = 0;
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !embedded && !helper.hidden) {
    event.preventDefault();
    setOpen(false);
  }
});

if (embedded) document.body.classList.add('embedded');
setLanguage(language);
launcher.disabled = false;
if (published) setOpen(true, false);
