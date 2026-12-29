---
layout: lesson
permalink: /soi-sbend-gds/
lesson_title: "220 nm SOI 실리콘 S-Bend는 얼마나 길어야 빛이 새지 않을까요?"
lesson_summary: "실리콘 포토닉스 칩에서 S-Bend가 왜 필수인지, gdsfactory가 어떻게 도면 파일(.gds)을 만드는지, 그리고 AI 에이전트에게 어떤 설계 변수와 조건을 입력해 3D FDTD 투과율을 검증하는지 단계별로 살펴봅니다."
lesson_goals:
  - "220 nm SOI 실리콘 칩에서 S-Bend가 하는 역할과 길이(L) 대 칩 면적 트레이드오프를 설명한다."
  - "gdsfactory로 설계 변수를 파운드리 도면(.gds)으로 바꾸는 원리와 AI 에이전트에게 시뮬레이션을 지시할 때 꼭 넣어야 할 조건을 익힌다."
  - "가로 길이 L(2~12 µm)을 바꿀 때 최소 곡률반경과 1500~1600 nm 가이드 투과율(%)이 어떻게 달라지는지 읽고 적정 길이를 고른다."
lesson_prerequisites: "04편: 도파로 모드 · 05편: 90° 도파로 굽힘 손실"
date: 2026-12-29
title: "Meep 예제 29 · 220 nm SOI S-Bend와 gdsfactory — 소자 역할, 설계 변수, 길이별 3D 투과율"
title_en: "Meep Example 29 · 220 nm SOI S-Bend with gdsfactory — Why It Matters, Design Parameters, and 3D Results"
lang: ko
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "3D 220 nm SOI 단일 길이 약 3분 (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, sbend]
image: /assets/meep/29/02_sparam_benchmark.ko.png
excerpt: "220 nm SOI 실리콘 포토닉스 칩의 기본 배선 소자인 S-Bend를 gdsfactory(.gds)로 설계하고, 가로 길이 L(2~12 µm)에 따른 3D Meep 가이드 투과율과 파운드리 최소 반경 기준을 확인합니다."
---
<h2 id="observe">1. 관찰 · 왜 실리콘 칩에는 S-Bend가 꼭 필요할까요?</h2>

실리콘 포토닉스 칩 위에서 빛이 다니는 도파로는 전자 회로의 구리 배선과 같습니다. 대부분의 상용 광반도체 파운드리는 **220 nm SOI(Silicon-on-Insulator)** 표준 웨이퍼를 쓰는데, 유리(`SiO2`, 굴절률 `1.44`) 속에 폭 `500 nm`, 두께 `220 nm`짜리 실리콘 선(`Si`, 굴절률 `3.48`)을 묻어 `1550 nm` 적외선 빛을 가두어 보냅니다.

칩 위에서 부품들을 연결하다 보면 높이가 서로 어긋난 두 포트를 이어야 할 때가 아주 많습니다.
- 방향성 결합기(Directional Coupler)에서 두 도파로를 `100~220 nm` 간격으로 바짝 붙였다가 다시 벌릴 때,
- 마하-젠더 변조기(MZM)에서 금속 전극을 올리기 위해 하나의 입력을 두 갈래 팔로 넓게 벌릴 때,
- 칩 안쪽의 촘촘한 회로들을 `127 µm` 간격의 외부 광섬유 어레이 포트로 펼칠 때 모두 **S-Bend**가 들어갑니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/00_sbend_applications.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/00_sbend_applications.ko.png' | relative_url }}" alt="gdsfactory로 생성한 220 nm SOI 실리콘 칩의 3가지 대표 S-Bend 응용 회로: (a) 방향성 결합기, (b) 마하-젠더 변조기·스위치, (c) 칩-광섬유 어레이 팬아웃" loading="eager"></a>
<figcaption>gdsfactory 부품(bend_s, mmi1x2, straight, taper)으로 직접 그린 세 가지 대표 광회로. 주황색으로 표시된 S-Bend가 도파로 간격을 좁히고 넓히는 모든 연결부에 쓰입니다.</figcaption>
</figure>

문제는 **가로 길이 `L`을 얼마나 줄 것인가**입니다. `L`을 너무 짧게 잡으면 커브가 급해져 빛이 유리 밖으로 새어 나가고, 필요 이상으로 길게 잡으면 수백 개의 S-Bend가 비싼 칩 면적을 낭비합니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" alt="220 nm SOI S-Bend 가로 길이 L(2~12 µm)에 따른 1550 nm 3D 가이드 모드 투과율(%)과 1500~1600 nm 파장 대역별 투과율 비교" loading="eager"></a>
<figcaption>gdsfactory 도면(.gds)을 그대로 불러와 계산한 3D 220 nm SOI 결과(Meep 1.33.0, Δy = 2.0 µm 오프셋). (a) 가로 길이 L이 6 µm 이상이 되면 파운드리 최소 곡률반경(3.5 µm)을 통과하며 투과율이 99.8% 이상으로 올라갑니다. (b) L = 8 µm에서는 1500~1600 nm 통신 대역 전체에서 99.9% 이상 평탄하게 유지됩니다.</figcaption>
</figure>

세로로 `2.0 µm` 어긋난 두 포트를 이을 때, 가로 길이 `L = 2.0 µm`에서는 가장 급한 커브 반경이 `0.65 µm`에 불과해 빛의 `28.7%`가 새어 나갑니다(3D 투과율 **71.3%**). 반면 **`L = 8.0 µm`**로 늘리면 최소 반경이 `6.67 µm`로 완만해지면서 **99.97%(손실 0.0012 dB)**가 출력 도파로로 그대로 전달됩니다.

<h2 id="predict">2. 예측 · 광학 손실만 작으면 바로 칩으로 제작해도 될까요?</h2>

<fieldset class="prediction">
<legend>위 그래프에서 L = 4 µm는 투과율이 99.1%로 꽤 높습니다. 그래도 실제 파운드리 제작용 도면에는 L = 6~8 µm를 쓰는 이유가 무엇일까요?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="drc"> L = 4 µm는 가장 급한 부분의 곡률반경이 2.09 µm라서 파운드리 최소 굽힘 반경 설계 규칙(보통 3.5~5 µm 이상)에 걸리기 때문이다.</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="absorption"> L = 4 µm에서는 실리콘 재료 자체가 빛을 흡수하기 때문이다.</label>
</fieldset>

첫 번째가 맞습니다. `1550 nm`에서 실리콘은 빛을 거의 흡수하지 않지만, 파운드리는 공정 재현성과 편광 혼선을 막기 위해 **최소 곡률반경 규칙(DRC, 여기서는 `R_min ≥ 3.5 µm`)**을 정해 둡니다. 세로 오프셋 `Δy = 2.0 µm`에서는 `L ≥ 5.2 µm`부터 반경이 `3.5 µm`를 넘기 때문에, 광학 투과율과 파운드리 규칙을 동시에 만족하는 안전 구간은 `L = 6~8 µm`입니다.

<h2 id="understand">3. 원리 · gdsfactory는 무엇이고 어떤 변수를 조절하나요?</h2>

{% include chapter-illustration.html %}

### gdsfactory란 무엇인가요?

광반도체 파운드리는 파이썬 수식을 받지 않고, 칩에 식각할 다각형 좌표가 담긴 **GDSII(`.gds`)** 마스크 도면 파일을 받습니다. **`gdsfactory`**는 광학 소자의 치수 몇 개만 주면 파운드리 규격에 맞는 `.gds` 도면을 자동으로 그려 주는 오픈소스 파이썬 레이아웃 도구입니다.

예전에는 FDTD 시뮬레이션용 도형과 테이프아웃용 `.gds` 도면을 따로 그리다 치수가 어긋나는 일이 잦았습니다. `gdsfactory`로 만든 `.gds` 파일을 Meep FDTD에 그대로 불러오면 **실제 웨이퍼에 새겨질 도형 그대로** 성능을 검증할 수 있습니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" alt="gdsfactory가 생성한 soi_sbend.gds의 설계 변수 L과 Δy, 500×220 nm SOI 단면도, L = 2 µm 및 L = 8 µm의 3D 1550 nm 전기장 분포" loading="lazy"></a>
<figcaption>(a) gdsfactory가 출력한 soi_sbend.gds 배치도와 조절 변수(L, Δy). 양쪽 직선 도파로는 초록 빗금 PML 흡수층 바깥까지 이어집니다. (b) 표준 220 nm SOI 도파로 단면(500 × 220 nm). (c, d) 3D 시뮬레이션 중앙 단면(z = 0)의 1550 nm 전기장 Re(Ey).</figcaption>
</figure>

### 우리가 조절하는 설계 변수

이 시뮬레이션에서 다루는 변수는 아래 네 가지뿐입니다.

| 변수 이름 | 기호 | 이 예제의 설정값 | 값을 키우면 어떻게 되나요? |
|---|---|---|---|
| **S-Bend 가로 길이** | `L` | **`2, 3, 4, 6, 8, 12 µm` 스윕** | 곡선이 완만해져 빛 누설이 줄어들지만 소자가 길어집니다. |
| **세로 높이 차이 (오프셋)** | `Δy` | `2.0 µm` 고정 | 같은 `L`에서 `Δy`가 커질수록 커브가 급해져 더 긴 `L`이 필요합니다. |
| **실리콘 코어 폭 × 두께** | `w × t` | `500 × 220 nm` (`SiO2` 클래딩) | `1550 nm` 기본 `TE0` 단일 모드를 안정적으로 가두는 표준 치수입니다. |
| **파운드리 최소 굽힘 반경** | `R_min` | `≥ 3.5 µm` 통과 기준 | `gdsfactory`가 곡선에서 가장 급한 지점의 반경을 자동 계산해 판정합니다. |

<h2 id="run">4. 실행 · AI 에이전트에게 시뮬레이션 지시하기</h2>

직접 수백 줄의 FDTD 코드를 타이핑하지 않고 AI 코딩 에이전트(Claude Code, Codex, Antigravity, Cursor 등)에게 시뮬레이션을 맡길 때는, **물리 조건과 경계 처리 규칙을 빠짐없이 적어 주는 것**이 핵심입니다. 아래 프롬프트를 그대로 입력하거나 변형해 사용하면 위 그래프와 동일한 검증 결과를 얻을 수 있습니다.

```text
220 nm SOI 실리콘 S-Bend를 gdsfactory(bend_s)로 설계해서 .gds 파일로 저장하고,
그 .gds 다각형을 그대로 3D Meep FDTD에 불러와 가로 길이 L = [2, 3, 4, 6, 8, 12] um별 투과율을 계산해 줘.

- 도파로 규격: 실리콘 코어 폭 500 nm, 두께 220 nm (n = 3.48), 상하좌우 SiO2 클래딩 (n = 1.44)
- S-Bend 치수: 세로 오프셋 dy = 2.0 um 고정, 각 L마다 최소 곡률반경 R_min과 3.5 um 기준 통과 여부 기록
- 광원 및 파장: 1500~1600 nm (중심 1550 nm) 기본 TE0 EigenModeSource
- 꼭 지킬 시뮬레이션 규칙 2가지:
  1. .gds에서 다각형을 읽을 때 KLayout의 $$$CONTEXT_INFO$$$ 빈 메타데이터 셀은 건너뛰고,
     입·출력 직선 도파로 끝이 1.0 um PML 흡수층을 완전히 관통하도록 연장할 것.
  2. 출력 단면의 단순 전체 전력(flux)이 아니라, 동일 폭 직선 기준 도파로 대비
     기본 TE0 가이드 모드 투과율(get_eigenmode_coefficients)과 반사손실(dB)을 구할 것.
```

### 프롬프트에 마지막 두 규칙을 꼭 넣어야 하는 이유

1. **"도파로 끝을 PML 바깥까지 연장할 것":** `.gds` 부품 포트 위치에서 실리콘이 딱 끊긴 채로 시뮬레이션하면, PML 앞에서 실리콘-유리 절단면이 거울처럼 작동해 빛의 **약 `11%`가 반사**(반사손실 `9.6 dB`)되고 투과율이 `92%` 근처로 떨어집니다.
2. **"단순 flux가 아니라 기본 `TE0` 모드 투과율을 구할 것":** `L = 2 µm`처럼 짧은 굽힘 뒤에서는 코어 밖으로 새어 나온 빛도 출력 모니터 창을 비스듬히 스쳐 지나갑니다. 단순 전력 합계로 재면 다음 도파로에 실리지 못하는 누설광까지 합산되어 투과율이 실제보다 `15~20%` 높게 착시됩니다.

<h2 id="interpret">5. 해석 · 길이 L을 바꿀 때 결과가 어떻게 달라지나요?</h2>

3D 220 nm SOI 시뮬레이션(`500 × 220 nm` 실리콘 코어, `1550 nm` 중심 파장)에서 가로 길이 `L`만 바꿨을 때의 결과표입니다. 데시벨 손실은 $\text{Loss (dB)} = -10\log_{10}(T)$이며 `0 dB`에 가까울수록 `100%` 통과를 뜻합니다.

| 가로 길이 `L` (`µm`) | 최소 굽힘 반경 `R_min` (`µm`) | 파운드리 규칙 (`≥ 3.5 µm`) | `1550 nm` 가이드 투과율 (%) | 삽입손실 (dB) | `1500~1600 nm` 대역 투과율 범위 |
|---|---|---|---|---|---|
| `2.0` | `0.65` | 미달 | **`71.30%`** | `1.47 dB` | `69.9% – 72.7%` |
| `3.0` | `1.31` | 미달 | **`93.85%`** | `0.28 dB` | `92.6% – 94.5%` |
| `4.0` | `2.09` | 미달 | **`99.14%`** | `0.038 dB` | `99.0% – 99.3%` |
| `6.0` | `4.06` | **통과** | **`99.82%`** | `0.008 dB` | `99.8% – 99.9%` |
| **`8.0` (`soi_sbend.gds`)** | **`6.67`** | **통과 (권장)** | **`99.97%`** | **`0.0012 dB`** | **`99.9% – 100.0%`** |
| `12.0` | `13.98` | **통과** | **`99.84%`** | `0.007 dB` | `99.8% – 100.0%` |

### 표에서 바로 읽는 설계 결론 세 줄

1. **`L = 2~3 µm` (너무 급한 구간):** 커브 반경이 `1.3 µm`보다 작아 빛이 코어를 따라 돌지 못하고 유리 클래딩으로 빠져나갑니다(`L = 2 µm`에서 약 `29%` 손실).
2. **`L = 4 µm` (광학 손실은 작지만 규칙 미달):** 투과율은 `99.1%`까지 올라오지만 최소 반경이 `2.09 µm`여서 일반적인 파운드리 설계 규칙(`3.5 µm`)을 통과하지 못합니다.
3. **`L = 6~8 µm` (실전 최적 선택):** 파운드리 반경 규칙을 여유 있게 통과하면서 `1500~1600 nm` 전 대역에서 **`99.8%` 이상(손실 `0.01 dB` 미만, 반사 `0.01%` 미만)**을 전달합니다. `12 µm`까지 늘려도 추가 이득이 거의 없으므로 면적과 공정 여유를 함께 잡은 **`L = 8.0 µm`**를 기본 도면(`soi_sbend.gds`)으로 선택합니다.

<h2 id="check">6. 확인 · 핵심만 짚어 보기</h2>

<details markdown="1"><summary>1. 세로 오프셋 Δy가 2 µm에서 4 µm로 두 배 커지면 같은 투과율을 얻기 위해 가로 길이 L은 어떻게 바꿔야 할까요?</summary>

늘려야 합니다. S-Bend의 최소 곡률반경은 대략 $R_{\min} \propto L^2 / \Delta y$ 비율을 따르므로, $\Delta y$가 2배 커지면 같은 $R_{\min}$을 유지하기 위해 가로 길이 $L$을 약 $\sqrt{2} \approx 1.41$배 이상 늘려 주어야 합니다.

</details>

<details markdown="1"><summary>2. AI 에이전트에게 .gds 기반 FDTD 코드를 요청할 때 도파로 양 끝 처리는 어떻게 지시해야 하나요?</summary>

시뮬레이션 상자 안의 PML 흡수층을 도파로가 끝까지 뚫고 지나가도록 직선 구간을 연장하라고 지시해야 합니다. PML 앞에서 도파로가 끊기면 그 단면에서 약 `11%`의 가짜 반사가 발생합니다.

</details>

<h2 id="reference">7. 다운로드 · .gds 도면, 실행 스크립트, Colab 노트북</h2>

전체 파이썬 코드와 생성된 `.gds` 마스크 파일, Colab GPU 실습 노트북은 아래에서 바로 내려받아 실행하거나 KLayout에서 열어 볼 수 있습니다.

- **파운드리 규격 GDSII 도면 (`L = 8.0 µm, Δy = 2.0 µm`):** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }})
- **Google Colab 실습 노트북 (무료 T4 / A100 GPU 지원):** [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [`Track6_01_SOI_SBend_GDS_FDTDX.ipynb` 다운로드]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }})
- **단독 실행 Python 스크립트 & 결과 JSON:** [`code/soi_sbend_gds.py` (Meep)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py` (3D JAX GPU)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
- **참고 문서:** [Meep · GDSII Import](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [gdsfactory 공식 문서](https://gdsfactory.github.io/gdsfactory/) · [04 · 직선 도파로]({{ '/straight-waveguide/' | relative_url }}) · [05 · 90° 도파로 굽힘]({{ '/waveguide-bend-90/' | relative_url }})
