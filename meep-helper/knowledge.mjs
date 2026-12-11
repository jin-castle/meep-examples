export const version = '1.33.0';
const revision = 'da896e5cb4952d44e52f697e56c70262320f908c';
const official = (name, file, lines) => ({
  name,
  url: `https://github.com/NanoComp/meep/blob/${revision}/doc/docs/${file}.md#${lines}`,
});
const sources = {
  convergence: official('Meep FAQ · Checking convergence', 'FAQ', 'L381-L390'),
  grid: official('Meep Python tutorial · A straight waveguide', 'Python_Tutorials/Basics', 'L27-L100'),
  dft: official('Meep Python API · add_dft_fields', 'Python_User_Interface', 'L808-L837'),
  array: official('Meep Python API · get_dft_array', 'Python_User_Interface', 'L4036-L4054'),
  mode: official('Meep Mode Decomposition · Normalization', 'Mode_Decomposition', 'L113-L121'),
  source: official('Meep Python API · EigenModeSource', 'Python_User_Interface', 'L6538-L6580'),
};
const article = 'https://materialagenteer.tistory.com/1';
export const lesson = { name: 'Silicon Waveguide FDTD in Meep', url: article };
const context = (name, section) => ({ name, url: `${article}#${section}` });
const gridResult = context('Tutorial · Grid comparison', 'optional-check-for-a-small-reflection');
const fieldResult = context('Tutorial · What the field image tells you', 'what-the-field-image-tells-you');
const powerResult = context('Tutorial · Reference results at 1,550 nm', 'reference-results-at-1550-nm');
const col = (title, answer, check) => ({ title, answer, check });

export const passages = [
  {
    id: 'grid', terms: ['resolution', 'grid', 'cell size', 'grid spacing', 'mesh', 'pixels per', 'px/µm', '40 nm', '20 nm', '해상도', '격자', '픽셀', '촘촘'],
    sources: [sources.grid, sources.convergence], lesson: gridResult,
    en: col('What the grid resolution means', 'Think of graph paper. Resolution is how many grid points Meep uses per unit of length. In this tutorial, 25 points per µm puts points 40 nm apart. At 50 points per µm they are 20 nm apart. The silicon strip stays 500 nm wide.', 'Open Grid comparison in the notebook and compare the same structure at 25 and 50 px/µm.'),
    ko: col('격자 해상도란?', '모눈종이를 떠올려 보세요. 해상도는 단위 길이당 계산점 수입니다. 이 실습에서 25 px/µm는 계산점 간격이 40 nm, 50 px/µm는 20 nm라는 뜻입니다. 실리콘 도파로의 폭은 두 경우 모두 500 nm입니다.', '노트북의 Grid comparison에서 같은 도파로를 25와 50 px/µm로 비교해 보세요.'),
  },
  {
    id: 'convergence', terms: ['convergence', 'converge', 'finer', 'refine', 'double', 'doubled', 'doubled the resolution', 'accuracy', 'changed', 'tolerance', '수렴', '두 배', '두배', '정확', '바뀌', '달라', '줄어'],
    sources: [sources.convergence], lesson: gridResult,
    en: col('Why a finer grid can change the answer', 'Meep approximates the same structure on a new grid. A very small backward signal can shift even when forward transmission remains near 100%. Try a finer grid and check whether the result changes by less than the tolerance your design needs. Test the absorbing boundary and run time separately.', 'Compare R_mode at 1,550 nm in the two notebook runs, and keep everything except the resolution fixed.'),
    ko: col('격자가 촘촘해지면 왜 값이 달라질까?', '격자를 바꾸면 같은 구조를 계산하는 근사 방식이 달라집니다. 투과율이 거의 100%로 유지되어도 아주 작은 반사 신호는 달라질 수 있습니다. 격자를 더 촘촘하게 바꿨을 때 관심 값의 차이가 필요한 허용 오차보다 작은지 확인하세요. 흡수 경계와 실행 시간도 각각 따로 점검합니다.', '두 노트북 실행의 1,550 nm R_mode를 보세요. 비교할 때는 해상도 외의 설정을 고정합니다.'),
  },
  {
    id: 'dft', terms: ['dft', 'fourier', 'field image', 'field plot', 'field map', 'field-ey', 'bright band', 'gif', 'animation', '1,550 nm field', '푸리에', '전기장', '필드', '밝은 띠', '색깔', '움짤'],
    sources: [sources.dft, sources.array], lesson: fieldResult,
    en: col('What the DFT field image shows', 'The discrete Fourier transform (DFT) uses the changing field over time to pick out the part oscillating at one frequency. The image shows the magnitude of the y-directed electric field, |Ey|, for the frequency corresponding to 1,550 nm in vacuum. A brighter region has a stronger field component at that frequency. The GIF shows the pulse moving over time.', 'Compare field-ey.png with the opening GIF. Use the power table to measure how much guided power gets through.'),
    ko: col('DFT 전기장 그림 읽기', 'DFT(이산 푸리에 변환)는 시간에 따라 바뀌는 전기장에서 원하는 주파수의 성분을 뽑아냅니다. 이 그림은 진공 파장 1,550 nm에 해당하는 주파수에서 y 방향 전기장 |Ey|의 크기를 보여줍니다. 밝은 곳일수록 그 성분이 강합니다. 위쪽 GIF는 펄스가 시간에 따라 이동하는 모습입니다.', 'field-ey.png와 글 상단 GIF를 비교해 보세요. 도파로를 통과한 전력은 결과 표에서 확인합니다.'),
  },
  {
    id: 'time', terms: ['stop_when_fields_decayed', 'simulation time', 'run time', 'runtime', 'until_after_sources', 'decay', 'spectral leakage', 'too short', '실행 시간', '얼마나 오래', '감쇠', '중간에 멈', '스펙트럼 누설'],
    sources: [sources.convergence], lesson: fieldResult,
    en: col('Why run time matters for a DFT result', 'Meep accumulates the selected frequency components as the simulation runs. After the pulse source finishes, there can still be fields in the model. Stopping too early can distort the spectrum or blur nearby peaks.', 'Run longer with the same grid, then compare the field and power ratios at 1,550 nm.'),
    ko: col('왜 펄스가 끝난 뒤에도 계산할까?', 'Meep은 실행 중에 원하는 주파수의 성분을 계속 모읍니다. 펄스 광원이 꺼져도 계산 영역에 전기장이 남아 있을 수 있습니다. 너무 일찍 끝내면 스펙트럼의 모양이나 가까운 봉우리의 구분이 달라질 수 있습니다.', '격자를 그대로 두고 실행 시간을 늘린 후 1,550 nm에서 전기장과 전력 비율을 다시 비교하세요.'),
  },
  {
    id: 'power', terms: ['transmission', 'reflection', 'reflectance', 'transmittance', 'transmitted', 'reflected', 'backward', 'return', 't_mode', 'r_mode', 'normalize', 'guided power', 'coefficient', '투과', '반사', '정규화', '전력', '분모', '분자'],
    sources: [sources.mode], lesson: powerResult,
    en: col('How to read transmission and reflection', 'T_mode is the forward power in the selected mode at the output divided by the forward power in that mode at the input. R_mode uses the backward power in that mode at the input, divided by the same reference. A mode is a field pattern that travels along the guide.', 'In mode-power.csv, read the 1.55 µm row and multiply the ratios by 100 for percentages. At 50 px/µm the article finds about 100% forward and 0.000727% backward.'),
    ko: col('투과율과 반사율 표 읽기', 'T_mode는 출력 쪽에서 앞으로 진행하는 선택 모드의 전력을, 입력 쪽에서 앞으로 진행하는 같은 모드의 전력으로 나눈 값입니다. R_mode는 입력 쪽에서 뒤로 돌아오는 전력을 같은 기준으로 나눕니다. 모드는 도파로를 따라 이동하는 전기장 패턴입니다.', 'mode-power.csv의 1.55 µm 행에서 비율에 100을 곱하면 퍼센트입니다. 글의 50 px/µm 결과는 투과 약 100%, 반사 0.000727%입니다.'),
  },
  {
    id: 'baseline', terms: ['100%', 'above 100', 'over 100', 'more than 100', 'greater than 1', '1.000000', '0.000727', 'physical reflection', 'fabricated', 'real chip', 'numerical error', '100%를 넘', '실제 칩', '실제 반사', '수치 오차', '손실 없'],
    sources: [sources.mode, sources.convergence], lesson: powerResult,
    en: col('How much precision to trust', 'Treat the tiny excess above 100% in this passive reference run as numerical error. The backward number is a baseline for this 2D setup, with idealized geometry and lossless materials. A fabricated chip has a finite thickness and can have other sources of loss and reflection.', 'Use 0.000727% as the reference for this run. Before interpreting weak reflections in another design, check grid spacing, the absorbing layer and the run time.'),
    ko: col('이 숫자를 어디까지 믿을 수 있을까?', '이 수동 모델에서 투과율이 100%를 아주 조금 넘는 것은 수치 오차로 해석합니다. 작은 반사 값은 이상화한 구조와 손실 없는 재료를 사용한 2D 계산의 기준값입니다. 실제 칩에는 두께가 있고, 추가 손실과 반사가 생길 수 있습니다.', '0.000727%는 이 실행의 기준값으로 사용하세요. 다른 설계에서 약한 반사가 중요하면 격자 간격, 흡수 경계, 실행 시간을 확인하세요.'),
  },
  {
    id: 'source', terms: ['light source', 'source', 'launch', 'monitor', 'layout', 'eigenmodesource', '입력 위치', '광원', '모니터', '배치도', '진행 방향'],
    sources: [sources.source, sources.grid], lesson: context('Tutorial · Layout and monitors', 'check-where-light-enters-and-where-it-is-measured'),
    en: col('Where the pulse starts', 'The red source at x = −5 µm launches light toward the right (+x). The blue input and output monitors at −4 µm and +5 µm are virtual measurement lines. The pulse crosses the input first.', 'Open layout.png and follow the silicon strip from the red source to the two blue monitor lines.'),
    ko: col('빛은 어디서 시작할까?', '빨간 광원은 x = −5 µm에서 오른쪽(+x)으로 빛을 보냅니다. 파란 입력·출력 모니터는 각각 −4 µm와 +5 µm에 놓인 가상의 측정선입니다. 펄스는 입력 모니터를 먼저 지납니다.', 'layout.png의 실리콘 띠를 따라 빨간 광원과 파란 측정선 두 개를 차례로 찾아보세요.'),
  },
];
