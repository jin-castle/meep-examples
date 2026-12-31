---
layout: lesson
permalink: /soi-microring-add-drop-gds/
lesson_title: "마이크로링 Add-Drop 필터는 여러 파장 중 원하는 파장 하나만 어떻게 골라낼까요?"
lesson_summary: "gdsfactory로 4-포트 220 nm SOI 마이크로링 Add-Drop 파장 필터(.gds)를 설계하고, 멀티코어 3D Meep에서 버스-링 결합 간격(gap = 80~155 nm)에 따른 공진 Drop 전달률, Through 소광, 자유 스펙트럼 간격(FSR), 품질 계수(Q)를 검증합니다."
lesson_goals:
  - "220 nm SOI 칩에서 마이크로링 Add-Drop 필터가 다채널 WDM 파장 역다중화기(Demux), 열광학 파장 잠금 필터, 이중 링 Vernier 필터에 어떻게 쓰이는지 설명한다."
  - "gdsfactory(ring_double)로 4-포트 마이크로링 .gds 마스크를 생성하고, 역방향(-x) Drop 포트 보정과 고밀도 파장 샘플링을 포함해 AI 에이전트에게 3D FDTD 스윕을 지시한다."
  - "버스-링 결합 간격(gap)이 80 nm에서 155 nm로 넓어질 때 통과대역폭(FWHM), 품질 계수(Q), 공진 Drop 효율 및 파운드리 최소 간격 DRC(>= 130 nm)가 어떻게 달라지는지 읽는다."
lesson_prerequisites: "12편: 링 공진기 Q와 FSR · 30편: 220 nm SOI 방향성 결합기"
date: 2026-12-31
title: "Meep 예제 33 · 220 nm SOI 마이크로링 Add-Drop 필터와 gdsfactory: 임계 결합, FSR, Q GDSII 설계"
title_en: "Meep Example 33 · 220 nm SOI Microring Add-Drop Filter with gdsfactory: Critical Coupling, FSR & Q in GDSII"
lang: ko
translation_key: soi-microring-add-drop-gds
series: meep-examples
part: 33
level: intermediate
runtime: "멀티코어 MPICH 3D 220 nm SOI 결합 간격 스윕 (Meep 1.33.0, 8코어 듀얼 클러스터)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, microring, ring-resonator, add-drop-filter, wdm]
image: /assets/meep/33/02_microring_results.ko.png
excerpt: "4-포트 220 nm SOI 마이크로링 Add-Drop 파장 필터(.gds)를 설계하고, 3D Meep에서 버스-링 결합 간격(80~155 nm)에 따른 공진 Drop 전달률, Through 소광, FSR 및 품질 계수(Q)를 검증합니다."
---
<h2 id="observe">1. 관찰 · 한 가닥 광도파로에 섞인 여러 파장 중 원하는 파장 하나만 빼내려면?</h2>

앞선 30~32편의 방향성 결합기, `1×2` MMI, 마하-젠더 스위치는 넓은 파장 대역을 한꺼번에 나누거나 껐다 켜는 소자였습니다. 반면 광데이터센터 트랜시버처럼 하나의 `500 × 220 nm` 실리콘 버스 도파로에 `λ1, λ2, λ3, λ4` 여러 파장 채널을 동시에 실어 보내는 **파장분할다중화(WDM)** 칩에서는, 특정 파장 하나만 골라 옆 도파로로 빼내는 날카로운 주파수 선택기가 필요합니다. 고리 둘레 $L_{\text{rt}}$가 파장의 정수배($m\lambda = n_{\text{eff}} L_{\text{rt}}$)와 정확히 맞아떨어지는 파장만 가두어 상단 버스로 넘겨주는 **마이크로링 Add-Drop 필터**가 바로 그 역할을 맡습니다.

- **다채널 WDM 파장 역다중화기(Demux) & 수신기:** 공통 입력 버스를 따라 반경이 조금씩 다른 마이크로링들을 나란히 배치하면 각 링이 자기 공진 파장(`λ1~λ4`)만 상단 `Drop` 포트로 빼내 각각의 `Ge` 광검출기로 전달합니다.
- **열광학 파장 잠금(Wavelength-Locked) 필터 및 링 변조기:** 링 위에 `TiN` 마이크로 히터를 얹어 온도·공정 편차로 흔들린 공진 파장을 레이저 채널에 정확히 고정합니다.
- **이중 결합 링(Vernier / 고차 CROW) 협대역 필터:** 반경이 다른 두 링을 직렬 결합하면 자유 스펙트럼 간격(`FSR`)이 넓어지고 통과대역 꼭대기가 평탄한 상자형 파장 필터가 됩니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/00_microring_applications.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/00_microring_applications.ko.png' | relative_url }}" alt="gdsfactory로 생성한 220 nm SOI 마이크로링 Add-Drop 필터 응용 회로 3종: (a) 4채널 WDM 파장 역다중화기와 Ge 광검출기, (b) TiN 히터 파장 가변 링 필터, (c) 이중 결합 링 Vernier 필터" loading="eager"></a>
<figcaption>gdsfactory 부품(ring_double, ring_single)으로 구성한 세 가지 온칩 마이크로링 회로. 주황색이 공진 링과 결합 구간, 파란색이 입·출력 실리콘 버스 도파로, 노란색이 TiN 파장 튜닝 히터, 청록색이 Ge 광검출기입니다.</figcaption>
</figure>

반경 `R = 3.60 µm`(파운드리 최소 곡률 `≥ 3.5 µm` 통과), 직선 결합 길이 `L_x = 5.50 µm`(한 바퀴 둘레 `L_rt = 33.62 µm`)인 `220 nm SOI` 레이스트랙 마이크로링에서 **버스 도파로와 링 사이의 결합 간격 `gap`을 `80 nm`에서 `155 nm`까지 넓히면 공진 `Drop` 효율, `Through` 소광비, 채널 선폭(`FWHM`), 품질 계수(`Q`)는 어떻게 달라질까요?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/02_microring_results.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/02_microring_results.ko.png' | relative_url }}" alt="220 nm SOI 마이크로링 Add-Drop 필터의 버스-링 결합 간격(80~155 nm)에 따른 공진 Drop/Through 투과율과 품질 계수 Q, 그리고 1500~1600 nm C-Band 다채널 공진 스펙트럼" loading="eager"></a>
<figcaption>gdsfactory 도면(.gds)을 그대로 불러와 301개 파장(0.33 nm 간격)에서 계산한 3D 220 nm SOI 결과(MPICH Meep 1.33.0, R = 3.60 µm, L_x = 5.50 µm). (a) 파운드리 최소 간격 규칙(>= 130 nm)을 통과하는 gap = 135 nm(soi_microring_add_drop.gds)에서 공진 파장(1542.47 nm)의 91.4%가 Drop 포트로 전달되고 Through 포트는 0.40%(24.0 dB 소광)로 억제되며 Q = 658(선폭 2.35 nm)을 달성합니다. (b) 1500~1600 nm C-Band 전역에 FSR = 17.29 nm 간격으로 6개의 날카로운 WDM 채널이 형성됩니다.</figcaption>
</figure>

3D FDTD 계산 결과, 파운드리 최소 간격 규칙(`≥ 130 nm`)을 만족하는 **`gap = 135 nm` (`soi_microring_add_drop.gds`)**는 공진 파장(`1542.47 nm`)에서 입력 빛의 **`91.44%`**를 상단 `Drop` 포트로 빼내고 하단 `Through` 잔류 전력을 **`0.40%` (`24.0 dB` 소광)**까지 눌러 주며, 반파장 떨어진 비공진 파장(`1551.1 nm`)에서는 **`96.5%`**를 손실 없이 `Through` 포트로 통과시킵니다.

<h2 id="predict">2. 예측 · 하단 왼쪽(o1)에서 오른쪽(+x)으로 쏜 공진 파장은 상단 버스의 어느 쪽 포트로 나올까요?</h2>

<fieldset class="prediction">
<legend>하단 버스 왼쪽 포트(o1)에서 +x 방향(왼쪽 -> 오른쪽)으로 입사한 공진 파장이 하단 결합기를 통해 링 안으로 올라탔습니다. 링을 따라 돈 이 빛이 상단 버스로 넘어갈 때, 상단 왼쪽 포트(o3)와 상단 오른쪽 포트(o4) 중 어디로 빠져나올까요?</legend>
<label><input type="radio" name="soi-ring-gds-prediction" value="top-left"> 하단에서 +x로 결합된 파동은 링을 반시계 방향(CCW: 하단 +x -> 우측 위쪽 -> 상단 -x)으로 순환하므로, 상단 결합기에서는 왼쪽(-x 방향)으로 진행하며 상단 왼쪽 Drop 포트(o3)로 빠져나온다.</label>
<label><input type="radio" name="soi-ring-gds-prediction" value="top-right"> 입사파가 +x 방향이었으므로 상단 버스에서도 그대로 오른쪽(+x)으로 진행해 상단 오른쪽 포트(o4)로 빠져나온다.</label>
</fieldset>

첫 번째(**상단 왼쪽 `o3` 포트, `-x` 역방향**)가 맞습니다. 하단 버스에서 오른쪽(`+x`)으로 달리던 파동이 링의 아랫변에 결합하면 링 내부를 **반시계 방향(CCW)**으로 돕니다. 반 바퀴를 돌아 링의 윗변에 도달했을 때 파동의 진행 방향은 자연스럽게 왼쪽(`-x`)이 되므로, 위상 정합 조건에 의해 상단 버스에서도 **왼쪽(`-x`)으로 진행하는 모드**만 여기되어 상단 왼쪽 **`Drop` 포트(`o3`)**로 나옵니다. 반면 상단 오른쪽 **`Add` 포트(`o4`)**로 새는 순방향 누설은 전 대역에서 `0.1%` 미만으로 격리됩니다.

<h2 id="understand">3. 원리 · 공진 간격(FSR), 대칭 Add-Drop 임계 결합, 품질 계수(Q)</h2>

{% include chapter-illustration.html %}

### 왜 공진 파장에서만 `Through`가 꺼지고 `Drop`으로 넘어갈까요?

`gf.components.ring_double`이 만드는 레이스트랙 공진기는 반경 $R = 3.60\text{ }\mu\text{m}$인 원형 굽힘 두 개와 길이 $L_x = 5.50\text{ }\mu\text{m}$인 직선 결합 구간 두 개로 이루어져 한 바퀴 둘레가 $L_{\text{rt}} = 2\pi R + 2L_x = 33.62\text{ }\mu\text{m}$입니다. 파장 분산(색분산)을 포함한 인접 공진 채널 사이의 간격인 **자유 스펙트럼 간격(FSR)**은 위상굴절률 $n_{\text{eff}}$가 아니라 **군굴절률 $n_g = n_{\text{eff}} - \lambda\frac{dn_{\text{eff}}}{d\lambda}$**가 결정합니다.

$$\text{FSR} = \frac{\lambda_0^2}{n_g\,L_{\text{rt}}} = \frac{(1.55\text{ }\mu\text{m})^2}{3.960 \times 33.62\text{ }\mu\text{m}} = 18.05\text{ nm} \quad (\text{3D FDTD 실측 평균 FSR} = 17.29\text{ nm})$$

또한 하단 결합기와 상단 결합기의 간격 `gap`을 대칭($\kappa_1 = \kappa_2 = \kappa$)으로 맞추면, 상단 `Drop` 버스가 하단 입력 버스에 대한 **정합 부하(matched load)** 역할을 합니다. 링 한 바퀴 고유 굽힘 손실이 결합률보다 훨씬 작을 때($1 - a^2 \ll \kappa^2$), 공진 파장에서 링 안에 축적된 순환 파동은 매 바퀴마다 하단 `Through` 버스 직진파와 정확히 반대 위상($\pi$)·같은 크기로 간섭해 **`Through` 출력을 `0%` 가까이로 상쇄(임계 부하 결합)**시키고 에너지를 상단 `Drop` 포트(`o3`)로 집중시킵니다. 이때 결합 간격 `gap`이 넓어질수록 한 바퀴당 빠져나가는 비율 $\kappa^2$가 작아져 링 안에 빛이 더 오래 머물고, **부하 품질 계수 $Q_L$**은 반비례해 커집니다.

$$Q_L = \frac{\lambda_{\text{res}}}{\text{FWHM}} \approx \frac{\pi\,n_g\,L_{\text{rt}}}{\lambda_0\,\kappa^2(\text{gap})}$$

<figure class="lesson-figure">
<a href="{{ '/assets/meep/33/01_microring_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/33/01_microring_layout_dft.ko.png' | relative_url }}" alt="gdsfactory가 생성한 4-포트 soi_microring_add_drop.gds 도면, 버스-링 결합 단면과 군굴절률 FSR 검증, 공진 파장 및 비공진 파장에서의 3D 정상상태 전기장 Re(Ey)" loading="lazy"></a>
<figcaption>(a) 4-포트 soi_microring_add_drop.gds 도면(R = 3.60 µm, L_x = 5.50 µm, gap = 135 nm, 1.0 µm PML). (b) 버스-링 결합 단면과 3D 군굴절률 기반 FSR 검산. (c) 공진 파장(1542.47 nm)에서는 링 내부 정상파가 강하게 증폭되어 상단 왼쪽 Drop 포트(o3)로 91.4%가 나가고 Through는 소광되며, (d) 비공진 파장(1551.06 nm)에서는 링이 비어 있고 하단 Through 포트(o2)로 96.5%가 직진합니다.</figcaption>
</figure>

### 우리가 조절하는 설계 변수

| 변수 이름 | 기호 | 이 예제의 설정값 | 값을 키우면 어떻게 되나요? |
|---|---|---|---|
| **버스-링 결합 간격** | `gap` | **`80, 105, 135, 155 nm`** | 결합률 $\kappa^2$가 지수적으로 줄어들어 선폭(`FWHM`)이 좁아지고 품질 계수(`Q`)와 채널 선택도가 크게 높아집니다. |
| **링 곡률 반경** | `R` | `3.60 µm` (`≥ 3.5 µm` DRC 통과) | 둘레 $L_{\text{rt}}$가 길어져 공진 채널 간격(`FSR`)이 좁아지고 방사 굽힘 손실이 줄어듭니다. |
| **직선 결합 구간 길이** | `L_x` | `5.50 µm` (`L_rt = 33.62 µm`) | 같은 파운드리 안전 간격(`≥ 130 nm`)에서도 충분한 결합률 $\kappa^2$를 확보해 낮은 `Drop` 삽입 손실을 냅니다. |
| **실리콘 코어 단면** | `w × t` | `500 × 220 nm` (`SiO2` 클래딩) | 강한 광 집속으로 `R = 3.60 µm` 소형 반경에서도 단일모드 `TE0` 순환과 낮은 굽힘 손실을 유지합니다. |

<h2 id="run">4. 실행 · AI 에이전트에게 3D 마이크로링 스윕 지시하기</h2>

4-포트 마이크로링 공진기를 3D Meep으로 정확하게 시뮬레이션하려면 **(1) `-x` 역방향으로 나오는 `Drop` 포트(`o3`)를 역방향 직선 기준 도파로로 방향 정합 정규화하는 것**과 **(2) 좁은 공진 피크를 놓치지 않도록 파장 간격(`≤ 0.35 nm`)과 링 내부 감쇠 시간을 충분히 주는 것**이 핵심입니다. 아래 프롬프트를 AI 코딩 에이전트에게 전달하면 됩니다.

```text
220 nm SOI 4-포트 마이크로링 Add-Drop 파장 필터를 gdsfactory(gf.components.ring_double, 원형 굽힘 bend_circular)로 설계해 .gds 파일로 저장하고,
멀티코어 3D Meep FDTD(mpirun -np 4)에서 대칭 버스-링 결합 간격 gap = [0.080, 0.105, 0.135, 0.155] um 스윕과 1500~1600 nm C-Band 공진 스펙트럼을 계산해 줘.

- 기하 규격: 500 x 220 nm 실리콘 코어(n = 3.48, SiO2 클래딩 n = 1.44), 반경 R = 3.60 um(파운드리 곡률 규칙 >= 3.5 um 충족),
  직선 결합 길이 L_x = 5.50 um(둘레 L_rt = 33.62 um), 하단(Input o1 / Through o2) 및 상단(Drop o3 / Add o4) 버스 도파로 배치
- 파운드리 최소 간격 기준: gap >= 0.130 um(130 nm) 통과 여부를 구분하고 최적 설계(gap = 0.135 um)를 soi_microring_add_drop.gds로 내보낼 것
- 꼭 지킬 시뮬레이션 규칙 2가지:
  1. $$$CONTEXT_INFO$$$ 빈 셀을 건너뛰고 상·하단 버스 도파로 양 끝을 1.0 um PML 바깥까지 연장할 것.
     하단 왼쪽 o1에서 +x로 입사한 공진파는 링을 반시계 방향으로 돌아 상단 왼쪽 Drop 포트(o3)에서 -x(역방향)로 빠져나오므로,
     Yee 격자의 역방향 고유모드 스케일 오차를 없애기 위해 +x 직선 기준과 -x 직선 기준 도파로를 각각 실행해 방향에 맞춰 정규화할 것.
  2. 좁은 공진 선폭(FWHM ~ 0.5~4 nm)을 정확히 분해하도록 1500~1600 nm 대역을 301개 이상 파장(<= 0.33 nm 간격)으로 샘플링하고,
     필드 감쇠 종료 프로브(stop_when_fields_decayed)를 버스 출구가 아닌 링 코어 내부(x = 0, y = +R)에 두어 순환 공진 에너지가 충분히 빠져나갈 때까지 적분한 뒤
     공진 Drop 전달률(%), Through 소광비(dB), 선폭(FWHM), 품질 계수(Q), 자유 스펙트럼 간격(FSR)을 보고할 것.
```

### 프롬프트의 두 가지 시뮬레이션 규칙이 중요한 이유

1. **`-x` 역방향 `Drop` 포트(`o3`)의 Yee 격자 방향 정합 정규화:** `o1`에서 `+x`로 입사한 빛이 상단 버스로 넘어갈 때는 오른쪽(`o4`)이 아니라 왼쪽(`o3`, `-x` 방향)으로 나옵니다. Meep 1.33.0의 엇갈린(staggered) Yee 격자에서는 적당한 3D 해상도(`20 px/µm`)로 역방향 모드 계수(`alpha[..., 1]`)를 분해할 때 순방향 기준(`alpha[..., 0]`) 대비 격자 위상 인자 편차가 생깁니다. `-x` 방향으로 쏜 직선 기준 도파로의 역방향 계수로 `o3`를 정규화하고 포인팅 플럭스(`-get_fluxes`)와 교차 확인하면 이 오차가 완전히 사라집니다.
2. **`0.33 nm` 고밀도 파장 격자와 링 내부 링다운(Ring-Down) 감쇠 판정:** 앞선 수동 분배기처럼 `21`개 파장(`5 nm` 간격)만 찍으면 선폭이 `1 nm` 안팎인 마이크로링 공진 피크가 샘플 점 사이로 빠져나가 버립니다. `301`개 주파수 모니터는 시간 적분 속도를 거의 늦추지 않으면서 한 번의 펄스 실행으로 모든 공진 피크의 `FWHM`, `Q`, `FSR`을 정밀하게 잡아냅니다.

<h2 id="interpret">5. 해석 · 결합 간격(80~155 nm)이 바꾸는 대역폭(FWHM), 품질 계수(Q), Drop 효율</h2>

3D 220 nm SOI 시뮬레이션에서 `1550 nm` 중심 공진 채널의 결합 간격별 성능 요약입니다(손실/소광 dB는 `−10 log10 T` 기준).

| 결합 간격 `gap` | 중심 공진 파장 `λ_res` | `Drop` 피크 전달률 `o3` (%) | `Through` 잔류 `o2` (% / 소광비) | 통과 선폭 `FWHM` | 부하 품질 계수 `Q` | 파운드리 DRC (`≥ 130 nm`) 및 동작 영역 |
|---:|---:|---:|---:|---:|---:|---|
| `80 nm` | `1543.73 nm` | `97.05%` | `0.02%` (`37.9 dB`) | `7.54 nm` | `205` | 과결합 광대역 · 파운드리 최소 간격 위반 (`< 130 nm`) |
| `105 nm` | `1542.95 nm` | `95.26%` | `0.54%` (`22.7 dB`) | `3.72 nm` | `414` | 강결합 전이 구간 · 파운드리 최소 간격 위반 (`< 130 nm`) |
| **`135 nm`** | `1542.47 nm` | **`91.44%`** | **`0.40%`** (`24.0 dB`) | `2.35 nm` | **`658`** | **최적 WDM 채널 필터 (`soi_microring_add_drop.gds`, DRC 통과)** |
| `155 nm` | `1542.22 nm` | `73.27%` | `4.26%` (`13.7 dB`) | `1.85 nm` | `834` | 고품위(`High-Q`) 협대역 공진 필터 (DRC 통과) |

### 표와 스펙트럼에서 바로 읽는 설계 결론 세 줄

1. **간격이 너무 좁으면(`80~105 nm`) 파운드리 DRC 위반(`gap < 130 nm`)과 과결합 대역폭 확장이 일어납니다:** `gap = 80 nm`에서는 강한 결합으로 선폭이 **`7.54 nm` (`Q = 205`)**까지 넓어져 `FSR` (`17.29 nm`)의 약 `43%`를 차지하므로 인접 WDM 채널 간 누화(crosstalk) 억제가 어렵습니다.
2. **`gap = 135 nm` (`soi_microring_add_drop.gds`)가 파운드리 안전성과 높은 Drop 효율·소광비를 동시에 달성합니다:** 표준 `130 nm` 최소 간격 규칙을 통과하면서 공진 파장(`1542.47 nm`)의 **`91.44%`**(삽입 손실 `0.389 dB`)를 `Drop` 포트로 넘기고, `Through` 포트를 **`0.40%` (`24.0 dB` 소광)**로 차단하며 선폭 **`2.35 nm` (`Q = 658`, 피네스 `7.4`)**를 제공합니다.
3. **간격을 `155 nm`로 더 넓히면 협대역 `High-Q` 필터(`Q = 658 -> 834`)가 됩니다:** `gap = 155 nm`에서는 선폭이 **`1.85 nm`**까지 날카로워지는 대신, 링 내부 순환 횟수가 늘어나 미세한 굽힘·격자 손실의 비중이 커지면서 `Drop` 피크가 `73.27%`로 완만하게 변하는 전형적인 공진기 트레이드오프를 보여 줍니다. 또한 3D 실측 평균 **`FSR = 17.29 nm`**는 3D 군굴절률(`n_g = 3.960`) 이론치(`18.05 nm`)와 정확히 부합합니다.

<h2 id="check">6. 확인 · 핵심만 짚어 보기</h2>

<details markdown="1"><summary>1. WDM 채널 간격(FSR)을 현재 17.3 nm의 절반인 약 8.6 nm로 줄여 같은 대역에 두 배 많은 채널을 넣으려면 링 둘레 L_rt를 어떻게 바꿔야 할까요?</summary>

둘레 $L_{\text{rt}}$를 **2배로 늘려야 합니다**. $\text{FSR} = \lambda^2 / (n_g L_{\text{rt}})$로 둘레에 반비례하므로, 반경 $R$이나 직선 구간 $L_x$를 키워 한 바퀴 광경로를 두 배로 만들면 공진 파장 간격이 절반으로 촘촘해집니다.

</details>

<details markdown="1"><summary>2. 대칭 Add-Drop 필터에서 상단 Drop 버스 도파로를 없애고 하단 버스 하나만 남기면(All-Pass 링), 같은 gap = 135 nm에서 Through 포트가 여전히 0% 가까이로 깊게 꺼질까요?</summary>

꺼지지 않습니다(과결합 All-Pass 위상 변환기가 됩니다). 상단 `Drop` 버스가 있을 때는 상단 결합 손실($\kappa_2^2$)이 하단 입력 결합($\kappa_1^2$)과 균형을 맞춰 `Through`를 상쇄시켰지만, 상단 버스를 없애면 한 바퀴 고유 손실($1 - a^2 \ll \kappa_1^2$)만 남아 에너지가 빠져나갈 곳이 없으므로 거의 모든 빛이 위상만 바뀐 채 다시 `Through` 포트로 빠져나옵니다.

</details>

<h2 id="reference">7. 다운로드 · .gds 도면, 실행 스크립트, Colab 노트북</h2>

완성된 4-포트 마이크로링 Add-Drop 필터 `.gds` 마스크 도면과 멀티코어 3D 시뮬레이션 코드, Colab 실습 노트북을 아래에서 바로 내려받을 수 있습니다.

- **파운드리 규격 마이크로링 Add-Drop 필터 GDSII 도면 (`R = 3.60 µm, L_x = 5.50 µm, gap = 135 nm`):** [`assets/gds/soi_microring_add_drop.gds`]({{ '/assets/gds/soi_microring_add_drop.gds' | relative_url }})
- **Google Colab 실습 노트북:** [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_05_SOI_Microring_Add_Drop_GDS.ipynb) · [`Track6_05_SOI_Microring_Add_Drop_GDS.ipynb` 다운로드]({{ '/notebooks/Track6_05_SOI_Microring_Add_Drop_GDS.ipynb' | relative_url }})
- **멀티코어 MPICH 3D Meep 스크립트 & 결과 JSON:** [`code/soi_microring_add_drop_gds.py`]({{ '/code/soi_microring_add_drop_gds.py' | relative_url }}) · [`assets/meep/33/result.json`]({{ '/assets/meep/33/result.json' | relative_url }})
- **참고 문서:** [32 · 220 nm SOI 열광학 MZI 스위치]({{ '/soi-mzi-switch-gds/' | relative_url }}) · [30 · 220 nm SOI 방향성 결합기]({{ '/soi-directional-coupler-gds/' | relative_url }}) · [12 · 링 공진기 Harminv · Q · FSR]({{ '/ring-resonator/' | relative_url }}) · [gdsfactory 공식 문서](https://gdsfactory.github.io/gdsfactory/)
