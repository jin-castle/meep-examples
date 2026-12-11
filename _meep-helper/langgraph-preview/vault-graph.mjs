import { passages } from '../knowledge.mjs';
import snapshot from './vault-concepts.json' with { type: 'json' };

const binding = {
  resolution: 'grid',
  'convergence-check': 'convergence',
  'dft-accumulation': 'dft',
  'mode-decomposition': 'power',
  'flux-spectrum': 'flux',
};

const flux = {
  id: 'flux',
  sources: [{
    name: 'Meep Python API · Flux spectra',
    url: 'https://github.com/NanoComp/meep/blob/da896e5cb4952d44e52f697e56c70262320f908c/doc/docs/Python_User_Interface.md#L1210-L1221',
  }],
};

const normalize = text => text.normalize('NFKC').toLowerCase().replace(/\s+/g, ' ');
const aliasIndex = Object.entries(snapshot.concepts).map(([id, concept]) => {
  const aliases = [...Object.values(concept.label), ...Object.values(concept.aliases).flat()];
  return [id, aliases.map(alias => {
    const text = normalize(alias);
    if (/[가-힣]/u.test(text)) return question => question.includes(text);
    const escaped = text.replace(/[.*+?^$(){}|[\]\\]/g, '\\$&');
    const pattern = new RegExp('(?<![a-z0-9])' + escaped + '(?![a-z0-9])');
    return question => pattern.test(question);
  })];
});

export function namedConcepts(question) {
  const text = normalize(question);
  return aliasIndex.filter(([, matches]) => matches.some(match => match(text))).map(([id]) => id);
}

export function conceptPassage(id) {
  return binding[id] === 'flux' ? flux : passages.find(passage => passage.id === binding[id]);
}

export function linkedPassage(from, relation, to) {
  if (snapshot.concepts[from]?.edges[relation]?.includes(to)) return conceptPassage(to);
}

const measurementCopy = {
  en: {
    fieldPower: ['The bright band shows field strength', 'No. Brightness shows the local field magnitude |Ey| at the selected frequency. To measure guided power, Meep projects the fields onto the chosen mode at the monitor. See T_mode and R_mode in the results table.'],
    transmission: ['Transmission in the selected mode', 'T_mode is the forward power in the selected mode at the output divided by the forward input power in that mode. Multiply the ratio by 100 to get percent.'],
    reflection: ['Reflection in the selected mode', 'R_mode is the backward power in the selected mode at the input divided by the forward input power in that mode. Multiply the ratio by 100 to get percent.'],
    mode: ['What mode decomposition measures', 'Meep projects the frequency-domain fields at the monitor onto traveling mode patterns. The squared magnitude of a mode coefficient gives the power carried in that mode and direction.'],
    flux: ['Flux spectrum and mode power', 'Flux gives the net electromagnetic power crossing a monitor at each frequency. Mode decomposition gives the power in a selected traveling mode and direction. The tutorial’s T_mode and R_mode use the selected mode.'],
  },
  ko: {
    fieldPower: ['밝기는 전기장 세기를 보여줘요', '아니요. 밝기는 해당 주파수에서 그 위치의 전기장 크기 |Ey|를 보여줘요. 도파로를 따라 가는 전력은 모니터의 장을 선택한 모드로 분해해 구합니다. 결과 표의 T_mode와 R_mode를 보세요.'],
    transmission: ['선택한 모드의 투과율', 'T_mode는 출력 쪽에서 앞으로 나가는 선택 모드의 전력을, 입력 쪽에서 앞으로 진행하는 같은 모드의 전력으로 나눈 값이에요. 비율에 100을 곱하면 퍼센트입니다.'],
    reflection: ['선택한 모드의 반사율', 'R_mode는 입력 쪽에서 뒤로 돌아오는 선택 모드의 전력을, 입력 쪽에서 앞으로 진행하는 같은 모드의 전력으로 나눈 값이에요. 비율에 100을 곱하면 퍼센트입니다.'],
    mode: ['모드 분해로 무엇을 측정할까?', 'Meep은 모니터에서 얻은 주파수별 장을 진행하는 모드 패턴으로 분해합니다. 모드 계수의 크기를 제곱하면 해당 모드가 그 방향으로 운반하는 전력이 됩니다.'],
    flux: ['Flux 스펙트럼과 모드 전력', 'Flux는 주파수마다 측정면을 통과하는 순 전력을 보여줘요. 모드 분해는 선택한 모드가 특정 방향으로 운반하는 전력을 보여줍니다. 이 글의 T_mode와 R_mode는 선택한 모드를 기준으로 합니다.'],
  },
};

export function conceptAnswer({ question, context, language, metrics, usedContext }) {
  const concepts = namedConcepts(question);
  const mode = conceptPassage('mode-decomposition');
  const dft = linkedPassage('mode-decomposition', 'requires', 'dft-accumulation');
  const flux = linkedPassage('mode-decomposition', 'contrasts_with', 'flux-spectrum');
  const fieldPower = /밝[^.?!]*(?:전력|파워)|\bbright\w*[^.?!]*\bpower\b|\bis\b[^.?!]*\bpower\b/i;
  const shortMetric = /^(?:(?:그럼|그러면|and|what about)\s*)?(?:투과율|반사율|t_mode|r_mode|transmission|reflection)(?:은|는|이요|요)?[?.!\s]*$/i;
  const denominator = /(?:무엇|뭐|어떤\s*값|어떤\s*전력)(?:으)?로\s*나눠|(?:divide|divided)\s+by\s+what\b|\bdenominator\b/i;

  function section(kind, primary, related) {
    const [title, answer] = measurementCopy[language][kind];
    return {
      id: primary.id, title, answer,
      sources: [...primary.sources, ...(related?.sources ?? [])],
      lesson: primary.lesson ?? mode.lesson,
    };
  }

  if (dft && fieldPower.test(question) && (concepts.includes('dft-accumulation') || (usedContext && context.topic === dft.id))) {
    return section('fieldPower', dft, mode);
  }
  if (flux && concepts.includes('flux-spectrum')) return section('flux', flux, mode);
  if (concepts.includes('mode-decomposition')) return section('mode', mode, dft);
  if (metrics.length === 1 && (denominator.test(question) || shortMetric.test(question))) {
    return section(metrics[0], mode);
  }
}
