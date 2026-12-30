---
layout: lesson
permalink: /soi-directional-coupler-gds/
lesson_title: "두 실리콘 도파로를 얼마나 나란히 두어야 빛이 50:50으로 나뉠까요?"
lesson_summary: "실리콘 포토닉스 칩에서 방향성 결합기(Directional Coupler)가 쓰이는 세 가지 대표 회로, gdsfactory가 도면(.gds)을 만드는 원리, AI 에이전트용 3D FDTD 프롬프트 조건, 그리고 결합 길이 L_c에 따른 Through·Cross 분기비를 살펴봅니다."
lesson_goals:
  - "220 nm SOI 칩에서 방향성 결합기가 광스위치, 파워 모니터, 링 필터에 어떻게 쓰이는지 설명한다."
  - "gdsfactory로 4-포트 방향성 결합기(.gds)를 생성하고 AI 에이전트에게 3D FDTD 검증을 지시할 때 필요한 경계·모드 측정 조건을 익힌다."
  - "직선 결합 길이 L_c(0~23 µm)에 따른 Through·Cross 출력 교환과 S-Bend 사전 결합 효과를 읽어 정확한 50:50 분배 길이를 고른다."
lesson_prerequisites: "04편: 도파로 모드 · 29편: 220 nm SOI S-Bend와 gdsfactory"
date: 2026-12-30
title: "Meep 예제 30 · 220 nm SOI 방향성 결합기와 gdsfactory: 50:50 광분배기 GDSII 설계"
title_en: "Meep Example 30 · 220 nm SOI Directional Coupler with gdsfactory: Design a 50:50 Splitter in GDSII"
lang: ko
translation_key: soi-directional-coupler-gds
series: meep-examples
part: 30
level: intermediate
runtime: "3D 220 nm SOI 단일 결합 길이 약 10분 (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, directional-coupler, splitter]
image: /assets/meep/30/02_coupler_results.ko.png
excerpt: "220 nm SOI 방향성 결합기(간격 150 nm)를 gdsfactory(.gds)로 설계하고, 3D Meep에서 결합 길이 L_c(0~23 µm)에 따른 50:50 분기 조건과 S-Bend 사전 결합 효과를 확인합니다."
---
<h2 id="observe">1. 관찰 · 왜 실리콘 칩에는 방향성 결합기가 꼭 필요할까요?</h2>

표준 **220 nm SOI** 광반도체 웨이퍼에서 `1550 nm` 적외선 빛은 폭 `500 nm`, 두께 `220 nm`인 실리콘 코어(`n = 3.48`)를 따라 흐르지만, 전기장의 가장자리 꼬리(소산파, evanescent tail)는 주변 `SiO2` 유리(`n = 1.44`) 쪽으로 `100~200 nm`가량 살짝 번져 나옵니다. 두 실리콘 도파로를 `150 nm` 간격으로 나란히 붙여 놓으면 도파로가 서로 닿지 않아도 이 소산파 꼬리가 겹치면서 한쪽 도파로의 빛이 옆 도파로로 매끄럽게 넘어갑니다. 이 4-포트 소자가 **방향성 결합기(Directional Coupler)**입니다.

실제 실리콘 포토닉스 칩에서는 나란히 달리는 길이 `L_c`만 조절해 원하는 분기비를 얻습니다.
- **2×2 마하-젠더 광스위치 및 변조기:** 앞단 `50:50` 결합기가 입력 빛을 두 위상 변조 팔로 똑같이 나누고, 뒷단 `50:50` 결합기가 두 빛을 다시 합쳐 출력 포트를 전환합니다.
- **5~10% 인라인 파워 탭 모니터:** 짧은 결합기로 신호의 일부만 살짝 덜어내 온칩 저마늄(Ge) 포토다이오드로 보내면 통신을 끊지 않고도 레이저 세기를 실시간으로 감시할 수 있습니다.
- **버스-링 공진기 파장 필터:** 직선 버스 도파로와 원형 링 도파로 사이의 좁은 결합 구간이 특정 공진 파장만 링 안으로 넘겨 줍니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/00_coupler_applications.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/00_coupler_applications.ko.png' | relative_url }}" alt="gdsfactory로 생성한 220 nm SOI 실리콘 칩의 3가지 대표 방향성 결합기 회로: (a) 2x2 마하-젠더 스위치, (b) 5~10% 파워 탭 모니터와 Ge 포토다이오드, (c) 버스-링 파장 필터" loading="eager"></a>
<figcaption>gdsfactory 부품(coupler, mzi, coupler_ring, ge_detector_straight_si_contacts)으로 그린 세 가지 대표 광회로. 주황색으로 강조된 구간이 두 도파로 사이에서 빛을 원하는 비율로 나누는 방향성 결합기입니다.</figcaption>
</figure>

설계자가 답해야 할 질문은 명확합니다. 간격을 `g = 150 nm`로 고정했을 때, **직선 결합 길이 `L_c`를 몇 `µm`로 그려야 정확히 `50:50`으로 나뉠까요?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/02_coupler_results.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/02_coupler_results.ko.png' | relative_url }}" alt="220 nm SOI 방향성 결합기의 직선 결합 길이 L_c(0~23 µm)에 따른 1550 nm Through·Cross 가이드 출력 비율(%)과 L_c = 9.7 µm에서의 1500~1600 nm 파장 스펙트럼" loading="eager"></a>
<figcaption>gdsfactory 도면(.gds)을 그대로 불러와 계산한 3D 220 nm SOI 결과(Meep 1.33.0, 간격 g = 150 nm, S-Bend 최소 반경 7.67 µm). (a) 직선 길이 L_c = 9.7 µm에서 하단 Through 49.5%와 상단 Cross 49.5%로 나뉘며, L_c = 22.0 µm에서는 99.0%가 상단 도파로로 넘어갑니다. (b) L_c = 9.7 µm 결합기의 1500~1600 nm C-Band 파장 응답.</figcaption>
</figure>

3D 시뮬레이션 결과를 보면 **`L_c = 9.7 µm`**에서 하단 직진(Through) 포트 **`49.53%`**, 상단 결합(Cross) 포트 **`49.55%`**로 균등하게 나뉘며 두 출력의 합은 **`99.08%`**(초과 손실 `0.040 dB`)에 달합니다.

<h2 id="predict">2. 예측 · 왜 순수 직선 공식(12.2 µm)보다 짧은 9.7 µm에서 50:50이 될까요?</h2>

<fieldset class="prediction">
<legend>150 nm 간격으로 놓인 두 직선 도파로의 3D 맥놀이 길이(100% 전이 길이)는 L_π = 24.42 µm여서, 순수 직선 공식대로라면 절반인 0.5 L_π = 12.2 µm 근처에서 50:50이 되어야 합니다. 실제 .gds 도면에서는 왜 약 2.5 µm 더 짧은 L_c = 9.7 µm에서 50:50 분기가 일어날까요?</legend>
<label><input type="radio" name="soi-dc-gds-prediction" value="sbend"> 양쪽 S-Bend가 4.0 µm 간격에서 150 nm 간격으로 좁혀지고 벌어지는 동안에도 두 도파로 사이에 이미 추가 결합(L_c = 0 µm에서 2.41%, 유효 결합 길이 약 2.4 µm)이 일어나기 때문이다.</label>
<label><input type="radio" name="soi-dc-gds-prediction" value="loss"> 결합 구간 안에서 실리콘 재료가 빛을 흡수해 사라지기 때문이다.</label>
</fieldset>

첫 번째가 맞습니다. 실제 칩 도면에서는 두 도파로를 멀리 떨어진 위치(`4.0 µm` 간격)에서 `150 nm` 간격까지 부드럽게 데려오고 다시 떼어 놓기 위해 앞뒤에 S-Bend(`dx = 8.0 µm`, 최소 반경 `7.67 µm`)가 붙습니다. 직선 구간이 전혀 없는 `L_c = 0.0 µm`에서도 이 S-Bend 접근·이탈 구간만으로 빛의 **`2.41%`**(유효 직선 결합 길이 약 `2.4 µm` 분량)가 이미 위쪽 도파로로 넘어갑니다. 그래서 `.gds` 도면을 통째로 3D FDTD에 넣어 검증하지 않고 직선 공식만 써서 `11.2 µm` 이상으로 마스크를 그리면 Cross 포트로 `59.0%` 이상 넘어가는 과결합 오차가 생깁니다.

<h2 id="understand">3. 원리 · gdsfactory 도면과 두 슈퍼모드의 맥놀이</h2>

{% include chapter-illustration.html %}

### gdsfactory는 방향성 결합기를 어떻게 그리나요?

`gdsfactory`의 기본 결합기 부품인 `gf.components.coupler(gap, length, dy, dx)`는 네 개의 포트(`o1` 하단 입력, `o2` 상단 격리 포트, `o3` 상단 Cross 출력, `o4` 하단 Through 출력)를 가진 대칭 `.gds` 마스크를 자동으로 생성합니다. 앞편(29편)에서 다룬 S-Bend 두 쌍이 좌우에서 도파로 간격을 `dy = 4.0 µm`에서 `gap = 0.15 µm`로 좁혔다가 다시 벌려 주며, 이때 S-Bend 최소 곡률반경은 **`7.67 µm`**로 파운드리 설계 규칙(`≥ 3.5 µm`)을 여유 있게 통과합니다.

두 도파로가 `150 nm` 간격으로 나란히 놓인 중앙 단면에서는 대칭 짝수 슈퍼모드(`n_even = 2.3939`)와 반대칭 홀수 슈퍼모드(`n_odd = 2.3621`)가 서로 다른 위상 속도로 진행합니다. 두 슈퍼모드의 위상차가 $\pi$만큼 벌어져 빛이 반대편 도파로로 완전히 건너가는 순수 직선 맥놀이 길이는 $L_\pi = \lambda_0 / (2\,\Delta n_{\text{eff}}) = 24.42\text{ µm}$이며, 여기에 양쪽 S-Bend의 유효 결합 길이가 더해져 실제 분기 비율이 결정됩니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/30/01_coupler_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/30/01_coupler_layout_dft.ko.png' | relative_url }}" alt="gdsfactory가 생성한 soi_directional_coupler_5050.gds 도면과 변수 표기, 150 nm 간격의 220 nm SOI 결합 단면도, L_c = 9.7 µm 및 L_c = 22.0 µm의 3D 1550 nm 전기장 Re(Ey)" loading="lazy"></a>
<figcaption>(a) gdsfactory가 생성한 soi_directional_coupler_5050.gds 도면(결합 길이 L_c, 간격 g = 150 nm, 4개 포트 모니터와 1.0 µm PML). (b) 결합 구간 단면과 3D 짝·홀 슈퍼모드 유효굴절률. (c, d) 3D 시뮬레이션 중앙 평면(z = 0)의 1550 nm 정상상태 전기장 Re(Ey).</figcaption>
</figure>

### 우리가 조절하는 설계 변수

| 변수 이름 | 기호 | 이 예제의 설정값 | 값을 키우면 어떻게 되나요? |
|---|---|---|---|
| **직선 결합 길이** | `L_c` | **`0, 4, 8, 9.7, 11.2, 15, 19, 22, 23 µm`** | 두 도파로가 나란히 달리는 거리가 길어져 Cross 포트로 넘어가는 비율이 주기적으로 바뀝니다. |
| **도파로 사이 결합 간격** | `g` | `150 nm` (`0.15 µm`) 고정 | 간격이 넓어지면 소산파 겹침이 약해져 같은 분기비를 얻기 위해 훨씬 긴 `L_c`가 필요합니다. |
| **S-Bend 연결 구간** | `dx × dy` | `8.0 × 4.0 µm` (`R_min = 7.67 µm`) | 외부 포트 간격(`4.0 µm`)을 확보하면서 파운드리 최소 반경 규칙(`≥ 3.5 µm`)을 만족합니다. |
| **실리콘 코어 폭 × 두께** | `w × t` | `500 × 220 nm` (`SiO2` 클래딩) | `1550 nm` 기본 `TE0` 단일 모드를 가두는 표준 220 nm SOI 도파로 규격입니다. |

<h2 id="run">4. 실행 · AI 에이전트에게 시뮬레이션 지시하기</h2>

4-포트 결합기는 입·출력 도파로가 네 갈래여서 경계나 모니터 창 위치를 조금만 잘못 잡아도 PML과 겹치거나 옆 포트 빛이 섞여 들어갑니다. AI 코딩 에이전트에게 아래 프롬프트를 그대로 주면 도면 생성부터 3D 분기비 스윕까지 정확하게 재현할 수 있습니다.

```text
220 nm SOI 4-포트 방향성 결합기를 gdsfactory(coupler)로 설계해 .gds 파일로 저장하고,
그 .gds 다각형을 그대로 3D Meep FDTD에 불러와 직선 결합 길이 L_c = [0, 4, 8, 9.7, 11.2, 15, 19, 22, 23] um별 분기비를 계산해 줘.

- 도파로 규격: 실리콘 코어 폭 500 nm x 두께 220 nm (n = 3.48), 상하좌우 SiO2 유리 클래딩 (n = 1.44)
- 결합기 치수: 결합 간격 gap = 0.15 um 고정, 양쪽 S-Bend는 dx = 8.0 um, 외곽 포트 중심 간격 dy = 4.0 um (최소 곡률반경 3.5 um 이상 확인)
- 광원 및 파장: 좌측 하단 포트(o1)에 1500~1600 nm (중심 1550 nm) 기본 TE0 EigenModeSource 입사
- 꼭 지킬 시뮬레이션 규칙 2가지:
  1. .gds에서 KLayout의 $$$CONTEXT_INFO$$$ 빈 셀은 건너뛰고 결합기 중심을 원점에 맞춘 뒤,
     네 개의 입·출력 직선 도파로 끝이 모두 1.0 um PML 흡수층을 완전히 관통하도록 연장할 것
     (각 포트의 폭 2.0 um 모드 모니터 창은 PML 안쪽 경계에서 최소 0.5 um 이상 떨어뜨릴 것).
  2. 동일 폭 직선 기준 도파로 대비 우측 하단 Through 포트(o4)와 우측 상단 Cross 포트(o3)의
     기본 TE0 가이드 모드 출력 비율(get_eigenmode_coefficients, %)과 초과 손실(dB)을 구할 것.
```

### 프롬프트의 두 가지 시뮬레이션 규칙이 중요한 이유

1. **네 포트 도파로의 PML 관통과 모니터 간격 확보:** 네 갈래 도파로 중 하나라도 PML 앞에서 끊기면 절단면 반사(`~11%`)가 결합기 내부로 되돌아와 분기비 파형이 일그러집니다. 또한 외곽 포트 중심(`y = ±2.0 µm`)에 놓인 폭 `2.0 µm` 모드 창이 PML과 겹치지 않도록 세로 셀 크기를 `9.0 µm`(`1.0 µm` PML 제외 유효 폭 `±3.5 µm`)로 잡아야 고유모드 적분이 정확합니다.
2. **모드 계수(`get_eigenmode_coefficients`)로 Through와 Cross를 각각 분리 측정:** 두 출력 도파로가 `4.0 µm` 간격으로 나란히 놓여 있으므로, 각 포트 중심에서 기본 `TE0` 가이드 모드 계수만 추출하고 동일 격자 직선 도파로 입력으로 정규화해야 두 포트의 분기비(`%`)와 실제 초과 손실(`dB`)을 오차 없이 읽을 수 있습니다.

<h2 id="interpret">5. 해석 · 결합 길이 L_c를 바꿀 때 분기비가 어떻게 달라지나요?</h2>

3D 220 nm SOI 시뮬레이션(`1550 nm` 중심 파장, `gap = 150 nm` 고정)에서 직선 결합 길이 `L_c`에 따른 두 출력 포트의 가이드 전력 비율입니다. 초과 손실은 $\text{Excess Loss (dB)} = -10\log_{10}(T_{\text{through}} + T_{\text{cross}})$이며 `0 dB`에 가까울수록 두 출력 포트로 빛이 손실 없이 나뉘었음을 뜻합니다.

| 직선 결합 길이 `L_c` (`µm`) | Through 포트 `o4` (%) | Cross 포트 `o3` (%) | 총 가이드 출력 (%) | 초과 손실 (dB) | 동작 영역 |
|---|---:|---:|---:|---:|---|
| `0.0` | `97.12%` | `2.41%` | `99.53%` | `0.021 dB` | S-Bend 접근·이탈부 사전 결합만 존재 |
| `4.0` | `83.13%` | `16.06%` | `99.20%` | `0.035 dB` | 인라인 탭 모니터 · 비대칭 분기 |
| `8.0` | `60.53%` | `38.49%` | `99.01%` | `0.043 dB` | 하단 Through 우세 분기 |
| **`9.7` (`.gds`)** | **`49.53%`** | **`49.55%`** | `99.08%` | `0.040 dB` | **50:50 균등 분배기 (`soi_directional_coupler_5050.gds`)** |
| `11.2` | `40.01%` | `59.04%` | `99.05%` | `0.041 dB` | 사전 결합 무시 시 과결합 구간 |
| `15.0` | `18.26%` | `80.65%` | `98.91%` | `0.048 dB` | 상단 Cross 우세 구간 |
| `19.0` | `3.39%` | `95.64%` | `99.03%` | `0.042 dB` | 상단 교차 전이 접근 |
| `22.0` | `0.01%` | `98.97%` | `98.98%` | `0.044 dB` | **최대 교차 전이 (Full Crossover)** |
| `23.0` | `0.52%` | `98.36%` | `98.88%` | `0.049 dB` | 정점 통과 후 재귀 시작 |

### 표에서 바로 읽는 설계 결론 세 줄

1. **`L_c = 0 µm`에서도 S-Bend만으로 `2.41%`가 결합됩니다:** 직선 평행 구간이 전혀 없어도 좌우 S-Bend가 `150 nm` 간격으로 다가오고 멀어지는 동안 유효 길이 약 `2.4 µm` 분량의 소산파 결합이 일어납니다.
2. **실제 `.gds`의 `50:50` 최적 길이는 `L_c = 9.7 µm`입니다:** S-Bend 사전 결합을 무시하고 직선 반주기(`12.2 µm` 또는 `11.2 µm`)를 그대로 넣으면 `40.0% : 59.0%`처럼 Cross 쪽으로 과결합됩니다. **`L_c = 9.7 µm`**(`soi_directional_coupler_5050.gds`)에서 **`49.53% : 49.55%`** 균등 분기가 달성되며, **`L_c = 22.0 µm`**에서는 **`98.97%`**가 반대편 도파로로 넘어갑니다.
3. **파장에 따른 분기비 변화(`1500~1600 nm`):** 파장이 길어질수록 모드가 유리 간격 쪽으로 더 넓게 퍼져 결합이 강해지므로, `L_c = 9.7 µm` 결합기의 Cross 출력은 `1500 nm`에서 **`36.8%`**, `1550 nm`에서 **`49.5%`**, `1600 nm`에서 **`65.5%`**로 증가합니다. 더 넓은 파장 대역에서 평탄한 `50:50` 분기가 필요할 때는 다음 편에서 다룰 다중모드 간섭계(MMI) 분배기를 사용합니다.

<h2 id="check">6. 확인 · 핵심만 짚어 보기</h2>

<details markdown="1"><summary>1. 결합 간격 g를 150 nm에서 200 nm로 넓히면 50:50 분기에 필요한 직선 길이 L_c는 어떻게 바뀔까요?</summary>

길어집니다. 간격이 넓어지면 이웃 도파로와 겹치는 소산파 꼬리가 지수함수적으로 약해져 두 슈퍼모드의 유효굴절률 차이 $\Delta n_{\text{eff}}$가 작아지고, 맥놀이 길이 $L_\pi$가 약 `1.5`배 이상 늘어나기 때문입니다.

</details>

<details markdown="1"><summary>2. 왜 직선 도파로 공식 0.5 L_π를 그대로 마스크 도면에 넣으면 50:50보다 Cross 출력이 더 크게 나올까요?</summary>

직선 공식 $0.5 L_\pi$는 평행 직선 구간만 계산하지만, 실제 `.gds` 도면에서는 앞뒤 S-Bend가 간격을 좁히고 넓히는 동안에도 약 `2.4 µm` 분량의 추가 결합(`L_c = 0 µm`에서 `2.41%`)이 더해지기 때문입니다.

</details>

<h2 id="reference">7. 다운로드 · .gds 도면, 실행 스크립트, Colab 노트북</h2>

생성된 `50:50` 방향성 결합기 `.gds` 마스크 도면과 3D 시뮬레이션 코드, Colab 실습 노트북을 아래에서 바로 내려받을 수 있습니다.

- **파운드리 규격 50:50 결합기 GDSII 도면 (`L_c = 9.7 µm, g = 150 nm`):** [`assets/gds/soi_directional_coupler_5050.gds`]({{ '/assets/gds/soi_directional_coupler_5050.gds' | relative_url }})
- **Google Colab 실습 노트북:** [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_02_SOI_Directional_Coupler_GDS.ipynb) · [`Track6_02_SOI_Directional_Coupler_GDS.ipynb` 다운로드]({{ '/notebooks/Track6_02_SOI_Directional_Coupler_GDS.ipynb' | relative_url }})
- **단독 실행 3D Meep 스크립트 & 결과 JSON:** [`code/soi_directional_coupler_gds.py`]({{ '/code/soi_directional_coupler_gds.py' | relative_url }}) · [`assets/meep/30/result.json`]({{ '/assets/meep/30/result.json' | relative_url }})
- **참고 문서:** [29 · 220 nm SOI S-Bend와 gdsfactory]({{ '/soi-sbend-gds/' | relative_url }}) · [Meep · GDSII Import](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · coupler.py](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory 공식 문서](https://gdsfactory.github.io/gdsfactory/)
