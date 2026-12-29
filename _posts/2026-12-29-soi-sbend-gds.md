---
layout: lesson
permalink: /soi-sbend-gds/
lesson_title: "GDSII 도파로 레이아웃을 그대로 FDTD에 불러오려면 무엇을 확인해야 할까요?"
lesson_summary: "gdsfactory로 그린 220 nm 실리콘 S-Bend(.gds)를 gdstk로 읽어 Meep(2D·3D)과 3D GPU 솔버 fdtdx에서 투과율과 반사율을 계산합니다. 굽힘 길이에 따라 빛이 새지 않는 최소 반경을 찾고, .gds 파일을 불러올 때 자주 생기는 세 가지 실수를 점검합니다."
lesson_goals:
  - "gdsfactory로 실리콘 도파로와 광원·포트 위치를 담은 .gds 파일을 만들고, gdstk 다각형을 Meep의 mp.Prism으로 불러온다."
  - "2 µm 높이 차이를 잇는 S-Bend에서 길이 L을 늘릴 때 투과율(%)과 손실(dB)이 어떻게 달라지는지 2D 근사와 3D 계산으로 비교한다."
  - ".gds 도파로 끝을 PML 앞에서 끊었을 때 생기는 단면 반사와 메타데이터 셀 오류를 예방한다."
lesson_prerequisites: "04편: 도파로 모드와 EigenModeSource · 05편: 도파로 굽힘 손실 · 27편: 모드 분해"
date: 2026-12-29
title: "Meep 예제 29 · 실리콘 S-Bend와 GDSII 레이아웃 — gdsfactory 설계부터 Meep 2D/3D · fdtdx 검증까지"
title_en: "Meep Example 29 · Silicon S-Bend from a GDSII Layout — gdsfactory to Meep 2D/3D and fdtdx"
lang: ko
translation_key: soi-sbend-gds
series: meep-examples
part: 29
level: intermediate
runtime: "2D 길이 6개 스윕 약 20초 · 3D 단일 길이 약 45초 (Meep 1.33.0)"
meep_version: "1.33.0"
official_example: "https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/"
tags: [meep, fdtd, silicon-photonics, gdsii, gdsfactory, gdstk, fdtdx, sbend]
image: /assets/meep/29/02_sparam_benchmark.ko.png
excerpt: "gdsfactory로 그린 220 nm 실리콘 S-Bend(soi_sbend.gds)를 Meep 2D/3D와 3D fdtdx에 그대로 불러와 길이에 따른 굽힘 손실과 PML 연장 조건을 확인합니다."
---
<h2 id="observe">1. 관찰 · 짧은 S-Bend와 완만한 S-Bend에서 빛은 어디로 갈까요?</h2>

S-Bend는 높이가 서로 다른 두 도파로를 부드러운 S자 곡선으로 이어 주는 기본 배선 소자입니다. 실제 칩 제작에서는 코드로 도파로를 따로 그리지 않고, 파운드리에 보낼 마스크 도면 파일인 **GDSII(`.gds`)**를 시뮬레이션에 그대로 불러와 손실을 확인합니다.

아래 그림은 세로로 `2.0 µm` 어긋난 두 포트를 잇는 폭 `500 nm`, 두께 `220 nm` 실리콘 S-Bend의 `.gds` 파일을 **Meep(2D 근사·3D)**과 3D GPU 솔버 **`fdtdx`**에 불러와 계산한 `1550 nm` 결과입니다.

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/02_sparam_benchmark.ko.png' | relative_url }}" alt="S-Bend 수평 길이 L에 따른 1550 nm 삽입손실(dB) 그래프와 PML 관통 연장 대 포트 절단 GDS의 반사손실 그래프" loading="eager"></a>
<figcaption>실제 .gds 다각형을 불러와 계산한 결과(Meep 1.33.0, fdtdx 0.6.2). (a) 가로 길이 L이 6 µm 이상이 되어 최소 곡률반경 3.5 µm 기준을 넘으면 손실이 0.01 dB 이하(투과율 99.75% 이상)로 줄어듭니다. (b) 도파로를 PML 앞에서 끊으면 끝면에서 약 8%가 반사되어 반사손실이 11 dB로 나빠집니다.</figcaption>
</figure>

가로 길이 `L = 2.0 µm`에서는 곡선이 너무 급하게 꺾여(최소 반경 `0.65 µm`), 입력된 빛의 약 `29%`가 유리(`SiO2`) 클래딩으로 새어 나갑니다(3D Meep 투과율 **71.3%**, 손실 **1.47 dB**). 반면 가로 길이를 **`L = 8.0 µm`**(최소 반경 `6.67 µm`)로 늘리면 3D Meep 기준 **99.97%(손실 0.0012 dB)**가 출력 도파로의 기본 모드로 깔끔하게 전달됩니다.

<h2 id="predict">2. 예측 · 2D 근사 계산은 3D보다 손실을 어떻게 예측할까요?</h2>

<fieldset class="prediction">
<legend>두께 220 nm를 유효굴절률 하나로 압축한 2D 계산은 급하게 꺾이는 S-Bend(L = 2 µm)의 손실을 실제 3D 계산보다 어떻게 예측할까요?</legend>
<label><input type="radio" name="soi-sbend-gds-prediction" value="overestimate"> 코어 굴절률을 낮춰 잡으므로(3.48 → 2.8514) 빛을 가두는 힘이 약해져 3D보다 손실을 더 크게 예측한다.</label>
<label><input type="radio" name="soi-sbend-gds-prediction" value="identical"> 두께 방향 유효굴절률을 맞췄으므로 급한 굽힘에서도 3D와 거의 같은 값이 나온다.</label>
</fieldset>

첫 번째가 맞습니다. 두께 `220 nm` 실리콘 판의 유효굴절률은 `2.8514`입니다. 2D 계산에서는 실리콘 굴절률 `3.48` 대신 `2.8514`를 쓰기 때문에 옆면 유리(`1.44`)와의 굴절률 차이가 줄어들고, 급한 커브(`L = 2 µm`)에서 빛이 더 쉽게 밖으로 샙니다(`60.1%` 대 3D `71.3%`). 반대로 완만한 커브(`L ≥ 6 µm`)에서는 2D와 3D 모두 투과율이 `99.7%` 이상으로 모이므로, 빠른 길이 탐색에는 2D를 쓰고 최종 치수만 3D로 검산하면 효율적입니다.

<h2 id="understand">3. 원리 · 하나의 .gds 파일에 도파로와 측정면 함께 담기</h2>

{% include chapter-illustration.html %}

도면 파일과 시뮬레이션 코드의 좌표가 어긋나지 않도록, [`soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }})에는 실리콘 도파로뿐 아니라 광원과 입·출력 모니터 위치도 서로 다른 레이어 번호에 함께 저장되어 있습니다.

| GDS 레이어 번호 | 역할 | 치수 (`L = 8.0 µm` 기준) | 시뮬레이션에서의 쓰임 |
|---|---|---|---|
| `(1, 0)` | 실리콘 도파로 코어 | 폭 `0.50 µm`, 두께 `0.22 µm`, `x = −7.6 → +7.6 µm` | `mp.Prism`으로 돌출(양 끝이 PML을 끝까지 통과) |
| `(10, 0)` | 계산 영역 상자 | `14.0 × 7.0 µm²` (안쪽 `1.0 µm` 두께가 PML) | 계산 셀(`cell_size`) 크기 지정 |
| `(15, 0)` | 입력 광원 단면 | `x = −5.55 µm`, 세로 폭 `2.5 µm` | 기본 `TE0` 모드를 오른쪽(`+x`)으로 입사 |
| `(11, 0)` | Port 1 (입력·반사 측정) | `x = −5.05 µm`, 세로 폭 `2.5 µm` | 직선 기준 입력 전력과 되돌아오는 반사량 측정 |
| `(12, 0)` | Port 2 (출력 투과 측정) | `x = +5.25 µm`, 세로 폭 `2.5 µm` | 출력 도파로의 기본 `TE0` 모드 전달량 측정 |

광학 소자 데이터시트에서는 모드 투과율 $T = |S_{21}|^2$와 반사율 $R = |S_{11}|^2$를 보통 데시벨(dB) 단위로 함께 적습니다.

$$
\text{삽입손실 (IL, dB)} = -10\log_{10} T, \qquad
\text{반사손실 (RL, dB)} = -10\log_{10} R.
$$

- **삽입손실(IL)**은 **작을수록 좋습니다** (`0 dB`는 `100%` 통과, `1.47 dB`는 `71.3%` 통과).
- **반사손실(RL)**은 **클수록 반사가 적다는 뜻입니다** (`40 dB`는 `0.01%`만 반사, `11 dB`는 약 `8%`가 반사).

<figure class="lesson-figure">
<a href="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" data-lightbox><img src="{{ '/assets/meep/29/01_gds_layout_dft.ko.png' | relative_url }}" alt="soi_sbend.gds 레이어 배치도, 500×220 nm SOI 단면도, L=2 µm와 L=8 µm의 3D 1550 nm 정상상태 전기장 Re(Ey)" loading="lazy"></a>
<figcaption>(a) PML(초록 빗금) 바깥까지 도파로를 연장한 soi_sbend.gds 배치도. (b) 유리(SiO2) 속 500 × 220 nm 실리콘 코어 단면. (c, d) 3D 계산의 z = 0 중앙 단면에서 본 1550 nm 연속파 Re(Ey) 분포.</figcaption>
</figure>

<h2 id="run">4. 실행 · Colab 노트북과 Python 코드로 바로 돌려보기</h2>

- **파일 받기 및 Colab 실행:** [GDSII 도면 (`soi_sbend.gds`)]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [Meep 2D/3D 코드 (`soi_sbend_gds.py`)]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [3D `fdtdx` 코드 (`soi_sbend_fdtdx.py`)]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [Colab 노트북 (`.ipynb`)]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [Google Colab에서 열기 ↗](https://colab.research.google.com/github/jin-castle/meep-examples/blob/main/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb) · [계산 결과 (`result.json`)]({{ '/assets/meep/29/result.json' | relative_url }})

로컬 터미널에서는 아래 두 명령으로 `.gds` 생성부터 Meep 2D/3D 스윕과 `fdtdx` 3D 검증까지 그대로 재현할 수 있습니다.

```bash
# 1. gdsfactory로 .gds 파일 생성 후 Meep 1.33.0 배치 확인, 2D 길이 스윕, 3D SOI 계산 실행
python code/soi_sbend_gds.py --mode all

# 2. 같은 .gds 파일을 3D JAX fdtdx 0.6.2로 교차검증
python code/soi_sbend_fdtdx.py --spacing-nm 40 --lengths 2.0 4.0 8.0
```

`gdstk`로 `.gds` 다각형을 읽어 Meep의 `mp.Prism`으로 바꾸는 핵심 코드는 다음과 같습니다.

```python
import gdstk
import meep as mp

def load_gds_layers(gds_path):
    lib = gdstk.read_gds(str(gds_path))
    # gdsfactory 9 / KLayout이 함께 저장하는 $$$CONTEXT_INFO$$$ 빈 메타데이터 셀은 건너뜁니다.
    top = [c for c in lib.top_level() if not c.name.startswith("$$$")][0].copy()
    top.flatten()
    by_layer = {}
    for poly in top.polygons:
        by_layer.setdefault((poly.layer, poly.datatype), []).append(poly.points)
    return by_layer

layers = load_gds_layers("assets/gds/soi_sbend.gds")
geometry = [
    mp.Prism(
        vertices=[mp.Vector3(float(x), float(y), 0.0) for x, y in pts],
        height=0.22,                  # 3D 두께 220 nm (2D 근사에서는 mp.inf와 굴절률 2.8514 사용)
        axis=mp.Vector3(0, 0, 1),
        center=mp.Vector3(0, 0, 0),   # 두께 방향 중심 z = 0
        material=mp.Medium(index=3.48),
    )
    for pts in layers[(1, 0)]
]
```

<h2 id="interpret">5. 해석 · 길이별 투과율 비교와 자주 겪는 세 가지 실수</h2>

`1550 nm`에서 높이 차이 `2.0 µm`를 잇는 S-Bend의 길이별 모드 투과율과 손실은 다음과 같습니다.

| 가로 길이 `L` (`µm`) | 최소 반경 (`µm`) | 반경 `≥ 3.5 µm` 통과 | Meep 2D (빠른 근사) | Meep 3D SOI | `fdtdx` 3D (`40 nm` 격자) |
|---|---|---|---|---|---|
| `2.0` | `0.65` | 아니오 | `60.1%` (`2.21 dB`) | **`71.3%`** (`1.47 dB`) | **`68.5%`** (`1.65 dB`) |
| `3.0` | `1.31` | 아니오 | `88.1%` (`0.55 dB`) | — | — |
| `4.0` | `2.09` | 아니오 | `98.1%` (`0.081 dB`) | **`99.1%`** (`0.038 dB`) | `96.7%` (`0.144 dB`) |
| `6.0` | `4.06` | **예** | `99.75%` (`0.011 dB`) | — | — |
| **`8.0` (`soi_sbend.gds`)** | **`6.67`** | **예 (권장)** | **`99.86%`** (`0.006 dB`) | **`99.97%`** (`0.0012 dB`) | `96.81%` (`0.141 dB`) |
| `12.0` | `13.98` | **예** | `99.98%` (`0.001 dB`) | — | — |

### 결과를 읽을 때 꼭 짚어 볼 세 가지

1. **왜 단순 플럭스(`84.9%`) 대신 모드 투과율(`60.1%`)을 읽어야 할까요?** `L = 2.0 µm`에서는 커브 밖으로 샜던 빛도 바로 옆에 놓인 폭 `2.5 µm`짜리 출력 모니터를 비스듬히 지나갑니다. 전체 플럭스는 이 새어 나간 빛까지 합쳐 `84.9%`로 세지만, 실제로 출력 도파로 안에 갇혀 다음 소자로 이어지는 기본 모드 비율(`get_eigenmode_coefficients`)은 `60.1%`뿐입니다.
2. **왜 `L = 8.0 µm`에서 Meep 3D(`99.97%`)와 `fdtdx` 3D(`96.81%`)가 조금 다를까요?** 두 계산 모두 한 칸이 약 `40 nm`인 격자를 썼습니다. 빛이 많이 새는 `L = 2.0 µm`에서는 두 3D 솔버가 `71.3%`와 `68.5%`로 잘 맞습니다. 다만 손실이 거의 `0`에 가까운 `L = 8.0 µm`에서는 격자 경계 처리 차이가 보입니다. Meep은 한 픽셀 안에서 경사진 도파로 벽면을 부드럽게 평균 내는 반면, `fdtdx`는 `40 nm` 픽셀을 계단 모양으로 채우므로 세로로 `2 µm`(50칸) 이동하는 동안 미세한 계단 산란(`0.14 dB`)이 남습니다. GPU에서 아주 작은 손실까지 정밀하게 볼 때는 격자 간격을 `20 nm` 이하로 줄이면 됩니다.
3. **`.gds` 파일을 FDTD로 불러올 때 자주 하는 실수 세 가지:**

| 자주 하는 실수 | 나타나는 현상 | 해결 방법 |
|---|---|---|
| **도파로를 `.gds` 포트 위치에서 바로 끊음** (첫 그래프 오른쪽 주황색 선) | PML 흡수층에 닿기 전에 실리콘이 끝나면 그 평평한 끝면에서 빛의 약 `8%`가 반사되어 반사손실이 `37~60 dB`에서 `11 dB`로 나빠지고 투과율이 출렁입니다. | 시뮬레이션용 셀에서는 입·출력 직선 도파로를 PML 바깥 끝까지 길게 연장합니다. |
| **`lib.top_level()[0]`만 무조건 읽음** | `gdsfactory 9`와 KLayout은 `$$$CONTEXT_INFO$$$`라는 빈 메타데이터 셀을 최상위에 함께 저장해, 도파로가 하나도 없는 빈 공간이 계산될 수 있습니다. | 이름이 `"$$$"`로 시작하는 셀을 제외하고 `top.flatten()`을 호출한 뒤 다각형을 읽습니다. |
| **`fdtdx 0.6.2` 모드 광원 배열 크기 오류** | 최신 `tidy3d` 모드 솔버가 단일 숫자 `inv_permeabilities = 1.0`을 거부하며 `ValueError`를 냅니다. | 유전율 격자와 같은 크기의 `1` 배열로 맞춰 줍니다(예제 코드와 Colab 노트북에 반영됨). |

<h2 id="check">6. 확인 · 스스로 점검하기</h2>

<details markdown="1"><summary>1. 출력 모니터의 전체 플럭스가 85%라면 굽힘 손실이 약 0.7 dB밖에 안 된다고 볼 수 있을까요?</summary>

아닙니다. 짧은 굽힘(`L = 2 µm`) 뒤에서는 코어 밖으로 빠져나온 클래딩 방사광도 출력 모니터를 함께 통과합니다. 다음 도파로에 실제로 전달되는 기본 모드 전력은 `60.1%`(`2.21 dB` 손실, 2D 기준)이므로 모드 분해 계수로 판단해야 합니다.

</details>

<details markdown="1"><summary>2. 도파로를 PML 앞에서 끊었을 때 특정 파장에서 투과율이 100%를 살짝 넘은 것처럼(음수 dB) 보인 이유는 무엇인가요?</summary>

빛이 증폭된 것이 아니라, 잘린 입력 끝면과 출력 끝면 사이에서 반사파가 왕복하며 기준 직선 도파로와 위상이 달라져 정규화 분모와 간섭했기 때문입니다. 도파로를 PML 끝까지 연장하면 이 출렁임은 바로 사라집니다.

</details>

<details markdown="1"><summary>3. 파운드리 설계 규칙이 최소 굽힘 반경 3.5 µm 이상일 때, 2 µm 높이 차이를 잇는 S-Bend는 얼마나 길어야 하나요?</summary>

`L = 4 µm`(최소 반경 `2.09 µm`)까지는 규칙에 미달하고, `L = 6 µm`(최소 반경 `4.06 µm`, 투과율 `99.75%`)부터 설계 규칙과 저손실 조건을 모두 만족합니다. 본 예제의 `soi_sbend.gds`는 여유를 두어 `L = 8 µm`(최소 반경 `6.67 µm`, 3D 투과율 `99.97%`)로 제작했습니다.

</details>

<h2 id="reference">7. 참고 자료와 다음 단계</h2>

- **함께 볼 예제:** [04 · 직선 도파로와 가이드 모드]({{ '/straight-waveguide/' | relative_url }}) · [05 · 90° 도파로 굽힘과 반지름 트레이드오프]({{ '/waveguide-bend-90/' | relative_url }}) · [27 · 모드 분해와 플럭스 진단]({{ '/mode-decomposition/' | relative_url }})
- **문서와 도구:** [Meep · GDSII Import 튜토리얼](https://meep.readthedocs.io/en/latest/Python_Tutorials/GDS_Import/) · [Meep · `coupler.py` 예제](https://github.com/NanoComp/meep/blob/master/python/examples/coupler.py) · [gdsfactory 문서](https://gdsfactory.github.io/gdsfactory/) · [gdstk 저장소](https://github.com/heitzmann/gdstk) · [fdtdx 저장소](https://github.com/ymahlau/fdtdx)
- **예제 파일:** [`assets/gds/soi_sbend.gds`]({{ '/assets/gds/soi_sbend.gds' | relative_url }}) · [`code/soi_sbend_gds.py`]({{ '/code/soi_sbend_gds.py' | relative_url }}) · [`code/soi_sbend_fdtdx.py`]({{ '/code/soi_sbend_fdtdx.py' | relative_url }}) · [`notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb`]({{ '/notebooks/Track6_01_SOI_SBend_GDS_FDTDX.ipynb' | relative_url }}) · [`assets/meep/29/result.json`]({{ '/assets/meep/29/result.json' | relative_url }})
