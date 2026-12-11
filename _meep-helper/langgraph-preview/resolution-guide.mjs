import { conceptPassage, linkedPassage, namedConcepts } from './vault-graph.mjs';

const grid = /\b(?:resolution|grid spacing|mesh size|pixels per (?:unit|micromet(?:er|re)|wavelength))\b|해상도|격자\s*간격|픽셀\s*(?:간격|수)/i;
const otherResolution = /\b(?:spectral|frequency|image|temporal|wavelength)\s+resolution\b|(?:주파수|스펙트럼|영상|화면|시간|파장)\s*해상도/i;
const advice = /\b(?:appropriate|suitable|recommend\w*|good|enough|adequate|rule of thumb|start\w*|should (?:i|we) (?:use|choose|set|run)|(?:how to|how do (?:i|we)) (?:choose|pick|set)|what (?:value|setting)|how (?:fine|high|many))\b|적당|적절|권장|추천|충분|괜찮|어느\s*정도|얼마|몇\s*(?:정도|으로|이|이야|픽셀|px)|몇\s*(?:이면|부터)|어떻게\s*(?:정하|고르|설정|잡)|이면\s*(?:되|돼)|(?:쓰|설정하|잡으)면\s*(?:되|돼)/i;
const tutorial = /\b(?:this|the) (?:tutorial|notebook|lesson|2d straight (?:silicon )?waveguide)\b|이\s*(?:실습|글|노트북|예제)|직선\s*도파로\s*실습/i;
const differentModel = /\b(?:3d|in general|generally|ring|bend|grating|metal\w*|photonic crystal|my (?:model|design|device|simulation|waveguide|structure)|another (?:model|device|waveguide))\b|3\s*차원|일반적으로|내\s*(?:모델|설계|소자|도파로|시뮬레이션|구조)|다른\s*(?:모델|구조|도파로)|링\s*(?:공진기|도파로)|굽은\s*도파로|격자\s*커플러|금속/i;
const resetModel = /\b(?:different|another|new) (?:3d )?(?:model|device|waveguide|structure)\b|다른\s*(?:3d\s*)?(?:모델|구조|도파로)|새\s*(?:3d\s*)?(?:모델|구조|도파로)/i;
const otherSetting = /\b(?:pml|dft|source|run\s*time|time\s*step|monitor|bandwidth)\b|광원|실행\s*시간|시간\s*간격|흡수\s*경계|모니터|대역폭/i;
const modelFollowup = /^(?:what about\s+|(?:그럼|그러면)\s*)?(?:3d|3\s*차원|in general)\s*(?:에서는|는|요)?[?!.]*$/i;

const decimal = String.raw`(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)`;
const unit = String.raw`(?:nm|[μu]m)`;
const length = String.raw`(${decimal})\s*(${unit})\b`;
const band = new RegExp(String.raw`(${decimal})\s*(${unit})?\s*(?:[-–—~∼]|\bto\b)\s*${length}`, 'i');
const featureName = String.raw`(?:gap|(?:minimum |smallest )?feature(?: size)?|thickness|width|min(?:imum)? (?:dimension|spacing)|(?:최소\s*)?(?:간격|갭|틈|두께|폭|선폭|구조\s*크기|치수))`;
const features = [
  new RegExp(String.raw`${featureName}\s*(?:is\s*|[=:]\s*|[은는이가]\s*)?${length}`, 'gi'),
  new RegExp(String.raw`${length}\s*(?:의\s*)?${featureName}`, 'gi'),
];
const wavelength = new RegExp(String.raw`(?:^\s*|(?:λ_?0|vacuum wavelength|wavelength|진공\s*파장|파장)\s*(?:is\s*|[=:]\s*|[은는]\s*)?|\b(?:at|around)\s+)${length}(?!\s*[–—~∼-])`, 'i');
const wavelengthSuffix = new RegExp(String.raw`${length}\s*(?:의\s*|에서\s*)?(?:vacuum wavelength|wavelength|진공\s*파장|파장)`, 'i');
const refractiveIndex = new RegExp(String.raw`(?:\b(?:n(?:_?max)?\s*[:=]|(?:highest |maximum )?refractive index\s*(?:[:=]|is\b)?)|(?:최대\s*)?굴절률\s*(?:[:=]|[은는이가])?)\s*(${decimal})(?![\d.]|,\d|\s*[+−-]\s*\d)`, 'i');
const candidate = new RegExp(String.raw`(?<![\d.,-])(${decimal})(?=\s*(?:(?:px|pixels)\s*(?:/|per)\s*(?:μm|um|micromet(?:er|re))\b|이면|정도면|으로|\s+enough\b))`, 'i');
const lossyMaterial = /\b(?:metals?|lossy|absorbing material)\b|금속|손실이\s*있는|흡수성/i;
const number = value => Number(value?.replaceAll(',', ''));
const micrometers = (value, units) => number(value) * (units?.toLowerCase() === 'nm' ? 0.001 : 1);
const positive = value => typeof value === 'number' && Number.isFinite(value) && value > 0;

export function readGridInputs(inputs) {
  const fields = ['candidate', 'wavelength', 'index', 'feature'];
  return {
    ...Object.fromEntries(fields.filter(field => positive(inputs?.[field])).map(field => [field, inputs[field]])),
    ...(inputs?.lossy === true && { lossy: true }),
  };
}

function gridInputs(text) {
  const featureMatches = features.flatMap(pattern => [...text.matchAll(pattern)]);
  // Remove geometry lengths before looking for a wavelength or sweep range.
  const optical = featureMatches.reduce((rest, match) => rest.replace(match[0], ' '), text);
  const range = optical.match(band);
  const single = optical.match(wavelength) ?? optical.match(wavelengthSuffix);
  const smallestFeature = featureMatches.map(match => micrometers(match[1], match[2])).filter(positive);
  return readGridInputs({
    candidate: number(text.match(candidate)?.[1]),
    wavelength: range
      ? Math.min(micrometers(range[1], range[2] ?? range[4]), micrometers(range[3], range[4]))
      : single && micrometers(single[1], single[2]),
    index: number(text.match(refractiveIndex)?.[1]),
    feature: Math.min(...smallestFeature),
    lossy: lossyMaterial.test(text),
  });
}

export function resolutionRequest(question, context) {
  const text = question.normalize('NFKC');
  if (otherResolution.test(text)) return;
  const namesGrid = grid.test(text) || namedConcepts(text).includes('resolution');
  const knownGrid = [conceptPassage('resolution').id, convergencePassage.id].includes(context.topic);
  const aboutOtherModel = differentModel.test(text);
  const inputs = gridInputs(text);
  const hasModelInputs = Boolean(inputs.wavelength || inputs.index || inputs.feature);
  const wavelengthRule = namesGrid && /pixels per wavelength|(?:minimum|minimum grid) resolution|resolution formula|파장당|파장대|격자\s*수는\s*어떻게|최소\s*(?:격자\s*)?해상도|해상도.*공식/i.test(text);
  const impliedGrid = !otherSetting.test(text) && (inputs.candidate || (knownGrid && /^(?:and|what about|so|그럼|그러면)\s*(?:3d|3\s*차원)/i.test(text)));
  const suppliesDetails = knownGrid && context.resolutionScope === 'general' && hasModelInputs && !otherSetting.test(text);
  if (!(advice.test(text) && (namesGrid || (impliedGrid && (knownGrid || aboutOtherModel))))
      && !wavelengthRule && !suppliesDetails && !(knownGrid && modelFollowup.test(text))) return;

  const general = aboutOtherModel || (!tutorial.test(text) && (hasModelInputs || wavelengthRule || context.resolutionScope === 'general'));
  const prior = general && context.resolutionScope === 'general' && !resetModel.test(text) ? context.gridInputs : {};
  return { scope: general ? 'general' : 'tutorial', inputs: { ...prior, ...inputs } };
}

const gridPassage = conceptPassage('resolution');
const convergencePassage = linkedPassage('resolution', 'related', 'convergence-check');
const [convergence] = convergencePassage.sources;
const startingRule = {
  name: 'Meep FAQ · Choosing the grid resolution',
  url: new URL('#L436-L439', convergence.url).href,
};
const tutorialSetup = { wavelength: 1.55, index: 3.48 };
const recommendedPoints = 8;
const fmt = value => Number(value.toPrecision(4)).toLocaleString('en-US', { maximumFractionDigits: 12 });
const formula = {
  ko: '파장 기준 최소 해상도 = ' + recommendedPoints + ' × n_max ÷ λ₀ (px/µm)\n\n'
    + 'n_max는 가장 큰 굴절률, λ₀는 진공 파장(µm)입니다. 파장대를 다룰 때는 대역의 최단 진공 파장과 최대 굴절률을 쓰세요. 이 식은 무손실 유전체에서 재료 안 파장을 격자 ' + recommendedPoints + '개 이상으로 나누는 Meep의 시작 기준입니다.',
  en: 'Wavelength-based minimum resolution = ' + recommendedPoints + ' × n_max ÷ λ₀ (px/µm)\n\n'
    + 'Here n_max is the highest refractive index and λ₀ is the vacuum wavelength in µm. For a wavelength band, use the shortest vacuum wavelength and the highest index across the band. This is Meep’s starting guideline of at least ' + recommendedPoints + ' grid cells per wavelength inside a lossless dielectric.',
};

function estimate(inputs, language) {
  const { wavelength, index, feature, candidate, lossy } = inputs;
  const materialWavelength = !lossy && wavelength && index ? wavelength / index : undefined;
  const lowerBound = materialWavelength && recommendedPoints / materialWavelength;
  const spacing = candidate ? 1000 / candidate : undefined;
  const perWavelength = candidate && materialWavelength ? candidate * materialWavelength : undefined;
  const perFeature = candidate && feature ? candidate * feature : undefined;
  const substitution = positive(lowerBound) && (
    recommendedPoints + ' × ' + fmt(index) + ' ÷ ' + fmt(wavelength) + ' ≈ ' + fmt(lowerBound) + ' px/µm'
  );
  return language === 'ko' ? [
    substitution && '진공 파장이 ' + fmt(1000 * wavelength) + ' nm이고 굴절률이 ' + fmt(index) + '이면 ' + substitution + '입니다. 정수로 설정할 경우 파장 기준 시작값은 ' + fmt(Math.ceil(lowerBound)) + ' px/µm입니다.',
    positive(spacing) && fmt(candidate) + ' px/µm의 격자 간격은 ' + fmt(spacing) + ' nm입니다.',
    positive(perWavelength) && '재료 안 파장당 약 ' + fmt(perWavelength) + '칸으로, 파장 기준은 ' + (perWavelength >= recommendedPoints ? '충족합니다.' : '충족하지 못합니다.'),
    positive(perFeature) && fmt(1000 * feature) + ' nm 구조에는 약 ' + fmt(perFeature) + '칸이 걸립니다. 이 숫자로 형상이나 결과의 정확도를 판단할 수는 없어요.',
  ].filter(Boolean).join(' ') : [
    substitution && 'At a vacuum wavelength of ' + fmt(1000 * wavelength) + ' nm and index ' + fmt(index) + ', the calculation is ' + substitution + '. As an integer, start at ' + fmt(Math.ceil(lowerBound)) + ' px/µm based on the wavelength guideline.',
    positive(spacing) && 'At ' + fmt(candidate) + ' px/µm, the grid spacing is ' + fmt(spacing) + ' nm.',
    positive(perWavelength) && 'That gives about ' + fmt(perWavelength) + ' cells per material wavelength, which ' + (perWavelength >= recommendedPoints ? 'meets' : 'falls below') + ' the wavelength guideline.',
    positive(perFeature) && 'The ' + fmt(1000 * feature) + ' nm feature spans about ' + fmt(perFeature) + ' cells. Check the geometry and result on a finer grid to assess accuracy.',
  ].filter(Boolean).join(' ');
}

const copy = {
  tutorial: {
    en: {
      title: 'Estimate the waveguide grid resolution',
      answer: 'For this 2D straight-waveguide tutorial, resolution = 50 is enough to see the pulse propagate and read transmission as about 100%. Use 25 px/µm for a quick first look. For weak reflection, compare with 70 px/µm. The reflected signal still changed from 50 to 70 in the archived runs.',
      at50: 'Yes for seeing propagation and reading transmission as about 100% in this 2D tutorial. For weak reflection, compare 50 and 70 px/µm. The reflected signal still changed across those grids in the archived runs.',
      check: 'Change only the grid resolution. Compare T_mode and R_mode at 1,550 nm. If the value you care about still moves by more than your acceptable error, refine the grid and compare again.',
    },
    ko: {
      title: '파장으로 도파로의 격자 해상도 계산하기',
      answer: '이 2D 직선 도파로 실습에서는 resolution = 50이면 빛이 진행하는 모습과 투과율이 약 100%인 것을 확인하기에 충분해요. 빠르게 구조만 확인하려면 25 px/µm부터 돌려도 됩니다. 작은 반사까지 비교하려면 70 px/µm에서도 확인하세요. 실습 결과에서 50에서 70으로 높였을 때도 반사 신호가 달라졌습니다.',
      at50: '이 2D 실습에서 빛이 진행하고 투과율이 약 100%라는 걸 확인하는 데는 50이면 충분해요. 작은 반사율까지 보려면 70 px/µm에서도 비교하세요. 실제로 두 격자에서 반사 신호가 달라졌어요.',
      check: '해상도만 바꾸고 1,550 nm에서 투과율(T_mode)과 반사율(R_mode)을 비교하세요. 관심 값의 차이가 허용할 수 있는 오차보다 크면 격자를 더 촘촘하게 해서 다시 비교하세요.',
    },
  },
};

function modelDetails(inputs, language, metrics) {
  const labels = language === 'ko'
    ? { wavelength: '최단 진공 파장', index: '최대 굴절률', feature: '최소 구조 치수(예를 들어 가장 좁은 틈)' }
    : { wavelength: 'shortest vacuum wavelength', index: 'highest refractive index', feature: 'smallest feature (such as the narrowest gap)' };
  const missing = Object.keys(labels).filter(key => !inputs[key] && (!inputs.lossy || key === 'feature')).map(key => labels[key]);
  if (!metrics.length) missing.push(language === 'ko' ? '관심 결과(투과율 또는 반사율 등)' : 'quantity of interest (such as transmission or reflection)');
  if (!missing.length) return '';
  return language === 'ko' ? '다음 정보가 있으면 더 구체적으로 판단할 수 있어요. ' + missing.join(', ') + '.'
    : 'To narrow it down, share your ' + missing.join(', ') + '.';
}

export function resolutionSection({ scope, inputs }, language, metrics) {
  if (scope === 'tutorial') {
    const evaluated = estimate({ ...tutorialSetup, candidate: inputs.candidate ?? 50 }, language);
    const { title, check, answer: tutorialAnswer, at50 } = copy.tutorial[language];
    const answer = [formula[language], evaluated, inputs.candidate === 50 ? at50 : tutorialAnswer].join('\n\n');
    return {
      id: gridPassage.id, title, answer, check, sources: [convergence, startingRule], lesson: gridPassage.lesson,
    };
  }

  const ko = language === 'ko';
  const intro = !inputs.candidate ? '' : ko
    ? fmt(inputs.candidate) + ' px/µm가 충분한지는 이 모델의 조건과 관심 결과에 따라 달라요.'
    : 'Whether ' + fmt(inputs.candidate) + ' px/µm is enough depends on this model and the result you need.';
  const material = inputs.lossy
    ? ko
      ? '무손실 유전체용 파장 공식으로 이 모델의 최소 해상도를 계산하기는 어려워요. 금속이 있다면 전기장이 재료 안으로 침투하는 깊이(스킨 깊이)를 표현할 만큼 격자를 촘촘하게 잡아야 합니다.'
      : 'The lossless dielectric wavelength formula does not determine the minimum resolution for this model. For metals, resolve the skin depth, the distance over which the field penetrates the material.'
    : '';
  const metric = metrics.includes('reflection')
    ? (ko ? '특히 작은 반사율은 격자에 민감할 수 있어요.' : 'Weak reflection can be especially sensitive to grid spacing.')
    : '';
  const check = ko
    ? '가장 작은 구조가 격자에서 표현되는지 확인하세요. 다른 설정은 고정하고 해상도를 높여 관심 결과의 변화가 허용 오차 안인지 비교하세요.'
    : 'Check that the grid represents the smallest feature. Keep other settings fixed, refine the grid, and compare the result against your acceptable error.';
  return {
    id: gridPassage.id,
    title: ko ? '내 모델에 맞는 해상도 고르기' : 'Choose a grid for your model',
    answer: [material || formula[language], estimate(inputs, language), intro, modelDetails(inputs, language, metrics)].filter(Boolean).join('\n\n'),
    check: [metric, check].filter(Boolean).join(' '),
    sources: [startingRule, convergence],
  };
}

export function generalConvergence(language) {
  const ko = language === 'ko';
  return {
    id: convergencePassage.id,
    title: ko ? '내 모델의 격자 수렴을 확인하는 방법' : 'Check grid convergence for your model',
    answer: ko
      ? '광원, 구조, 모니터 같은 설정을 고정하고 격자만 더 촘촘하게 바꿔 보세요. Meep FAQ는 가능하면 해상도를 두 배로 높여 관심 결과의 차이가 허용 오차 안에 드는지 확인하라고 안내합니다.'
      : 'Keep the source, geometry and monitors fixed and only refine the grid. The Meep FAQ suggests doubling the resolution when practical, then checking that the result changes by less than your tolerance.',
    sources: [convergence],
  };
}
