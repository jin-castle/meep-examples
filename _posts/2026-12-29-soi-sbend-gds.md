---
layout: lesson
permalink: /soi-sbend-gds/
lesson_title: "GDSII 레이아웃을 그대로 FDTD에 넣으면 S-파라미터는 어떻게 달라질까요?"
lesson_summary: "gdsfactory로 생성한 220 nm SOI 실리콘 S-Bend(Δy = 2.0 µm)의 GDSII 파일을 gdstk로 읽어 Meep 2D 슬래브 유효굴절률(EIM)·3D SOI 및 JAX 기반 3D fdtdx로 교차검증합니다. PDK 최소 곡률반경(R_min ≥ 3.5 µm) 경계와 GDSII-FDTD 변환 시 흔히 겪는 세 가지 함정을 실제 수치로 진단합니다."
lesson_goals:
  - "gdsfactory로 코어·광원·입출력 포트 레이어를 분리한 5-레이어 GDSII 테스트벤치(soi_sbend.gds)를 생성하고 gdstk 폴리곤을 Meep mp.Prism으로 변환한다."
  - "220 nm SOI(500 × 220 nm) S-Bend에서 2D 슬래브 유효굴절률(n_slab = 2.8514) 스윕과 3D 완전 벡터 계산(Meep 1.33.0 · fdtdx 0.6.2)의 S21·S11 차이를 해석한다."
  - "KLayout $$$CONTEXT_INFO$$$ 메타 셀, PML 앞 포트 절단으로 인한 11 dB 가짜 단면 반사, 복셀 계단화(staircasing) 오차를 구분하고 예방한다."
lesson_prerequisites: "04편: 도파로 모드와 EigenModeSource · 05편: 도파로 굽힘 손실 · 27편: 모드 분해"
date: 2026-12-29
title: "Meep 예제 29 · 220 nm SOI S-Bend와 GDSII 라운드트립 — gdsfactory 레이아웃부터 2D EIM · 3D Meep · fdtdx 교차검증까지"
title_en: "Meep Example 29 · 220 nm SOI S-Bend from GDSII — gdsfactory Layout to 2D EIM, 3D Meep, and fdtdx S-Parameters"
lang: ko
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "2D EIM 6개 길이 스윕 약 20초 · 3D SOI 단일 실행 약 45초 (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, gdstk, fdtdx, sbend, s-parameters]
image: /assets/meep/29/02_sparam_benchmark.ko.png
excerpt: "gdsfactory로 설계한 220 nm SOI 실리콘 S-Bend(soi_sbend.gds)를 gdstk로 읽어 Meep 2D EIM·3D SOI 및 JAX 기반 3D fdtdx 0.6.2에서 동일한 GDSII 파일로 S-파라미터를 교차검증하고, PDK 최소 곡률반경과 PML 연장 규칙을 확인합니다."
---
<h2 id="observe">1. 관찰: 테이프아웃용 GDSII 파일을 그대로 FDTD에 넣을 수 있을까요?</h2>

04·05편에서는 코드 안에서 `mp.Block`이나 원호 수식으로 도파로를 직접 그렸습니다. 하지만 실제 실리콘 포토닉스 칩(220 nm SOI) 설계에서는 파운드리 테이프아웃에 사용하는 **GDSII 레이아웃(`.gds`)** 자체가 진실의 원천(single source of truth)이 되어야 합니다. 코드로 따로 그린 이상적인 도파로와 실제 마스크에 들어가는 다각형(polygon)이 어긋나면, 굽힘 반경 위반이나 포트 절단 반사를 놓친 채 테이프아웃하게 됩니다.

아래 그래프는 `gdsfactory`로 생성한 3차 베지어(cubic Bezier) S-Bend(수직 오프셋 $\Delta y = 2.0\text{ }\mu\text{m}$, 폭 $w = 500\text{ nm}$, 두께 $t_{\mathrm{Si}} = 220\text{ nm}$)의 실제 `.gds` 파일을 **Meep 2D 슬래브 유효굴절률(EIM)**, **Meep 3D SOI**, 그리고 독립 GPU/JAX 솔버인 **`fdtdx 0.6.2`**에 동일하게 불러와 계산한 $\lambda_0 = 1550\text{ nm}$ 기본 $\mathrm{TE}_0$ 삽입손실($-10\log_{10}|S_{21}|^2$)과 C-Band 반사손실($-10\log_{10}|S_{11}|^2$)입니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" alt="220 nm SOI S-Bend의 수평 길이 L에 따른 2D EIM, 3D Meep, 3D fdtdx 삽입손실 비교 및 PML 관통 연장과 포트 절단 GDS의 C-Band 반사손실 비교" loading="eager"></a>
<figcaption>동일한 GDSII 폴리곤에서 계산한 검증 결과(Meep 1.33.0 및 fdtdx 0.6.2). (a) PDK 최소 곡률반경(R_min = 3.5 µm, L ≈ 5.2 µm) 경계를 넘으면 삽입손실이 0.01 dB 이하로 수렴합니다. (b) GDS 도파로를 포트 핀에서 끊으면 PML 앞 실리콘-산화막 단면 반사로 반사손실이 37~60 dB에서 11 dB로 급락합니다.</figcaption>
</figure>

전이 길이 $L = 2.0\text{ }\mu\text{m}$($R_{\min} = 0.65\text{ }\mu\text{m}$, DRC 위반)에서는 급격한 곡률 변화로 인해 3D Meep 기준 **1.469 dB**(3D `fdtdx` **1.645 dB**, 2D EIM **2.213 dB**)의 방사 손실이 발생합니다. 반면 표준 PDK 규칙($R_{\min} \ge 3.5\text{ }\mu\text{m}$)을 통과하는 기준 레이아웃 **$L = 8.0\text{ }\mu\text{m}$**($R_{\min} = 6.67\text{ }\mu\text{m}$)에서는 2D EIM **0.0060 dB**, 3D Meep **0.0012 dB**로 사실상 무손실 전파가 확인됩니다.

<h2 id="predict">2. 예측: 2D 유효굴절률 근사와 GDS 포트 절단은 결과를 어느 쪽으로 흔들까요?</h2>

<fieldset class="prediction">
<legend>급격히 꺾이는 짧은 S-Bend(L = 2 µm)에서 2D 슬래브 유효굴절률(EIM) 모델의 삽입손실은 실제 3D 220 nm SOI 계산과 비교해 어떻게 나올까요?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="overestimate"> 2D EIM이 측면 코어-클래딩 굴절률 대비를 낮춰 잡으므로(3.48 → 2.8514) 3D보다 굽힘 방사 손실을 더 크게(보수적으로) 예측한다.</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="identical"> 수직 방향 유효굴절률을 정확히 맞췄으므로 모든 곡률반경에서 3D와 0.01 dB 이내로 일치한다.</label>
</fieldset>

220 nm 실리콘 슬래브의 수직 $\mathrm{TE}_0$ 유효굴절률은 $n_{\mathrm{slab}} = 2.8514$입니다. 2D EIM은 코어 굴절률을 벌크 실리콘($3.48$) 대신 $2.8514$로 치환하므로, 측면 산화막($1.44$)과의 굴절률 차 $\Delta n$이 줄어듭니다. 완만한 굽힘($L \ge 6\text{ }\mu\text{m}$)에서는 두 모델 모두 손실이 $0.01\text{ dB}$ 이하로 수렴하지만, 극단적으로 급한 굽힘($L = 2\text{ }\mu\text{m}$)에서는 2D EIM의 모드 구속이 약해져 3D보다 약 $0.74\text{ dB}$ 더 큰 손실을 예측합니다.

<h2 id="understand">3. 원리: 5-레이어 GDSII 테스트벤치와 고유모드 S-파라미터</h2>

{% include chapter-illustration.html %}

레이아웃 파일 하나로 구조와 측정 위치를 동시에 고정하려면, 실리콘 코어뿐 아니라 **광원과 포트 모니터 직사각형도 전용 GDS 레이어**에 함께 기록하는 것이 가장 안전합니다. 본 예제의 [`soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }})는 다음 5개 레이어 규약을 사용합니다.

| GDS 레이어 `(layer, datatype)` | 역할 | 물리 치수 (`L = 8.0 µm` 기준 셀) | FDTD 변환 객체 |
|---|---|---|---|
| `(1, 0)` | 220 nm Si 도파로 코어 | 폭 $0.50\text{ }\mu\text{m}$, $x = -7.6 \to +7.6\text{ }\mu\text{m}$ (PML 완전 관통) | `mp.Prism(..., height=0.22)` / `fdtdx.ExtrudedPolygon` |
| `(10, 0)` | FDTD 계산 셀 외곽선 | $14.0 \times 7.0\text{ }\mu\text{m}^2$ (내부에 $1.0\text{ }\mu\text{m}$ PML 배치) | `cell_size` 기준 상자 |
| `(15, 0)` | 입력 `EigenModeSource` 평면 | $x = -5.55\text{ }\mu\text{m}$, 폭 $2.5\text{ }\mu\text{m}$ | 기본 $\mathrm{TE}_0$ 모드 여기 (`ODD_Y + EVEN_Z`) |
| `(11, 0)` | Port 1 반사·기준 모니터 | $x = -5.05\text{ }\mu\text{m}$, 폭 $2.5\text{ }\mu\text{m}$ | 입사 기준 진폭 $a_1^+$ 및 반사파 $b_1^-$ 추출 |
| `(12, 0)` | Port 2 출력 투과 모니터 | $x = +5.25\text{ }\mu\text{m}$, 폭 $2.5\text{ }\mu\text{m}$ | 투과 기본 모드 진폭 $b_2^+$ 추출 |

복소 고유모드 계수 $a_1^+$ (동일 격자의 직선 기준 도파로 Port 1 전방 계수), $b_1^-$ (기준장을 뺀 S-Bend Port 1 후방 계수), $b_2^+$ (S-Bend Port 2 전방 계수)로부터 복소 S-파라미터와 데시벨 지표를 다음과 같이 정의합니다.

$$
S_{21}(\omega) = \frac{b_2^+(\omega)}{a_1^+(\omega)}, \qquad
S_{11}(\omega) = \frac{b_1^-(\omega)}{a_1^+(\omega)}, \qquad
\mathrm{IL}_{\mathrm{dB}} = -10\log_{10}|S_{21}|^2, \qquad
\mathrm{RL}_{\mathrm{dB}} = -10\log_{10}|S_{11}|^2.
$$

왜 단순 플럭스 비율($P_{\mathrm{out}} / P_{\mathrm{in}}$) 대신 고유모드 투영 $|S_{21}|^2$를 써야 할까요? $L = 2.0\text{ }\mu\text{m}$ 계산에서 Port 2 모니터($2.5\text{ }\mu\text{m}$ 폭)를 통과한 **전체 포인팅 플럭스 비율은 $0.8488$**이지만, 실제로 출력 도파로의 기본 $\mathrm{TE}_0$ 모드에 결합된 **$|S_{21}|^2$는 $0.6008$**에 불과합니다. 나머지 $24.8\%$는 굽힘부에서 클래딩으로 뿜어져 나온 방사광이 출력 모니터 단면을 비스듬히 스쳐 지나간 것이므로, 다음 소자로 전달되지 않습니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" alt="5-레이어 GDSII 테스트벤치 구조, 220 nm SOI 단면 모드 유효굴절률, 그리고 L=2 µm 방사 누설과 L=8 µm 저손실 유도의 3D 정상상태 Re(Ey) DFT 장 분포" loading="lazy"></a>
<figcaption>(a) PML을 관통하도록 연장한 5-레이어 GDSII 테스트벤치. (b) 220 nm SOI 단면과 1D 슬래브·2D EIM·3D 채널 유효굴절률. (c, d) 3D SOI z = 0 중앙 단면에서 기록한 λ = 1.55 µm 정상상태 Re(Ey) 분포(동일한 0 중심 대칭 RdBu 색 눈금).</figcaption>
</figure>

<h2 id="run">4. 실행: GDSII 생성부터 Meep · fdtdx 교차검증까지</h2>

- **다운로드 및 즉시 실행 자료:** [표준 GDSII 레이아웃 (`soi_sbend.gds`)]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [Meep 2D/3D 검증 스크립트 (`soi_sbend_gds.py`)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [3D JAX `fdtdx` 교차검증 스크립트 (`soi_sbend_fdtdx.py`)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [Colab GPU 노트북 (`.ipynb`)]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [Google Colab에서 바로 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [검증 수치 JSON (`result.json`)]({{ '/assets/meep/29/result.json' | relative_url }})

로컬 환경에서 GDSII 생성과 2D EIM 스윕, 3D SOI 교차검증, 그리고 JAX 기반 `fdtdx` 3D 검증을 순서대로 재현하는 명령은 다음과 같습니다.

```bash
# 1) gdsfactory GDSII 출력 + Meep 1.33.0 프리플라이트(sim.plot2D), 2D EIM 스윕 및 3D SOI 검증
python code/soi_sbend_gds.py --mode all

# 2) 동일한 .gds 파일을 JAX 기반 3D fdtdx 0.6.2(CPU 또는 Colab T4/A100 GPU)에서 교차검증
python code/soi_sbend_fdtdx.py --spacing-nm 40 --lengths 2.0 4.0 8.0
```

`gdstk`로 `.gds` 파일을 읽어 Meep의 `mp.Prism`으로 넘길 때는 **`gdsfactory 9` / KLayout 메타데이터 셀 필터링**과 **PML 관통 연장** 두 줄이 핵심입니다.

```python
import gdstk
import meep as mp

def load_gds_layers(gds_path):
    lib = gdstk.read_gds(str(gds_path))
    # 함정 1 방지: gdsfactory 9 / KLayout이 삽입하는 $$$CONTEXT_INFO$$$ 메타 셀을 반드시 제외!
    top = [c for c in lib.top_level() if not c.name.startswith("$$$")][0].copy()
    top.flatten()
    by_layer = {}
    for poly in top.polygons:
        by_layer.setdefault((poly.layer, poly.datatype), []).append(poly.points)
    return by_layer

layers = load_gds_layers("assets/gds/soi_sbend.gds")
si_mat = mp.Medium(index=3.48)
geometry = [
    mp.Prism(
        vertices=[mp.Vector3(float(x), float(y), 0.0) for x, y in pts],
        height=0.22,                  # 2D EIM에서는 mp.inf 와 n_slab = 2.8514 사용
        axis=mp.Vector3(0, 0, 1),
        center=mp.Vector3(0, 0, 0),   # mp.Prism의 center는 무게중심이 아니라 돌출 범위의 중심!
        material=si_mat,
    )
    for pts in layers[(1, 0)]
]
```

<h2 id="interpret">5. 해석: 2D EIM · 3D Meep · 3D fdtdx 수치 대조와 3가지 실무 함정</h2>

$\lambda_0 = 1550\text{ nm}$($\Delta y = 2.0\text{ }\mu\text{m}$, $w = 500\text{ nm}$, $t_{\mathrm{Si}} = 220\text{ nm}$)에서 세 솔버가 동일한 `.gds` 폴리곤에 대해 계산한 정량 결과는 아래 표와 같습니다.

| 전이 길이 $L$ ($\mu\text{m}$) | 최소 곡률반경 $R_{\min}$ ($\mu\text{m}$) | PDK DRC ($R_{\min} \ge 3.5\text{ }\mu\text{m}$) | Meep 2D EIM $|S_{21}|^2$ / IL (`res=32`) | Meep 3D SOI $|S_{21}|^2$ / IL (`res=24`) | `fdtdx` 3D JAX $|S_{21}|^2$ / IL ($\Delta x = 40\text{ nm}$) | Meep 2D / 3D 반사손실 RL |
|---|---|---|---|---|---|---|
| `2.0` | `0.653` | 위반 | `0.6008` (`2.213 dB`) | `0.7130` (`1.469 dB`) | `0.6847` (`1.645 dB`) | `53.5 dB` / `42.7 dB` |
| `3.0` | `1.305` | 위반 | `0.8814` (`0.548 dB`) | — | — | `52.1 dB` / — |
| `4.0` | `2.087` | 위반 | `0.9815` (`0.081 dB`) | `0.9914` (`0.038 dB`) | `0.9673` (`0.144 dB`) | `41.1 dB` / `32.5 dB` |
| `6.0` | `4.057` | **통과** | `0.9975` (`0.011 dB`) | — | — | `46.9 dB` / — |
| **`8.0` (`soi_sbend.gds`)** | **`6.669`** | **통과 (기준)** | **`0.9986` (`0.0060 dB`)** | **`0.9997` (`0.0012 dB`)** | **`0.9681` (`0.1407 dB`)** | **`37.1 dB` / `41.6 dB`** |
| `12.0` | `13.976` | **통과** | `0.9998` (`0.0011 dB`) | — | — | `59.5 dB` / — |

### 왜 `L = 8 µm`에서 Meep 3D(`0.0012 dB`)와 `fdtdx` 3D(`0.1407 dB`)의 미세 손실이 다를까요?

두 3D 솔버는 거의 같은 격자 크기(Meep `res = 24` $\rightarrow \Delta x = 41.7\text{ nm}$, `fdtdx` $\Delta x = 40\text{ nm}$)와 동일한 `soi_sbend.gds` 파일을 사용했습니다.
1. 방사 손실이 지배적인 $L = 2.0\text{ }\mu\text{m}$에서는 Meep 3D(`1.469 dB`)와 `fdtdx` 3D(`1.645 dB`)가 **`0.175 dB` 이내로 일치**하며, 2D EIM(`2.213 dB`)이 과대평가한 방사 손실을 똑같이 바로잡습니다.
2. 반면 방사 손실이 사라진 $L = 8.0\text{ }\mu\text{m}$에서는 **유전율 이산화 방식의 차이**가 드러납니다. `fdtdx`에서 $x$축에 정렬된 직선 기준 도파로는 $|S_{21}|^2 = 0.99983$($0.0007\text{ dB}$)이지만, $\Delta y = 2.0\text{ }\mu\text{m}$만큼 비스듬히 이동하는 S-Bend는 $40\text{ nm}$ 이진 복셀 격자(`ExtrudedPolygon`) 위에서 측벽이 50번의 계단(staircase)으로 꺾이며 약 $3.1\%$($0.14\text{ dB}$)의 수치 산란을 겪습니다. 반면 Meep 3D는 비등방성 서브픽셀 유전율 평활화(`eps_averaging=True`)로 경계면 법선 방향 텐서를 평균화하므로 $\Delta x = 41.7\text{ nm}$에서도 `0.0012 dB`에 도달합니다(2D EIM 해상도 사다리 `res = 24 / 32 / 48`에서도 $L = 8\text{ }\mu\text{m}$ 삽입손실은 `0.0045 / 0.0060 / 0.0050 dB`로 수렴). 따라서 GPU 복셀 FDTD(`fdtdx`)로 $0.02\text{ dB}$ 이하의 초저손실 수동 소자를 정밀 검산할 때는 Colab A100 등에서 `--spacing-nm 20` 이하의 촘촘한 격자를 사용하는 것이 좋습니다.

### GDSII → FDTD 실무 함정 3가지와 해결책

| 실무 함정 | 실제 관측 증상 | 원인 및 해결책 |
|---|---|---|
| **1. `$$$CONTEXT_INFO$$$` 최상위 셀 함정** | `lib.top_level()[0]`에 폴리곤이 0개여서 빈 진공 셀이 시뮬레이션됨 | `gdsfactory 9` / KLayout은 PCell 메타데이터를 `$$$CONTEXT_INFO$$$`라는 별도 top-level 셀에 저장합니다. 반드시 `not c.name.startswith("$$$")`로 실제 소자 셀을 고른 뒤 `top.flatten()`을 호출하세요. |
| **2. 포트 핀 단면 절단(Facet) 함정** | $L = 8\text{ }\mu\text{m}$ 반사손실이 `37.1 dB`에서 **`10.98 dB`**(~8% 반사)로 추락하고, 투과율이 `-0.44 dB`(100% 초과 가짜 이득) ~ `+0.69 dB`로 진동함 | GDS 셀 경계(포트 핀)에서 실리콘 코어가 끊기면 PML 앞에서 $n = 2.85 \to 1.44$ 파셋 반사와 패브리-페로 공진이 생깁니다. 테스트벤치에서 입출력 리드를 PML 끝 너머까지 연장하세요. |
| **3. `fdtdx 0.6.2` 스칼라 투자율 배열 오류** | `tidy3d` 모드 솔버 호출 시 `ValueError: A mode-solver material array must be 2D isotropic data or have shape (9, Nx, Ny)` 발생 | 비자성 소자에서 `inv_permeabilities`가 스칼라 `1.0`으로 남아 최신 `tidy3d` 검증기에서 거절됩니다. `init_sharded` 직후 `arrays.aset("inv_permeabilities", jnp.ones_like(arrays.inv_permittivities))`로 브로드캐스팅하면 해결됩니다. |

<h2 id="check">6. 확인: 데이터로 설계 판단 내리기</h2>

<details markdown="1"><summary>1. 출력 모니터의 전체 플럭스 투과율이 85%라면 기본 모드 삽입손실이 약 0.7 dB라고 보고해도 될까요?</summary>

안 됩니다. $L = 2.0\text{ }\mu\text{m}$에서 전체 플럭스 비율은 $0.8488$($0.71\text{ dB}$)이지만 실제 기본 $\mathrm{TE}_0$ 모드 결합률 $|S_{21}|^2$는 $0.6008$(**$2.213\text{ dB}$**)입니다. 굽힘부에서 빠져나온 클래딩 방사광이 가까운 출력 모니터를 함께 통과하므로 반드시 `get_eigenmode_coefficients`로 목표 모드 성분만 분리해야 합니다.

</details>

<details markdown="1"><summary>2. 포트 절단 GDS 실험에서 삽입손실이 -0.443 dB(|S21|² > 1)로 나온 파장이 있는 이유는 무엇인가요?</summary>

수동 소자에서 에너지가 생성된 것이 아니라, 직선 기준 도파로와 절단된 S-Bend의 입력 단면 반사 위상이 달라 주파수별 패브리-페로 정상파가 입력 기준 정규화 분모와 간섭했기 때문입니다. 도파로 코어가 PML을 완전히 관통하도록 연장하면 이 리플은 즉시 사라집니다.

</details>

<details markdown="1"><summary>3. 파운드리 DRC가 R_min ≥ 3.5 µm일 때 Δy = 2.0 µm 오프셋 S-Bend의 최소 안전 길이는 얼마인가요?</summary>

3차 베지어 S-Bend의 최소 곡률반경은 $R_{\min} \approx L^2 / (3\sqrt{3}\,\Delta y)$ 수준으로 커지므로, $\Delta y = 2.0\text{ }\mu\text{m}$에서 $R_{\min} \ge 3.5\text{ }\mu\text{m}$를 만족하려면 $L \gtrsim 5.2\text{ }\mu\text{m}$가 필요합니다. 본 스윕에서 $L = 6.0\text{ }\mu\text{m}$($R_{\min} = 4.06\text{ }\mu\text{m}$, IL `0.011 dB`)부터 DRC와 광학 손실 기준을 동시에 통과하며, $L = 8.0\text{ }\mu\text{m}$($R_{\min} = 6.67\text{ }\mu\text{m}$, 3D IL `0.0012 dB`)를 여유 있는 표준 셀로 채택했습니다.

</details>

<h2 id="reference">7. 참고 자료와 다음 단계</h2>

- **선행 학습:** [04 · 직선 도파로와 가이드 모드]({{ '/straight-waveguide/' | relative_url }}) · [05 · 90° 도파로 굽힘과 반경 트레이드오프]({{ '/waveguide-bend-90/' | relative_url }}) · [27 · 모드 분해와 플럭스 진단]({{ '/mode-decomposition/' | relative_url }})
- **공식 문서 및 오픈소스 도구:** [Meep · GDSII Import 튜토리얼](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · `coupler.py` 예제](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory 문서](https://gdsfactory.github.io/gdsfactory/) · [gdstk 저장소](https://github.com/heitzmann/gdstk) · [fdtdx (JAX 3D FDTD)](https://github.com/ymahlau/fdtdx)
- **재현 파일 묶음:** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [`code/soi_sbend_gds.py`]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py`]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb`]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
