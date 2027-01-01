---
layout: lesson
permalink: /soi-wdm-switch-filter-pic-gds/
lesson_title: "개별 광소자 다섯 개를 하나의 칩 회로(.gds)로 이어 붙이면 빛은 어떻게 흐르고 재구성될까요?"
lesson_summary: "gdsfactory로 1×2/2×1 MMI, S-Bend, 열광학 MZI 게이트 스위치(히터 1), 파장 가변 마이크로링 Add-Drop 필터(히터 2)를 단일 220 nm SOI 광집적회로(soi_wdm_switch_filter_pic.gds)로 조립하고, 전체 63.4 × 12.4 × 3.2 µm³ 회로를 멀티코어 3D Meep FDTD로 통째로 시뮬레이션해 단간 링크 버짓, +FSR/2 채널 스왑, 광대역 게이트 소광을 검증합니다."
lesson_goals:
  - "실제 광트랜시버·재구성형 OADM·온칩 스펙트럼 라우터에서 광대역 MZI 게이트 스위치와 협대역 가변 마이크로링 필터가 왜 한 회로로 결합되는지 설명한다."
  - "gdsfactory 포트 연결(connect)과 다층 실리콘/히터 레이어((1,0), (1,1), (1,2), (47,0))로 다중 소자 .gds 마스크를 작성하고, PML 경계 안전 블록 분해와 역방향(-x) Drop 보정을 포함해 AI 에이전트에게 전체 회로 3D FDTD를 지시한다."
  - "단일 3D 시뮬레이션 안에서 단간 진단 모니터(m_mid)로 1·2단 전달률과 3단 링 효율의 곱(링크 버짓)을 검산하고, 듀얼 히터로 채널 A·B 스왑(+FSR/2) 및 전 대역 셔터 차단을 읽는다."
lesson_prerequisites: "31편: 1×2 MMI · 32편: 열광학 MZI 스위치 · 33편: 마이크로링 Add-Drop 필터"
date: 2026-12-31
title: "Meep 예제 34 · 전체 회로 220 nm SOI WDM 스위치-필터 광집적회로(PIC)와 gdsfactory: 다중 소자 GDSII 3D FDTD 시뮬레이션"
title_en: "Meep Example 34 · Full-Circuit 220 nm SOI WDM Switch-Filter PIC with gdsfactory: 3D FDTD Simulation of a Multi-Component GDSII Circuit"
lang: ko
translation_key: soi-wdm-switch-filter-pic-gds
series: meep-examples
part: 34
level: advanced
runtime: "멀티코어 MPICH 3D 220 nm SOI 전체 회로 듀얼 히터 시뮬레이션 (Meep 1.33.0, 8코어 듀얼 클러스터)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, photonic-integrated-circuit, pic, wdm, gdsii, gdsfactory, mzi, microring]
image: /assets/meep/34/02_wdm_pic_results.ko.png
excerpt: "MMI, S-Bend, 열광학 MZI 게이트, 파장 가변 마이크로링 필터를 하나의 220 nm SOI 광집적회로(.gds)로 통합하고 전체 63.4 µm 회로를 3D Meep FDTD로 직접 시뮬레이션합니다."
---
<h2 id="observe">1. 관찰 · 단품 소자 다섯 개를 하나의 실리콘 포토닉스 회로로 합치면 무엇이 달라질까요?</h2>

29편부터 33편까지 우리는 `220 nm SOI` 실리콘 포토닉스 칩의 핵심 부품 다섯 가지(`S-Bend`, 방향성 결합기, `1×2 MMI`, 열광학 `MZI` 스위치, 4-포트 마이크로링 `Add-Drop` 필터)를 하나씩 설계하고 검증했습니다. 실제 데이터센터 광트랜시버나 광 네트워크 라우터에서는 이 부품들이 따로 움직이지 않고 **하나의 연속된 `GDSII` 도파로 회로(Photonic Integrated Circuit, PIC)**로 연결됩니다. 이때 앞단 소자의 미세한 삽입 손실과 위상 리플, 단간 `S-Bend` 라우팅, 뒷단 공진기의 역방향 반사가 서로 맞물리기 때문에 **전체 회로를 하나의 3D FDTD 격자 안에 통째로 올려 엔드-투-엔드(end-to-end) 전자기파 흐름을 검증**하는 단계가 큰 가치를 갖습니다.

- **재구성형 광 분기·결합 다중화기(Reconfigurable OADM):** 앞단 광대역 `MMI-MZI` 게이트 스위치(`TiN` 히터 1)가 전체 파장 묶음의 통과·차단을 제어하고, 뒷단 파장 가변 마이크로링 필터(`TiN` 히터 2)가 원하는 파장 채널(`Ch-A` 또는 `Ch-B`)만 골라 `Drop` 포트로 빼냅니다.
- **2채널 인터리브드 WDM 송신·라우팅 엔진:** 두 개의 독립된 스위치 경로를 합류시킨 뒤 가변 링 필터 뱅크로 파장별 출력 포트를 재배치합니다.
- **게이트 보호형 온칩 광 스펙트럼 모니터:** 링 필터 뒤단에 `Ge` 광검출기를 달고 앞단 `MZI` 셔터로 고출력 버스트 신호를 차단하거나 교정용 다크 전류 기준을 잡습니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/00_wdm_pic_applications.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/00_wdm_pic_applications.ko.png' | relative_url }}" alt="gdsfactory로 생성한 다중 소자 220 nm SOI 광집적회로 응용 3종: (a) MZI 게이트 + 가변 링 재구성형 WDM 스위치-필터 PIC, (b) 2채널 MZI + 듀얼 링 WDM 라우터, (c) 게이트 보호형 Ge 광검출 스펙트럼 모니터" loading="eager"></a>
<figcaption>gdsfactory 부품(mmi1x2, bend_s, ring_double)을 포트 단위로 조립한 세 가지 다중 소자 220 nm SOI 광집적회로. 주황색이 능동 스위칭·공진 코어, 파란색이 수동 실리콘 버스·라우팅 도파로, 노란색이 듀얼 TiN 마이크로 히터, 청록색이 Ge 광검출기입니다.</figcaption>
</figure>

이번 트랙 6 완결편에서는 **1단 열광학 `MMI-MZI` 게이트 스위치(히터 1) → 2단 인터커넥트 `S-Bend` → 3단 파장 가변 4-포트 마이크로링 `Add-Drop` 필터(히터 2, `R = 3.565 µm, gap = 135 nm`)**를 단일 `63.4 × 12.4 × 3.2 µm³` 3D 셀(`soi_wdm_switch_filter_pic.gds`, 모든 곡률 `R_min = 3.56 µm ≥ 3.5 µm` 및 간격 `≥ 130 nm` 파운드리 DRC 통과)에 집적했습니다. **두 개의 `TiN` 히터를 각각 제어할 때 전체 회로의 채널 `A` (`1552.08 nm`) · 채널 `B` (`1561.68 nm`) 분기 경로와 단간 링크 버짓은 어떻게 동작할까요?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/02_wdm_pic_results.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/02_wdm_pic_results.ko.png' | relative_url }}" alt="전체 220 nm SOI WDM 스위치-필터 PIC의 3D 시뮬레이션 결과: (a) 듀얼 히터 제어에 따른 채널 A·B 라우팅 스왑 및 1단 MZI 게이트 차단, (b) 1500~1600 nm C-Band 전체 회로 WDM 공진 빗, +FSR/2 스왑, 게이트 차단 스펙트럼" loading="eager"></a>
<figcaption>단일 다중 소자 도면(soi_wdm_switch_filter_pic.gds)을 301개 파장에서 통째로 계산한 3D 220 nm SOI 결과(MPICH Meep 1.33.0, 63.4 × 12.4 × 3.2 µm³). (a) 게이트 ON(0 K)에서 1·2단(MZI + S-Bend)은 93.2%를 3단 링 버스로 전달하고 링은 채널 A(1552.08 nm)의 84.8%를 상단 Drop 포트(o3)로 빼냅니다(Q = 601). 히터 2로 링을 1.0π(+123 K, +FSR/2) 가열하면 채널 B(1561.68 nm)가 Drop 포트(83.0%)로 스왑되고 채널 A는 Through 포트(88.1%)로 직진하며, 히터 1로 1단 MZI를 π 가열하면 전 포트가 차단(23.1 dB 소광)됩니다. (b) 1500~1600 nm 전역의 WDM 공진 빗(FSR = 16.92 nm), +FSR/2 이동 빗, 게이트 OFF 차단 스펙트럼입니다.</figcaption>
</figure>

단일 3D 전체 회로 시뮬레이션 결과, 기본 상태(`게이트 ON, 링 0 K`)에서 1단 `MZI`와 2단 `S-Bend`를 거친 가이드 전달률은 **`93.18%`**이고 3단 링의 국소 추출 효율 **`91.25%`**와 결합되어 전체 회로 입구(`o1`) 대비 상단 왼쪽 `Drop` 포트(`o3`)로 **`84.76%` (총 삽입 손실 `0.70 dB`)**가 전달됩니다. 이어 히터 2로 링 위상을 `1.0π`(`+123 K`) 높이면 공진 빗이 정확히 **`+FSR/2`** 이동해 채널 `B`가 `Drop`(`83.01%`), 채널 `A`가 `Through`(`88.08%`)로 완전히 스왑되며, 히터 1로 앞단 `MZI`에 `π` 위상차(표준 `120 µm` 히터 환산 `+34.8 K`)를 주면 `1500–1600 nm` 전 대역이 **`0.41%` 이하(`23.1 dB` 소광)**로 차단됩니다.

<h2 id="predict">2. 예측 · 1단 MZI 게이트와 2단 S-Bend를 지난 뒤 3단 링에서 나오는 전체 회로 Drop 효율은 어떻게 결정될까요?</h2>

<fieldset class="prediction">
<legend>단품 마이크로링 하나만 떼어 놓고 측정한 공진 Drop 전달률이 약 91%이고, 앞단의 1단 MMI-MZI 스위치(ON 상태)와 2단 라우팅 S-Bend를 통과해 링 입구(m_mid)에 도달하는 가이드 전력 비율이 약 93%입니다. 두 부분 사이에 기생 반사가 없도록 설계했을 때 전체 회로(o1 → o3)의 최종 공진 Drop 전달률은 어느 값에 가까울까요?</legend>
<label><input type="radio" name="soi-wdm-pic-prediction" value="product"> 직렬 연결된 광회로의 링크 버짓 법칙에 따라 두 전달률의 곱(0.93 × 0.91 = 약 85.0%, 데시벨로는 두 삽입 손실의 합)과 일치한다.</label>
<label><input type="radio" name="soi-wdm-pic-prediction" value="ring-only"> 공진기가 에너지를 증폭하므로 앞단 MZI와 S-Bend 손실이 보상되어 단품 링과 똑같은 91%가 나온다.</label>
</fieldset>

첫 번째(**두 단 전달률의 곱 `85.0%`, 데시벨 손실의 합**)가 맞습니다. 수동·열광학 실리콘 도파로에는 이득 매질이 없으므로 에너지 보존에 의해 뒷단 공진기는 앞단 `MZI + S-Bend`가 전달해 준 가이드 모드 전력(`m_mid = 93.18%`) 안에서만 공진을 일으킵니다. 실제로 이번 단일 3D FDTD 실행 내부에 심어 둔 단간 모드 모니터 `m_mid`로 검산하면 `93.18% × 91.25% = 85.03%`가 전체 회로 실측 `Drop` 피크(`84.76%`)와 그대로 맞아떨어져, 단간 모드 부정합이나 역방향 기생 반사가 없음을 바로 확인할 수 있습니다.

<h2 id="understand">3. 원리 · 다중 소자 GDSII 계층 설계와 듀얼 히터 직교 제어</h2>

{% include chapter-illustration.html %}

### 3단 직렬 광집적회로의 역할 분담과 수식 검산

단일 칩 위에 집적된 세 단은 서로 직교하는 두 가지 제어 자유도(**광대역 진폭 게이팅**과 **협대역 파장 선택**)를 분담합니다.

1. **1단 열광학 `MMI-MZI` 게이트 (`LAYER_SI_MZI = (1, 1)` + 히터 1):** 입력 `1×2 MMI`가 전 파장 대역을 50:50으로 나눈 뒤 길이 $L_{\text{arm}} = 6.0\text{ }\mu\text{m}$인 상단 가열 팔에서 위상차 $\Delta\phi_{\text{MZI}} = \frac{2\pi}{\lambda}\Delta n_{\text{eff},1} L_{\text{arm}}$를 부여합니다. 출력 `2×1 MMI` 결합기에서 전달률은 $T_{\text{MZI}} \propto \cos^2(\Delta\phi_{\text{MZI}}/2)$를 따르므로 $\Delta\phi_{\text{MZI}} = 0$일 때 전 대역을 통과시키고, $\Delta\phi_{\text{MZI}} = \pi$일 때 전 대역을 한꺼번에 차단합니다.
2. **2단 인터커넥트 `S-Bend` 및 단간 버스 (`y = -2.50 µm → -4.20 µm`):** 최소 곡률 반경 $R_{\min} = 4.29\text{ }\mu\text{m} \ge 3.5\text{ }\mu\text{m}$ 조건을 지켜 방사 손실 없이 1단 출력을 하단 링 결합 버스로 연결하고, 상단 `Drop` 고속도로 도파로(`y = +4.20 µm`)와 `5.45 µm` 이상 산화막 이격을 확보해 도파로 간 누화를 원천 차단합니다.
3. **3단 파장 가변 4-포트 마이크로링 필터 (`LAYER_SI_RING = (1, 2)` + 히터 2):** 둘레 $L_{\text{rt}} = 2\pi R + 2L_x = 34.00\text{ }\mu\text{m}$인 레이스트랙 링 전체의 온도를 $\Delta T_{\text{ring}}$만큼 올리면 한 바퀴 위상이 $\Delta\phi_{\text{ring}} = \frac{2\pi}{\lambda}\Delta n_{\text{eff},2} L_{\text{rt}}$만큼 늘어나며 공진 파장이 적색 이동합니다. 공진 빗을 정확히 반 주기($+\text{FSR}/2$, 즉 $\Delta\phi_{\text{ring}} = \pi$) 이동시키는 온도 상승폭은 링 둘레와 실리콘 열광학 계수($dn_{\text{Si}}/dT = 1.86\times 10^{-4}\text{ K}^{-1}$)만으로 깔끔하게 정해집니다.

$$\Delta\lambda_{\text{ring}} = \frac{\Delta\phi_{\text{ring}}}{2\pi}\,\text{FSR}, \qquad \Delta T_{\text{ring},\pi}\left(+\frac{\text{FSR}}{2}\right) = \frac{\lambda_0}{2\,(dn_{\text{eff}}/dn_{\text{Si}})\,(dn_{\text{Si}}/dT)\,L_{\text{rt}}} = 122.9\text{ K}$$

<figure class="lesson-figure">
<a href="{{ '/assets/meep/34/01_wdm_pic_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/34/01_wdm_pic_layout_dft.ko.png' | relative_url }}" alt="soi_wdm_switch_filter_pic.gds 전체 회로 마스크 도면, 듀얼 TiN 히터 단면과 FSR 검증, 활성 채널 분기 상태 및 1단 MZI 게이트 차단 상태에서의 전체 63.4 µm 회로 3D 정상상태 전기장 Re(Ey)" loading="lazy"></a>
<figcaption>(a) 다층 gdsfactory 도면(soi_wdm_switch_filter_pic.gds, 63.4 × 12.4 µm): 파란색 (1,0) 수동 실리콘, 주황색 (1,1) MZI 위상 팔, 초록색 (1,2) 가변 마이크로링 코어, 노란색 (47,0) 듀얼 TiN 히터, 1.0 µm PML. (b) 두 히터 단면과 3D 군굴절률 FSR 검산. (c) 활성 분기 상태(게이트 ON, 링 0 K, λ = 1552.08 nm)에서 파동이 1단 MZI와 2단 S-Bend를 지나 3단 링에서 공진 증폭된 뒤 상단 고속도로를 따라 왼쪽 Drop 포트(o3, 84.8%)로 귀환합니다. (d) 게이트 차단 상태(Δφ_MZI = π)에서는 1단 결합기 출구에서 상쇄되어 후단 S-Bend와 링 전체가 어둡게 차단(0.41%, 23.1 dB)됩니다.</figcaption>
</figure>

### 전체 회로에서 우리가 조절하는 설계·동작 변수

| 변수 이름 | 기호 | 이 회로의 설정값 | 값을 키우면 어떻게 되나요? |
|---|---|---|---|
| **1단 MZI 게이트 히터 위상** | `Δφ_MZI` | **`0` (ON) / `1.0π` (OFF, 120 µm 기준 `+34.8 K`)** | `0 → π`에서 `1500–1600 nm` 전체 파장 스트림을 뒷단 링 진입 전에 광대역으로 차단합니다. |
| **3단 마이크로링 히터 위상** | `Δφ_ring` | **`0.0π, 0.3π, 1.0π` (`0 ~ +123 K`)** | 공진 파장 빗 전체를 적색 이동시켜 `1.0π` (`+FSR/2`)에서 채널 `A`와 채널 `B`의 출력 포트를 맞바꿉니다. |
| **3단 링 반경 · 둘레 · 간격** | `R, L_rt, gap` | `R = 3.565 µm`, `L_rt = 34.00 µm`, `gap = 135 nm` | 파운드리 곡률(`≥ 3.5 µm`)과 최소 간격(`≥ 130 nm`) 규칙을 지키며 `FSR = 16.92 nm`, `Q = 601`을 결정합니다. |
| **전체 회로 3D 셀 크기** | `S_x × S_y × S_z` | `63.4 × 12.4 × 3.2 µm³` (`20 px/µm`) | 5개 소자와 상단 역방향 `Drop` 귀환 버스(`53 µm`) 전체를 단일 3D FDTD 도메인 안에 수용합니다. |

<h2 id="run">4. 실행 · AI 에이전트에게 다중 소자 전체 회로 3D FDTD 지시하기</h2>

수십 마이크로미터 길이의 다중 소자 `.gds` 회로를 3D Meep에서 수치 발산이나 정규화 오차 없이 돌리려면 **(1) PML을 관통하는 입·출력 버스를 분할 조각(Prism seam) 없는 단일 직육면체(`mp.Block`)로 유지하는 것**과 **(2) 모든 버스의 중심 `y` 좌표를 Yee 격자 픽셀에 정렬하고 `+x / -x` 양방향 기준 도파로로 보정하는 것**이 핵심입니다. 아래 프롬프트를 AI 코딩 에이전트에게 전달하면 됩니다.

```text
220 nm SOI 다중 소자 WDM 스위치-필터 광집적회로(1단 MMI-MZI 열광학 게이트 + 2단 라우팅 S-Bend + 3단 파장 가변 4-포트 마이크로링 Add-Drop 필터)를
gdsfactory로 조립해 soi_wdm_switch_filter_pic.gds로 저장하고, 멀티코어 3D Meep FDTD(mpirun -np 4)에서 듀얼 히터 4가지 동작 상태의 1500~1600 nm 스펙트럼을 계산해 줘.

- 회로 레이어 및 규격(500 x 220 nm Si 코어 n = 3.48, SiO2 클래딩 n = 1.44, 모든 굽힘 R_min >= 3.5 um 및 결합 간격 gap = 135 nm >= 130 nm DRC 충족):
  * 레이어 (1,0): 수동 실리콘 도파로(1x2/2x1 MMI, S-Bend, 하단 Through 버스 y = -4.20 um, 상단 Drop 귀환 고속도로 y = +4.20 um)
  * 레이어 (1,1): 1단 MZI 상단 가열 팔(L_arm = 6.0 um, n = 3.48 + dn_mzi), 레이어 (1,2): 3단 레이스트랙 링(R = 3.565 um, L_x = 5.80 um, L_rt = 34.00 um, n = 3.48 + dn_ring), 레이어 (47,0): 듀얼 TiN 히터 마스크
- 듀얼 히터 4가지 상태(301개 파장, 0.33 nm 간격): (Δφ_MZI, Δφ_ring) = (0, 0), (0, 0.3π), (0, 1.0π [+FSR/2 채널 스왑]), (1.0π [게이트 OFF], 0)
- 꼭 지킬 전체 회로 3D 시뮬레이션 규칙 2가지:
  1. gdstk.boolean(..., "or")로 레이어별 다각형을 병합한 뒤, 1.0 um PML을 관통하는 세 버스(입력 o1, 하단 Through o2, 상단 Drop o3/Add o4)와 링 직선 결합부는 슬라이싱하지 않고 단일 mp.Block으로 변환할 것(PML 내부에 경사진 Prism 절단면이 들어가면 장시간 공진 적분 시 subpixel PML 불안정이 발생할 수 있음).
  2. 포트 y 좌표(y = -2.50, -4.20, +4.20 um)를 해상도 20 px/um 격자에 정렬하고 +x 및 -x 직선 기준 도파로를 각각 실행해 순방향 포트(o2, 단간 모니터 m_mid)와 역방향 상단 Drop 포트(o3, -x 진행)를 방향 정합 고유모드 계수로 정규화할 것. 링 코어 내부 감쇠 종료 후 상단 53 um Drop 고속도로 귀환 시간(~185 ct)을 추가 적분할 것.
```

### 전체 회로 FDTD에서 두 가지 규칙이 꼭 필요한 이유

1. **PML 내부 무절단 `mp.Block` 유지와 다각형 불리언 병합:** `gdsfactory` 부품을 여러 개 이어 붙인 뒤 전체 도면을 일정 간격으로 잘라 `mp.Prism`으로 넣으면 `1.0 µm` PML 흡수층 내부에도 다각형 절단면이 생깁니다. 공진기가 포함된 전체 회로는 수만 타임스텝 이상 장시간 적분하므로, PML을 통과하는 직선 리드와 방향성 결합 구간을 단일 `mp.Block`으로 유지하고 내부 곡선(`MMI` 테이퍼, `S-Bend`, 링 원호)만 `mp.Prism`으로 변환하면 수치 불안정과 경계면 산란이 완전히 사라집니다.
2. **상단 `53 µm` 역방향 귀환 지연(`~185 ct`)과 단간 모니터(`m_mid`):** 3단 링(`x = +23.1 µm`)에서 추출된 공진 파동은 상단 `Drop` 고속도로(`y = +4.20 µm`)를 타고 왼쪽 끝 `o3` 모니터(`x = -29.8 µm`)까지 약 `53 µm`(군속도 기준 `n_g × 53 µm ≈ 210 ct`)를 거슬러 달려와야 합니다. 링 감쇠 직후 귀환 버퍼 시간을 더해주고 2단과 3단 사이에 `m_mid` 모니터를 두면 단일 3D 실행만으로 각 단의 손실 원인을 정확히 분리할 수 있습니다.

<h2 id="interpret">5. 해석 · 단일 3D 시뮬레이션으로 검증한 단간 링크 버짓, +FSR/2 채널 스왑, 게이트 소광</h2>

전체 `63.4 × 12.4 × 3.2 µm³` 3D 회로에서 기본 중심 공진인 **채널 `A` (`1552.08 nm`)**와 반 주기 옆 **채널 `B` (`1561.68 nm`, `+FSR/2`)**의 듀얼 히터 상태별 측정 결과입니다(손실/소광 dB는 `−10 log10 T` 기준).

| 회로 동작 상태 | 듀얼 히터 조건 (`히터 1`, `히터 2`) | 1+2단 전달률 `m_mid` | 채널 A (`1552.08 nm`) `Drop o3` / `Through o2` | 채널 B (`1561.68 nm`) `Drop o3` / `Through o2` | 회로 라우팅 기능 |
|---|---|---:|---:|---:|---|
| **상태 1: 게이트 ON · 기본 채널 Drop** | `Δφ_MZI = 0`, `Δφ_ring = 0.0π` (`0 K`) | `93.18%` | `84.76%` / `0.47%` | `4.75%` / `84.51%` | **채널 A → `Drop o3` 분기, 채널 B → `Through o2` 통과** |
| 상태 2: 게이트 ON · 파장 격자 미세 튜닝 | `Δφ_MZI = 0`, `Δφ_ring = 0.3π` (`+36.9 K`) | `92.56%` | `15.27%` / `77.51%` | `5.34%` / `83.78%` | 공진 빗 적색 이동 (`Ch-A`는 `Through o2`로 우회 시작) |
| **상태 3: 게이트 ON · `+FSR/2` 채널 스왑** | `Δφ_MZI = 0`, `Δφ_ring = 1.0π` (`+123 K`) | `92.76%` | `4.27%` / `88.08%` | `83.01%` / `1.45%` | **채널 B → `Drop o3` 포획, 채널 A → `Through o2` 직진** |
| **상태 4: 1단 MZI 게이트 OFF (광대역 셔터)** | `Δφ_MZI = 1.0π` (`+34.8 K`), `Δφ_ring = 0` | `2.73%` | `0.41%` / `0.30%` | `0.39%` / `1.97%` | **`1500–1600 nm` 전 채널 `o2 · o3` 동시 차단** |

### 전체 회로 3D 결과에서 바로 읽는 시스템 설계 결론 세 줄

1. **단간 링크 버짓이 단일 3D 격자 안에서 정확히 닫힙니다 (`93.18% × 91.25% = 85.03%`):** 게이트 `ON` 상태에서 입력 `o1` 대비 1단 `MMI-MZI`와 2단 `S-Bend`를 통과한 `m_mid` 전달률은 **`93.18%`**(C-Band 평균 `91.5%`)이고, 3단 마이크로링의 자체 공진 추출 효율(`91.25%`)과 곱한 값이 전체 회로 `Drop` 피크 **`84.76%` (`IL = 0.70 dB`, `Through` 잔류 `0.10%` / `30.0 dB` 소광, `Q = 601`, `FWHM = 2.58 nm`)**와 일치합니다.
2. **히터 2 (`Δφ_ring = 0 → 1.0π`, `+123 K`)만으로 두 WDM 채널의 출력 포트를 완전히 맞바꿉니다:** `0.3π` (`+36.9 K`) 미세 가열로 공진 빗을 `+2.86 nm` 이동시켜 파장 격자를 보정할 수 있고, `1.0π` (`+123 K`, `+FSR/2`) 가열 시 채널 `A`의 `Drop` 출력은 `84.76% → 4.27%`(`13.0 dB` 스위칭 대비)로 꺼지며 `Through`(`88.08%`)로 우회하는 동시에, 기존에 `Through`(`84.51%`)로 지나가던 **채널 `B`가 상단 `Drop` 포트(`83.01%`)로 깨끗하게 포획**됩니다.
3. **히터 1 (`Δφ_MZI = 1.0π`, `120 µm` 기준 `+34.8 K`)은 뒷단 공진기와 무관한 광대역 마스터 셔터로 작동합니다:** 1단 `MZI`를 `OFF`로 전환하면 2단 출구 `m_mid`에서 이미 전력이 **`2.73%`**로 상쇄되므로, 뒷단 링 공진 여부와 상관없이 채널 `A` `Drop`(`0.41%`, **`23.1 dB` 소광**)과 채널 `B` `Through`(`1.97%`, **`16.3 dB` 소광**)를 포함한 `1500–1600 nm` `6`개 전 채널이 한꺼번에 닫힙니다.

<h2 id="check">6. 확인 · 핵심만 짚어 보기</h2>

<details markdown="1"><summary>1. 이번 회로는 3단 링 하나만 달아 1개 파장 채널을 선택·스왑했습니다. 4개 파장 채널(λ1, λ2, λ3, λ4)을 동시에 각각 다른 포트로 분기하려면 이 GDSII 회로를 어떻게 확장하면 될까요?</summary>

2단 `S-Bend` 뒤의 하단 `Through` 버스를 따라 둘레(또는 히터 바이어스 온도)가 `FSR / 4`씩 차이나는 **4개의 마이크로링 Add-Drop 필터를 직렬(cascade)로 나란히 배치**하면 됩니다. 첫 번째 링이 `λ1`만 자기 `Drop` 버스로 빼내고 나머지 `λ2, λ3, λ4`는 `Through` 버스를 타고 다음 링들로 차례대로 전달되어 4채널 WDM 역다중화기 PIC가 완성됩니다.

</details>

<details markdown="1"><summary>2. 단일 3D 전체 회로 FDTD 안에 단간 모드 모니터(m_mid)를 함께 넣어 두면 시스템 디버깅에서 어떤 이점이 있을까요?</summary>

최종 `Drop` 출력(`o3`)이 목표보다 낮게 나왔을 때 **손실이 앞단 간섭계·라우팅(`Stage 1 MZI + Stage 2 S-Bend`)에서 생겼는지, 아니면 뒷단 공진기 결합·감쇠(`Stage 3 Ring`)에서 생겼는지 추가 시뮬레이션 없이 한 번의 실행으로 즉시 분리**할 수 있습니다. 또한 단간 반사파(`alpha[..., 1]`)까지 동시에 확인해 소자 연결부의 임피던스 부정합 여부를 검증할 수 있습니다.

</details>

<h2 id="reference">7. 다운로드 · 전체 회로 .gds 도면, 실행 스크립트, Colab 노트북</h2>

트랙 6의 다섯 가지 부품을 하나로 집적한 파운드리 규격 WDM 스위치-필터 광집적회로 `.gds` 마스크 도면과 멀티코어 3D 시뮬레이션 코드, Colab 실습 노트북을 아래에서 바로 내려받을 수 있습니다.

- **전체 회로 WDM 스위치-필터 PIC GDSII 도면 (`63.4 × 12.4 µm`, 다층 `(1,0)/(1,1)/(1,2)/(47,0)`):** [`assets/gds/soi_wdm_switch_filter_pic.gds`]({{ '/assets/gds/soi_wdm_switch_filter_pic.gds' | relative_url }})
- **Google Colab 실습 노트북:** [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb) · [`Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb` 다운로드]({{ '/notebooks/Track6_06_SOI_WDM_Switch_Filter_PIC_GDS.ipynb' | relative_url }})
- **멀티코어 MPICH 3D Meep 전체 회로 스크립트 & 결과 JSON:** [`code/soi_wdm_switch_filter_pic_gds.py`]({{ '/code/soi_wdm_switch_filter_pic_gds.py' | relative_url }}) · [`assets/meep/34/result.json`]({{ '/assets/meep/34/result.json' | relative_url }})
- **트랙 6 이전 단계 복습:** [29 · S-Bend]({{ '/soi-sbend-gds/' | relative_url }}) · [30 · 방향성 결합기]({{ '/soi-directional-coupler-gds/' | relative_url }}) · [31 · 1×2 MMI]({{ '/soi-mmi1x2-gds/' | relative_url }}) · [32 · 열광학 MZI 스위치]({{ '/soi-mzi-switch-gds/' | relative_url }}) · [33 · 마이크로링 Add-Drop 필터]({{ '/soi-microring-add-drop-gds/' | relative_url }})
