import { passages } from './knowledge.mjs';

export const questionLimit = 320;
const normalize = text => text.normalize('NFKC').toLowerCase().replace(/\s+/g, ' ').trim();
const indexedPassages = passages.map(passage => ({ ...passage, terms: passage.terms.map(normalize) }));
const escapePattern = term => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function matches(text, term) {
  // Korean particles often attach to the preceding word. English short terms
  // need boundaries so a substring such as "dft" in "xdft" cannot win.
  if (/[가-힣]/.test(term)) return text.includes(term);
  return new RegExp(`(?<![a-z0-9])${escapePattern(term)}(?:s|es)?(?![a-z0-9])`).test(text);
}

export function retrieve(question) {
  const query = normalize(question);
  if (/(density.functional|밀도\s*범함수|전자\s*구조|kohn.sham|vasp|quantum espresso)/i.test(query)) return [];

  return indexedPassages.map(passage => {
    const matched = passage.terms.filter(term => matches(query, term));
    const score = matched.reduce((sum, term) => sum + (term.includes(' ') ? 3 : 2), 0);
    return { passage, score };
  }).filter(hit => hit.score > 0).sort((a, b) => b.score - a.score);
}

export function answer(question, preferredLanguage = 'en') {
  const language = /[가-힣]/.test(question) ? 'ko' : preferredLanguage;
  if (!question.trim() || question.length > questionLimit) return { language, sections: [] };

  const hits = retrieve(question);
  const result = hits.filter(hit => hit.score >= Math.max(2, Math.floor(hits[0].score / 2))).slice(0, 2);
  return {
    language,
    sections: result.map(({ passage }) => ({
      id: passage.id,
      ...passage[language],
      sources: passage.sources,
      lesson: passage.lesson,
    })),
  };
}
