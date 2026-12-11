import { Annotation, END, START, StateGraph } from '@langchain/langgraph';
import { answer as lookup, questionLimit } from '../answer.mjs';
import { passages } from '../knowledge.mjs';
import { generalConvergence, readGridInputs, resolutionRequest, resolutionSection } from './resolution-guide.mjs';
import { conceptAnswer } from './vault-graph.mjs';

const topicQueries = {
  grid: 'grid resolution grid spacing',
  convergence: 'convergence finer grid doubled the resolution',
  dft: 'DFT field image field plot',
  time: 'DFT run time until_after_sources',
  power: 'guided power',
  baseline: 'numerical error real chip',
  source: 'layout light source monitor',
};
const metricPattern = {
  transmission: /\b(t_mode|transmi(?:ssion|ttance|tted))\b|투과/i,
  reflection: /\b(r_mode|reflect(?:ion|ance|ed)|backward)\b|반사/i,
};
const metricsIn = question => Object.keys(metricPattern).filter(key => metricPattern[key].test(question));
const outOfScope = /density[\s-]+functional|밀도\s*범함수|전자\s*구조|kohn[\s-]+sham|\b(?:vasp|quantum espresso)\b/i;
const reference = /\b(?:what about|and at|and if|that|it|those|same|the (?:number|value|bright (?:band|part|area)))\b|그\s*(?:럼|러면|값|수치|그림|부분|건|게)|아까|이\s*수치|밝은\s*(?:부분|영역|띠)/i;
const continuationCue = /\b(?:number|value|mean(?:s|ing)?|show(?:s|ing)?|measure(?:d|ment)?|power|check|converg\w*|bright|colou?r|percent)\b|수치|의미|뜻|밝|색|측정|전력|확인|수렴|퍼센트|해석/i;
const changed = /\b(?:drop|dropped|smaller|lower|changed?|decrease[ds]?)\b|줄[었어]|낮아|작아|바뀌|달라/i;
const gridChange = /(?:\b(?:25|50|70)\b|해상도|\bresolution\b).*(?:올[렸리]|높[였이]|줄[였이]|바꿨)|\b(?:at|to)\s*(?:25|50|70)\b|\b(?:finer|coarser)\s+(?:grid|mesh)\b/i;
const reply = /^(?:the\s+)?(?:t_mode|r_mode|transmission|reflection|reflectance|transmittance|투과(?:율)?(?:이요|요|입니다)?|반사(?:율)?(?:이요|요|입니다)?)[.!?\s]*$/i;
const retryTerms = [
  [/\b(?:returning fraction|fraction that comes back|bounce(?:s|d)? back)\b|되돌아오는\s*비율/i, 'reflection r_mode'],
  [/\b(?:mesh pitch|distance between (?:adjacent )?(?:mesh|sample) points)\b|계산점\s*간격/i, 'resolution grid spacing'],
  [/\b(?:one[- ]wavelength (?:picture|snapshot)|frequency-domain snapshot)\b|한\s*파장(?:만)?의\s*그림/i, 'DFT field plot'],
  [/\b(?:virtual measurement lines?|where it measures)\b|가상\s*측정선/i, 'layout monitor'],
];

const State = Annotation.Root({
  question: Annotation(),
  language: Annotation(),
  context: Annotation(),
  query: Annotation(),
  searches: Annotation(),
  rewritten: Annotation(),
  sections: Annotation(),
  ambiguity: Annotation(),
  metrics: Annotation(),
  usedContext: Annotation(),
  resolutionScope: Annotation(),
  gridInputs: Annotation(),
  response: Annotation(),
});

function readContext(context) {
  const topic = context?.topic === 'flux' ? 'flux' : passages.find(passage => passage.id === context?.topic)?.id;
  const metrics = Object.keys(metricPattern).filter(key =>
    Array.isArray(context?.metrics) && context.metrics.includes(key));
  const pending = { metric: 2, condition: 1 };
  const resolutionScope = ['grid', 'convergence'].includes(topic) && context?.resolutionScope === 'general' ? 'general' : undefined;
  return {
    topic, metrics, pending: pending[context?.pending] === metrics.length ? context.pending : undefined, resolutionScope,
    gridInputs: resolutionScope === 'general' ? readGridInputs(context.gridInputs) : {},
  };
}

function resolveContext({ question, context }) {
  const namedMetrics = metricsIn(question);
  const resolution = outOfScope.test(question) ? undefined : resolutionRequest(question, context);
  if (resolution) {
    return {
      query: question,
      resolutionScope: resolution.scope,
      gridInputs: resolution.inputs,
      metrics: namedMetrics.length ? namedMetrics : resolution.scope === context.resolutionScope ? context.metrics : [],
    };
  }
  const isGridChange = gridChange.test(question);
  const isReference = reference.test(question) || isGridChange;
  const isReply = context.pending === 'metric' && reply.test(question) && namedMetrics.length === 1;
  const namesNewTopic = /\b(?:dft|layout|resolution|run time|monitor)\b|해상도|푸리에|광원|실행 시간/i.test(question);
  const usesContext = Boolean(context.topic && (isReference || isReply) && !outOfScope.test(question));
  const carryMetrics = usesContext && (!namesNewTopic || isGridChange);
  const metrics = namedMetrics.length ? namedMetrics : carryMetrics ? context.metrics : [];
  const changedValue = (usesContext && (isGridChange || changed.test(question))) || isReply;
  const knownGrid = ['grid', 'convergence'].includes(context.topic);
  const namedGrid = /\b(?:grid|mesh|resolution)\b|해상도|격자/.test(question.toLowerCase());

  if (changedValue && metrics.length === 2 && !namedMetrics.length) {
    return { query: question, metrics, ambiguity: 'metric' };
  }
  if (changedValue && metrics.length === 1 && (knownGrid || (isGridChange && namedGrid))) {
    return { query: `${topicQueries.convergence} ${metrics[0]} ${question}`, metrics, usedContext: true };
  }
  if (changedValue && metrics.length === 1) {
    return { query: question, metrics, ambiguity: 'condition' };
  }
  const continuesTopic = isGridChange || changed.test(question) || continuationCue.test(question);
  if (usesContext && continuesTopic && !namedMetrics.length && !namesNewTopic && topicQueries[context.topic]) {
    return { query: `${topicQueries[context.topic]} ${metrics.join(' ')} ${question}`, metrics, usedContext: true };
  }
  return { query: question, metrics };
}

function search(state) {
  if (outOfScope.test(state.question)) return { sections: [], searches: state.searches + 1 };
  if (state.resolutionScope) {
    const section = resolutionSection({ scope: state.resolutionScope, inputs: state.gridInputs }, state.language, state.metrics);
    return { sections: [section], searches: state.searches + 1 };
  }
  const concept = !state.ambiguity && conceptAnswer(state);
  if (concept) return { sections: [concept], searches: state.searches + 1 };
  const { sections } = lookup(state.query.slice(0, questionLimit), state.language);
  const customConvergence = state.context.resolutionScope === 'general'
    && !/\b(?:this|the) (?:lesson|tutorial|notebook)\b|이\s*(?:실습|글|노트북|예제)/i.test(state.question)
    && (sections[0]?.id === 'convergence' || /\b(?:converged|check convergence)\b|수렴.*(?:확인|어떻게)/i.test(state.question));
  if (!state.ambiguity && customConvergence) {
    return {
      sections: [generalConvergence(state.language)],
      resolutionScope: 'general',
      gridInputs: state.context.gridInputs,
      searches: state.searches + 1,
    };
  }
  return { sections, searches: state.searches + 1 };
}

function rewrite({ question, query }) {
  const alternateTerms = retryTerms.flatMap(([pattern, terms]) => pattern.test(question) ? [terms] : []);
  const compactQuery = (alternateTerms.length ? question : query)
    .normalize('NFKC')
    .replace(/^(?:please explain|can you (?:tell me|explain)|could you (?:tell me|explain)|알려줘|설명해줘)\s*/i, '')
    .replace(/[?!。？]+$/u, '')
    .trim();
  return { query: [...alternateTerms, compactQuery].join(' '), rewritten: true };
}

const clarification = {
  en: {
    metric: 'Which value do you mean, transmission (T_mode) or reflection (R_mode)?',
    condition: 'What did you change between the runs? A grid resolution, run time, or another setting and the values before and after would help.',
    default: 'I need a little more detail to find an answer in the Meep documentation. Are you asking about the grid resolution, the DFT field image, or a transmission or reflection value? If you can, name the setting or figure.',
  },
  ko: {
    metric: '투과율(T_mode)과 반사율(R_mode) 중 어느 값이 줄었나요?',
    condition: '두 실행 사이에 어떤 설정을 바꿨나요? 해상도나 실행 시간처럼 변경한 설정과 전후 값을 알려주세요.',
    default: 'Meep 공식 문서에서 근거를 찾으려면 조금 더 구체적인 정보가 필요해요. 격자 해상도, DFT 전기장 그림, 투과율이나 반사율 중 어느 부분이 궁금한가요? 설정 이름이나 보고 있는 그림을 알려주세요.',
  },
};

function respond(state, status) {
  const { language, sections, ambiguity, context, searches, rewritten, usedContext } = state;
  const metrics = state.metrics;
  const nextContext = status === 'answer'
    ? { topic: sections[0].id, metrics, ...(state.resolutionScope === 'general' && { resolutionScope: 'general', gridInputs: state.gridInputs }) }
    : ambiguity ? { topic: context.topic, metrics, pending: ambiguity } : {};
  return {
    response: {
      language,
      status,
      sections: status === 'answer' ? sections : [],
      ...(status === 'clarify' && { message: clarification[language][ambiguity ?? 'default'] }),
      context: nextContext,
      meta: { searches, rewritten, ...(usedContext && { usedContext: true }) },
    },
  };
}

const graph = new StateGraph(State)
  .addNode('resolve_context', resolveContext)
  .addNode('search', search)
  .addNode('rewrite', rewrite)
  .addNode('answer', state => respond(state, 'answer'))
  .addNode('clarify', state => respond(state, 'clarify'))
  .addEdge(START, 'resolve_context')
  .addEdge('resolve_context', 'search')
  .addConditionalEdges(
    'search',
    ({ ambiguity, sections, rewritten }) => {
      if (!ambiguity && sections.length) return 'answer';
      return rewritten ? 'clarify' : 'rewrite';
    },
    ['answer', 'rewrite', 'clarify'],
  )
  .addEdge('rewrite', 'search')
  .addEdge('answer', END)
  .addEdge('clarify', END)
  .compile();

export async function ask({ question, language, context } = {}) {
  const text = typeof question === 'string' ? question.trim() : '';
  const responseLanguage = /[가-힣]/.test(text) || language === 'ko' ? 'ko' : 'en';
  const state = { question: text, language: responseLanguage, context: readContext(context), searches: 0, rewritten: false, metrics: [] };
  if (!text || text.length > questionLimit) return respond(state, 'clarify').response;
  return (await graph.invoke(state)).response;
}
