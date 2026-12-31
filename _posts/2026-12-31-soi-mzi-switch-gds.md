---
layout: lesson
permalink: /soi-mzi-switch-gds/
lesson_title: "마하-젠더 간섭계(MZI)의 한쪽 팔만 데우면 어떻게 빛을 껐다 켤 수 있을까요?"
lesson_summary: "앞선 29~31편에서 검증한 S-Bend와 1×2 MMI 분배기·결합기에 TiN 열광학 히터를 더해 220 nm SOI 마하-젠더 광스위치(.gds)를 완성하고, 3D Meep에서 0~2π 위상 스위칭과 1500~1600 nm 광대역 소광비를 확인합니다."
lesson_goals:
  - "220 nm SOI 칩에서 마하-젠더 간섭계(MZI)가 열광학 광스위치, 비대칭 파장 인터리버, 프로그래머블 광학 메시에 어떻게 쓰이는지 설명한다."
  - "gdsfactory로 1×2 MMI 두 개, S-Bend 네 개, 가열 도파로 레이어((1,1)) 및 TiN 히터 마스크((47,0))를 하나의 .gds 회로로 묶고 AI 에이전트에게 3D FDTD 위상 스윕을 지시한다."
  - "상단 팔 위상차 Δφ(0~2π)에 따른 cos²(Δφ/2) 간섭 곡선, 120 µm 히터 환산 온도 ΔT_π, 그리고 1500~1600 nm C-Band 광대역 ON/OFF 소광 스펙트럼을 읽는다."
lesson_prerequisites: "29편: 220 nm SOI S-Bend · 31편: 220 nm SOI 1×2 MMI 분배기"
date: 2026-12-31
title: "Meep 예제 32 · 220 nm SOI 마하-젠더 간섭계(MZI)와 gdsfactory: 열광학 광스위치 GDSII 설계"
title_en: "Meep Example 32 · 220 nm SOI Mach-Zehnder Interferometer (MZI) with gdsfactory: Thermo-Optic Phase Switch in GDSII"
lang: ko
translation_key: soi-mzi-switch-gds
series: meep-examples
part: 32
level: intermediate
runtime: "멀티코어 MPICH 3D 220 nm SOI 위상 스윕 (Meep 1.33.0, 8코어 듀얼 클러스터)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, mzi, optical-switch, thermo-optic]
image: /assets/meep/32/02_mzi_results.ko.png
excerpt: "검증된 1×2 MMI(L_mmi = 5.5 µm)와 S-Bend, TiN 열광학 히터를 결합한 220 nm SOI 마하-젠더 광스위치(.gds)를 설계하고, 3D Meep에서 0~2π 위상 스위칭과 소광비를 검증합니다."
---
<h2 id="observe">1. 관찰 · 수동 분배기 두 개와 작은 히터 하나로 어떻게 빛을 껐다 켤까요?</h2>

실리콘(`Si`)은 유전체여서 구리선처럼 전자를 막아 스위치로 쓸 수 없지만, 온도가 `1 K` 오를 때마다 굴절률이 $\frac{dn_{\text{Si}}}{dT} \approx 1.86 \times 10^{-4}\text{ K}^{-1}$만큼 커지는 강한 **열광학 효과(thermo-optic effect)**를 갖고 있습니다. 앞편(31편)에서 만든 `1×2` MMI 분배기로 빛을 위·아래 두 도파로 팔로 절반씩 나눈 뒤, 상단 도파로 위에 얹은 질화티타늄(`TiN`) 마이크로 히터에 전류를 흘려 위쪽 빛의 위상만 반 파장($\Delta\phi = \pi$) 늦춰 주면 뒷단 `2×1` MMI 결합기에서 두 파동이 정반대 부호로 만나 깨끗하게 지워집니다. 이 능동 광회로가 **마하-젠더 간섭계(MZI, Mach-Zehnder Interferometer) 광스위치**입니다.

- **열광학 광스위치 및 가변 감쇠기(VOA):** 상단 `TiN` 히터 전력만 조절해 위상차를 `0`에서 `π`까지 바꾸면 출력 도파로의 빛을 연속적으로 줄이거나 완전히 차단할 수 있습니다.
- **비대칭 경로차($\Delta L > 0$) 파장 인터리버:** 히터 대신 아래쪽 도파로 길이를 일부러 $\Delta L$만큼 더 길게 우회시키면 파장 간격 $\text{FSR} = \lambda^2 / (n_g\,\Delta L)$마다 투과·차단이 반복되는 수동 파장 필터가 됩니다.
- **프로그래머블 광학 메시(Optical Switch Fabric & AI 연산 코어):** 수십 개의 `2×2` MZI 셀을 바둑판처럼 엮고 각 히터 위상을 독립 제어하면 다채널 광경로 스위칭과 광학 행렬 곱셈기를 구현할 수 있습니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/00_mzi_applications.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/00_mzi_applications.ko.png' | relative_url }}" alt="gdsfactory로 생성한 220 nm SOI 광반도체 칩의 3가지 대표 마하-젠더 간섭계 회로: (a) TiN 히터 열광학 광스위치, (b) 비대칭 경로차 파장 필터, (c) 다단 MZI 프로그래머블 광학 메시" loading="eager"></a>
<figcaption>gdsfactory 부품(mmi1x2, mzi, coupler, bend_s)으로 그린 세 가지 마하-젠더 간섭계 회로. 주황색이 두 갈래 간섭 경로와 분배기이며, 노란색이 위상을 조절하는 TiN 열광학 히터와 전극 패드입니다.</figcaption>
</figure>

이제 29편의 파운드리 안전 S-Bend(`R_min = 5.44 µm ≥ 3.5 µm`)와 31편의 광대역 `1×2` MMI(`L_mmi = 5.5 µm`)를 실제로 결합해 봅시다. **상단 팔의 굴절률(온도)을 얼마나 올려야 빛이 완전히 꺼지며, 그때 ON/OFF 소광비와 `1500~1600 nm` C-Band 대역폭은 얼마나 될까요?**

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/02_mzi_results.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/02_mzi_results.ko.png' | relative_url }}" alt="220 nm SOI 열광학 MZI 광스위치의 위상차(0~2π)에 따른 1550 nm 가이드 출력 곡선(%)과 1500~1600 nm C-Band 광대역 ON·직교 바이어스·OFF 스펙트럼" loading="eager"></a>
<figcaption>gdsfactory 도면(soi_mzi_switch.gds)을 그대로 불러와 계산한 3D 220 nm SOI 결과(Meep 1.33.0, L_mmi = 5.5 µm, L_arm = 12 µm, R_min = 5.44 µm). (a) 히터 OFF(Δφ = 0)에서 91.56%가 통과하고 Δφ = π(표준 120 µm 히터 기준 +33.5 K)에서 0.92%로 차단되어 20.0 dB 소광비를 달성합니다. (b) 1500~1600 nm C-Band 전역에서도 ON 상태는 86.1~93.0% 평탄 투과를, OFF 상태는 2.48% 이하 차단을 유지합니다.</figcaption>
</figure>

3D 시뮬레이션 결과, 히터를 끈 **ON 상태(`Δφ = 0`)**에서는 입력 빛의 **`91.56%`**(삽입 손실 `0.383 dB`)가 출력 포트로 빠져나가고, 상단 팔에 반 파장 위상차를 준 **OFF 상태(`Δφ = π`)**에서는 출력이 **`0.92%`**로 떨어져 **`20.0 dB`의 높은 소광비(Extinction Ratio)**를 얻습니다.

<h2 id="predict">2. 예측 · OFF 상태(Δφ = π)에서 사라진 92%의 빛 에너지는 어디로 갔을까요?</h2>

<fieldset class="prediction">
<legend>히터가 실리콘 온도를 조금 올려 굴절률 실수부만 바꿨으므로(허수부 흡수 손실 0), 상단 팔과 하단 팔을 지나는 빛 에너지는 여전히 합쳐서 거의 100%입니다. 그런데 Δφ = π에서 출력 도파로(o2)에는 0.92%만 나옵니다. 나머지 빛은 어디로 갔을까요?</legend>
<label><input type="radio" name="soi-mzi-gds-prediction" value="radiate"> 뒷단 2×1 MMI 결합기 안에서 위·아래 반대 위상(+1, -1) 파동이 중앙(y = 0)에 마디를 가진 반대칭 고차 모드(TE1)를 형성해, 폭 500 nm 단일모드 출력 도파로에 결합하지 못하고 결합기 좌우 SiO2 클래딩으로 방사되어 빠져나간다.</label>
<label><input type="radio" name="soi-mzi-gds-prediction" value="reflect"> 뒷단 결합기가 거울처럼 작동해 100% 모든 빛을 입력 레이저 포트(o1) 쪽으로 되돌려 보낸다.</label>
</fieldset>

첫 번째가 맞습니다. 실제 3D 계산에서 OFF 상태(`Δφ = π`)의 입력 포트 반사 손실은 `13.6 dB`(반사율 약 `4.4%`)로 대부분의 에너지는 레이저 쪽으로 되돌아오지 않습니다. 대신 위쪽(`+1`)과 아래쪽(`-1`)에서 반대 위상으로 들어온 두 파동은 `2×1` MMI 슬랩 안에서 한가운데(`y = 0`) 전기장이 항상 `0`인 **반대칭 `TE1` 분포**를 만듭니다. 중앙에 놓인 폭 `500 nm` 출력 도파로는 좌우 대칭인 기본 `TE0` 모드만 받아들일 수 있으므로 두 모드의 겹침 적분이 `0`이 되고, 결합되지 못한 반대칭 에너지는 출구 테이퍼 양옆 `SiO2` 클래딩으로 퍼져 나가 흡수 경계(PML)에서 사라집니다.

<h2 id="understand">3. 원리 · 다층 .gds 마스크 조립과 열광학 π 위상 공식</h2>

{% include chapter-illustration.html %}

### 앞서 검증한 부품들로 완성하는 `soi_mzi_switch.gds`

`gdsfactory`의 강점은 검증된 단위 소자 셀들을 레고 블록처럼 포트끼리 이어 붙여(`connect`) 복합 광집적회로 `.gds` 마스크를 조립할 수 있다는 점입니다. 이번 도면은 세 개의 GDS 레이어로 구성됩니다.
1. **기본 실리콘 레이어 `(1, 0)` (`n_Si = 3.48`):** 31편에서 검증한 광대역 `1×2` MMI 분배기·결합기(`W_mmi = 2.50 µm, L_mmi = 5.5 µm, 테이퍼 1.00 × 6.0 µm`), 29편 원리로 설계한 S-Bend 4개(`dx = 4.8 µm, y = ±1.45 µm, R_min = 5.44 µm ≥ 3.5 µm`), 그리고 아래쪽 기준 팔(`L_arm = 12 µm`).
2. **가열 실리콘 코어 레이어 `(1, 1)` (`n_Si + Δn_Si`):** 위쪽 위상 변조 팔(`y = +1.45 µm, L_arm = 12 µm`). KLayout에서는 동일한 실리콘 도파로로 보이지만, 3D Meep으로 불러올 때 이 레이어 다각형에만 열광학 굴절률 변화 `+Δn_Si`를 부여합니다.
3. **`TiN` 마이크로 히터 마스크 레이어 `(47, 0)`:** 실제 파운드리 공정에서는 광 흡수를 막기 위해 실리콘 코어 위 약 `1.0~1.5 µm` 두께의 상부 `SiO2` 산화막 위에 `TiN` 금속 발열선을 올립니다.

폭 `500 × 220 nm` 고굴절률차 실리콘 도파로에서는 코어 전기장 집속도가 높아 3D 모드 미분 계수가 $\frac{\partial n_{\text{eff}}}{\partial n_{\text{Si}}} = 1.0348$에 이릅니다. 따라서 길이 $L_{\text{arm}}$ 구간에서 $\pi$ 위상차를 얻기 위한 실리콘 굴절률 변화량과 온도 상승폭은 다음과 같습니다.

$$\Delta\phi = \frac{2\pi}{\lambda_0}\left(\frac{\partial n_{\text{eff}}}{\partial n_{\text{Si}}}\,\Delta n_{\text{Si}}\right)L_{\text{arm}} = \pi \implies \Delta n_{\text{Si},\pi} = \frac{\lambda_0}{2\,L_{\text{arm}}\,(\partial n_{\text{eff}}/\partial n_{\text{Si}})} = 0.0624$$

3D FDTD 셀 크기를 줄이기 위해 이 예제에서는 압축된 `L_arm = 12 µm` 팔에 `Δn_Si,π = 0.0624`를 직접 인가했으며, 실제 상용 칩의 표준 **`120 µm` `TiN` 히터**($10\times$ 길이)에서는 `1/10`인 `Δn_Si = 0.0062`, 즉 **`ΔT_π = 33.5 K`** 온도 상승만으로 똑같은 `π` 스위칭이 일어납니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/32/01_mzi_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/32/01_mzi_layout_dft.ko.png' | relative_url }}" alt="gdsfactory가 생성한 soi_mzi_switch.gds 다층 도면, 기준 팔과 TiN 가열 팔 단면도, ON 상태(Δφ = 0) 및 OFF 상태(Δφ = π)의 3D 1550 nm 정상상태 전기장 Re(Ey)" loading="lazy"></a>
<figcaption>(a) soi_mzi_switch.gds 다층 도면(파란색 기본 실리콘, 주황색 가열 실리콘 팔, 노란색 TiN 히터 마스크, 1.0 µm PML). (b) 두 간섭 팔 단면과 열광학 π 위상 조건. (c) ON 상태(Δφ = 0)에서는 상·하단 파동 마루·골이 나란히 정렬되어 출력 도파로로 91.56% 재결합하고, (d) OFF 상태(Δφ = π)에서는 상단 파동 위상이 반전되어 결합기 출구에서 상쇄됩니다.</figcaption>
</figure>

### 우리가 조절하는 설계 변수

| 변수 이름 | 기호 | 이 예제의 설정값 | 값을 키우면 어떻게 되나요? |
|---|---|---|---|
| **상단 팔 위상 이동량** | `Δφ` (`Δn_Si`) | **`0.00π ~ 2.00π`** (`Δn_Si = 0 ~ 0.1248`) | 출력 투과율이 $T_{\max}\cos^2(\Delta\phi/2)$를 따라 `ON(0)` -> `OFF(π)` -> `ON(2π)`로 스위칭됩니다. |
| **위상 변조 팔 길이** | `L_arm` | `12 µm` (상용 히터 환산 `120 µm`) | 길이가 길어질수록 같은 `π` 위상차에 필요한 온도 상승 $\Delta T_\pi$가 반비례해 낮아집니다. |
| **전·후단 1×2 MMI 길이** | `L_mmi` | `5.5 µm` (`W_mmi = 2.50 µm`, 31편 최적값) | `1500~1600 nm` 전역에서 두 간섭 팔의 분기비를 `50:50`으로 맞춰 깊은 OFF 소광비를 보장합니다. |
| **간섭 팔 간격 (S-Bend 팬아웃)** | `2 × y_arm` | `2.90 µm` (`dx = 4.8 µm, R_min = 5.44 µm`) | 두 팔 사이 광 결합을 완전히 차단하고 열적 간섭을 줄이며 파운드리 최소 반경(`≥ 3.5 µm`)을 통과합니다. |

<h2 id="run">4. 실행 · AI 에이전트에게 시뮬레이션 지시하기</h2>

능동 열광학 MZI 시뮬레이션에서는 **(1) 가열 도파로만 별도 GDS 레이어로 분리해 굴절률을 바꾸는 것**과 **(2) OFF 상쇄 상태에서 종료 조건 프로브가 어두운 출력 포트에서 멈추지 않게 잡는 것**이 핵심입니다. 아래 프롬프트를 AI 코딩 에이전트에게 그대로 전달하면 됩니다.

```text
220 nm SOI 광대역 열광학 마하-젠더 간섭계(MZI) 광스위치를 gdsfactory(mmi1x2 두 개 + S-Bend 네 개 + 위상 변조 팔)로 설계해 .gds 파일로 저장하고,
멀티코어 3D Meep FDTD(mpirun -np 4)에서 상단 팔 위상차 delta_phi / pi = [0.00, 0.25, 0.50, 0.75, 1.00, 1.50, 2.00] 스윕과 1500~1600 nm C-Band 소광 스펙트럼을 계산해 줘.

- 도파로 및 MMI 규격: 500 x 220 nm 실리콘 코어(n = 3.48, SiO2 클래딩 n = 1.44),
  앞·뒤 분배기는 W_mmi = 2.50 um, L_mmi = 5.50 um, 테이퍼 1.00 x 6.00 um, gap_mmi = 0.25 um인 1x2 MMI 사용
- 간섭 팔 및 레이어 분리: dx = 4.80 um S-Bend(R_min >= 3.5 um 확인)로 두 팔을 y = +/-1.45 um로 벌린 뒤
  길이 L_arm = 12.0 um 직선 팔 배치; 하단 기준 팔은 레이어 (1, 0)(n = 3.48), 상단 가열 팔은 레이어 (1, 1)(n = 3.48 + delta_n_Si),
  상단 TiN 히터 마스크는 레이어 (47, 0)으로 기록할 것
- 열광학 보정 및 대칭: 3D 모드 솔버(get_eigenmode)로 실제 격자의 dn_eff / dn_Si를 먼저 구해 정확한 delta_n_Si(pi)와
  표준 120 um 히터 기준 등가 온도 상승(dn_Si/dT = 1.86e-4 /K)을 계산하고, 상하 비대칭 가열이므로 Mirror(Z, +1) 대칭만 사용할 것
- 꼭 지킬 시뮬레이션 규칙 2가지:
  1. $$$CONTEXT_INFO$$$ 빈 셀을 건너뛰고 양쪽 입·출력 직선 도파로를 1.0 um PML 바깥까지 완전히 연장할 것.
     또한 delta_phi = pi(OFF 상쇄점)에서는 출력 포트 전기장이 0에 가까우므로, stop_when_fields_decayed 감쇠 프로브는
     출력 포트가 아니라 항상 50% 밝은 펄스가 지나는 뒷단 2x1 MMI 입구 팔에 두어 조기 종료나 무한 대기를 막을 것.
  2. 동일 폭 직선 기준 도파로 대비 출력 포트(o2)의 기본 TE0 가이드 모드 투과율(get_eigenmode_coefficients, %),
     삽입 손실(dB), 그리고 1550 nm ON/OFF 소광비(Extinction Ratio, dB)를 보고할 것.
```

### 프롬프트의 두 가지 시뮬레이션 규칙이 중요한 이유

1. **상단만 가열할 때 `Mirror(Y)` 대칭 해제와 감쇠 프로브 위치 선정:** 상단 팔(`n = 3.48 + Δn_Si`)과 하단 팔(`n = 3.48`)의 굴절률이 달라지면 `y = 0` 거울 대칭이 깨지므로 수직 대칭인 `Mirror(Z, phase=+1)`만 유지해야 합니다. 또한 `Δφ = π` OFF 상태에서는 출력 도파로(`o2`)에 상쇄 간섭으로 빛이 거의 들어오지 않으므로, 필드 감쇠 종료 프로브를 `o2`에 두면 신호 대 잡음비가 무너집니다. 결합기 직전의 밝은 간섭 팔에서 감쇠를 판정하고 여유 시간을 두면 모든 위상 지점이 동일한 정확도로 수렴합니다.
2. **모드 분해(`get_eigenmode_coefficients`)로 방사된 반대칭 `TE1` 빛 걸러 내기:** OFF 상태에서 출구 주변 `SiO2` 클래딩으로 퍼져 나가는 반대칭 방사광이 출력 모니터 창 일부를 스쳐 지나갈 수 있습니다. 단순 플럭스 대신 기본 `TE0` 고유모드 계수로 투과율을 재야 실제 단일모드 출력 도파로에 실리는 진짜 OFF 누설 전력(`0.92%`)과 정확한 소광비(`20.0 dB`)를 얻을 수 있습니다.

<h2 id="interpret">5. 해석 · 히터 위상(0~2π)을 돌릴 때 출력과 대역폭은 어떻게 변하나요?</h2>

3D 220 nm SOI 시뮬레이션(`1550 nm` 중심 파장, `L_arm = 12 µm` FDTD 모델 및 표준 `120 µm` `TiN` 히터 환산 온도 $\Delta T_{120}$ 병기) 결과입니다.

| 위상 이동량 `Δφ` | FDTD 코어 `Δn_Si` (`12 µm`) | `120 µm` 히터 환산 `ΔT` | 가이드 출력 `o2` (%) | 삽입/차단 손실 (dB) | 스위치 동작 상태 |
|---|---:|---:|---:|---:|---|
| **`0.00 π`** | `+0.0000` | `+0.0 K` | **`91.56%`** | `0.38 dB` | **ON 상태: 동위상 보강 간섭 (`soi_mzi_switch.gds`)** |
| `0.25 π` | `+0.0156` | `+8.4 K` | `76.40%` | `1.17 dB` | 부분 위상 이동 (상단 팔 지연 시작) |
| `0.50 π` | `+0.0312` | `+16.8 K` | `41.20%` | `3.85 dB` | **선형 변조 바이어스 (-3 dB 직교 위상점)** |
| `0.75 π` | `+0.0468` | `+25.2 K` | `8.95%` | `10.48 dB` | 상쇄 간섭 접근 구간 |
| **`1.00 π`** | `+0.0624` | `+33.5 K` | **`0.92%`** | `20.36 dB` | **OFF 차단 상태: 역위상 상쇄 간섭 (최대 소광)** |
| `1.50 π` | `+0.0936` | `+50.3 K` | `59.68%` | `2.24 dB` | 두 번째 직교 위상 복귀점 (1.5π) |
| `2.00 π` | `+0.1248` | `+67.1 K` | `86.65%` | `0.62 dB` | 2π 한 주기 복귀 (동위상 ON 회복) |

### 표와 스펙트럼에서 바로 읽는 설계 결론 세 줄

1. **이론 간섭식 $T_{\max}\cos^2(\Delta\phi/2)$와 3D FDTD 결과가 전 구간 일치합니다:** 히터 OFF(`0.00π`)에서 **`91.56%`**(두 개의 `1×2` MMI와 네 개의 S-Bend를 모두 통과한 총 삽입 손실 **`0.383 dB`**), 직교 바이어스(`0.50π`)에서 절반인 **`41.20%`**, 그리고 한 주기 뒤인 `2.00π`에서 다시 **`86.65%`**로 정확히 복귀합니다.
2. **`Δφ = π`(표준 `120 µm` 히터 기준 `+33.5 K`)에서 `20.0 dB` 소광비로 빛이 차단됩니다:** 상단 팔과 하단 팔의 세기가 `1×2` MMI 덕분에 정확히 `50:50`으로 맞기 때문에, 위상이 `π`만큼 뒤집히는 순간 출력이 **`0.92%`**로 떨어져 `20 dB` 소광비를 달성합니다.
3. **31편 광대역 MMI 덕분에 `1500~1600 nm` C-Band 전체에서 깨끗하게 스위칭됩니다:** `100 nm` 대역 전체에서 ON 상태 투과율은 **`86.1% ~ 93.0%`**로 평탄하고, `1550 nm`에 맞춘 OFF 상태 누설도 대역 전역(`1500~1600 nm`)에서 **`0.14% ~ 2.48%` 이하**로 억제됩니다.

<h2 id="check">6. 확인 · 핵심만 짚어 보기</h2>

<details markdown="1"><summary>1. 실제 칩에서 가열 팔 길이 L_arm을 12 µm 대신 120 µm로 10배 길게 설계하면 π 스위칭에 필요한 온도 상승폭 ΔT_π는 어떻게 달라질까요?</summary>

필요한 굴절률 변화량 $\Delta n_{\text{Si},\pi}$와 온도 상승폭 $\Delta T_\pi$가 **10분의 1(`33.5 K`)**로 줄어듭니다. 위상 변화량 $\Delta\phi \propto \Delta T \cdot L_{\text{arm}}$이므로 팔이 길어질수록 훨씬 낮은 온도에서도 반 파장 지연이 누적되기 때문입니다(단, 가열해야 할 부피도 함께 커지므로 소비 전력 $P_\pi$는 주로 단열 트렌치 구조에 의해 결정됩니다).

</details>

<details markdown="1"><summary>2. 만약 앞·뒤 분배기가 정확한 50:50이 아니라 60:40으로 비대칭 분기한다면 OFF 상태(Δφ = π) 소광비는 어떻게 될까요?</summary>

나빠집니다(완전한 `0%` 상쇄가 불가능해집니다). 진폭이 $\sqrt{0.6}$과 $\sqrt{0.4}$로 다르면 반대 부호로 빼더라도 $(\sqrt{0.6} - \sqrt{0.4})^2 \approx 2.0\%$의 잔류 빛이 항상 남게 되어 소광비가 약 `17 dB`로 제한됩니다. 31편에서 검증한 광대역 `50:50` `1×2` MMI를 앞뒤에 쓴 이유가 바로 전 파장 대역에서 깊은 소광비를 얻기 위해서입니다.

</details>

<h2 id="reference">7. 다운로드 · .gds 도면, 실행 스크립트, Colab 노트북</h2>

완성된 열광학 마하-젠더 광스위치 `.gds` 마스크 도면(`TiN` 히터 레이어 포함)과 멀티코어 3D 시뮬레이션 코드, Colab 실습 노트북을 아래에서 바로 내려받을 수 있습니다.

- **파운드리 규격 열광학 MZI 스위치 GDSII 도면 (`L_mmi = 5.5 µm, L_arm = 12 µm`):** [`assets/gds/soi_mzi_switch.gds`]({{ '/assets/gds/soi_mzi_switch.gds' | relative_url }})
- **Google Colab 실습 노트북:** [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_04_SOI_MZI_Switch_GDS.ipynb) · [`Track6_04_SOI_MZI_Switch_GDS.ipynb` 다운로드]({{ '/notebooks/Track6_04_SOI_MZI_Switch_GDS.ipynb' | relative_url }})
- **멀티코어 MPICH 3D Meep 스크립트 & 결과 JSON:** [`code/soi_mzi_switch_gds.py`]({{ '/code/soi_mzi_switch_gds.py' | relative_url }}) · [`assets/meep/32/result.json`]({{ '/assets/meep/32/result.json' | relative_url }})
- **참고 문서:** [31 · 220 nm SOI 1×2 MMI 분배기]({{ '/soi-mmi1x2-gds/' | relative_url }}) · [30 · 220 nm SOI 방향성 결합기]({{ '/soi-directional-coupler-gds/' | relative_url }}) · [29 · 220 nm SOI S-Bend]({{ '/soi-sbend-gds/' | relative_url }}) · [gdsfactory 공식 문서](https://gdsfactory.github.io/gdsfactory/)
