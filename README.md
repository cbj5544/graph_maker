# Graph Maker Beta 0.1.0

Graph Maker는 논문 및 발표 자료에 사용할 그래프를 제작하고, PowerPoint에서 편집 가능한 SVG 형식으로 내보내는 Python 프로그램입니다.

## 현재 상태와 웹 전환

이 저장소는 웹 전환을 준비하기 위해 EXE 제작 및 Windows 설치 배포 구성을 제거한 상태입니다. 현재 화면은 PySide6 기반 데스크톱 UI이며, 아직 브라우저에서 실행하거나 웹으로 배포할 수 있는 앱은 아닙니다.

웹 전환에서는 다음 작업이 필요합니다.

1. 데이터 처리, 그래프 설정, Matplotlib 렌더링 및 내보내기 로직을 Qt UI에서 분리합니다.
2. 파일 열기·저장 대화상자를 브라우저 업로드·다운로드 흐름으로 바꿉니다.
3. Qt 위젯과 이벤트를 웹 화면 및 요청 처리로 옮깁니다.
4. 로컬 경로와 QSettings에 의존하는 최근 프로젝트·설정 저장을 웹 환경에 맞게 변경합니다.
5. 사용자별 프로젝트와 그래프 상태를 분리하고 웹 배포 환경을 구성합니다.

기존 그래프 기능을 확인할 수 있도록 Python 소스 실행 환경은 유지합니다. `setup.bat`은 Python 가상환경과 의존성을 준비하는 파일입니다.

## 로컬 개발환경 구축

Python 3.11 이상의 64비트 버전을 설치하고 프로젝트 폴더에서 `setup.bat`을 실행합니다. 이 파일은 `.venv` 가상환경을 생성하고 `requirements.txt`의 패키지를 설치합니다. 최초 설정에는 인터넷 연결이 필요합니다.

다른 컴퓨터의 `.venv`를 복사해서 사용하지 말고 해당 컴퓨터에서 새로 생성합니다.

설정이 끝나면 `run_graph_maker.bat`으로 실행합니다. 명령줄에서 직접 실행할 수도 있습니다.

```powershell
.\.venv\Scripts\python.exe .\Graph_maker.py
```

기존 `.cbj` 프로젝트를 바로 열려면 파일 경로를 인수로 전달합니다.

```powershell
.\run_graph_maker.bat "C:\data\my-project.cbj"
```

## 파일 드래그앤드롭

새 프로젝트 편집 화면에 파일을 한 개씩 놓아서 불러올 수 있습니다.

- `.xlsx` 또는 `.xls`: 현재 프로젝트의 Excel 데이터 원본을 불러옵니다. 시트와 X/Y 열을 선택하고 Plot으로 그래프를 그립니다.
- `.cbj`: 저장된 프로젝트를 엽니다. 현재 작업에 저장하지 않은 변경사항이 있으면 저장 여부를 먼저 확인합니다.

설정 패널과 그래프 영역 모두에서 사용할 수 있습니다. 여러 파일, 폴더, 웹 링크와 지원하지 않는 확장자는 불러오지 않습니다. 기존 목록 내부의 순서 변경도 유지됩니다.

기존 가상환경에서는 `setup.bat`을 다시 실행하면 `.xls` 읽기에 필요한 `xlrd`도 설치됩니다.

여러 그래프가 서로 다른 X 값을 사용하면 Data의 `Add X data`로 X 열 선택칸을 추가합니다. X 데이터가 하나일 때 Type은 `Y1`(왼쪽 Y축), `Y2`(오른쪽 Y축)입니다. X를 추가하면 `Y1.1`/`Y2.1`은 첫 번째 X 열, `Y1.2`/`Y2.2`는 두 번째 X 열을 사용합니다. 각 Y 열과 지정한 X 열을 같은 행끼리 짝지어 공통 X축에 표시하며, X 열 선택과 Type은 프로젝트에 저장됩니다.

## 코드 수정 후 확인

### Excel 없이 Elements로 그래프 만들기

새 프로젝트에서 Excel 파일과 Y 데이터를 선택하지 않아도 그래프를 만들 수 있습니다.

1. `Elements`에서 원하는 항목을 추가합니다.
   - `Line-Equation`: `y = x^2 + 1`, `sin(x)` 등의 함수와 X min/max를 입력합니다.
   - `Line-Coordinate`: 시작점과 끝점의 X/Y 좌표를 입력합니다.
   - `Points`: `Point coordinate`에서 X/Y 좌표를 입력합니다. 선택한 Y 데이터가 없으면 새 Point는 좌표 입력 방식으로 추가됩니다.
   - `Region-Coordinate` / `Region-Equation`: 좌표 또는 함수로 영역을 지정합니다.
2. `Plot`을 누릅니다. 축 범위는 입력한 함수와 좌표에 맞춰 자동 설정됩니다. `Axis`에 Min/Max를 입력하면 그 값을 우선 적용합니다.
3. `.cbj` 저장과 그래프 내보내기를 기존과 동일하게 사용할 수 있습니다.

Elements의 `Line-Equation`과 `Line-Coordinate`는 `Add legend`를 체크하고 Plot을 누르면 데이터 시리즈와 같은 범례에 추가됩니다. `Legend name`에 이름을 입력할 수 있으며, 비워 두면 함수식 또는 시작·끝 좌표를 사용합니다. 범례의 선 색상·굵기·점선 스타일은 해당 선 설정을 따르고, 위치·글꼴·열 배치·전체 On/Off는 `Legend` 설정을 따릅니다. Show가 Off인 선은 범례에도 표시되지 않습니다. 이 설정은 `.cbj`에 함께 저장됩니다.

함수의 X min/max가 비어 있으면 Axis의 X 범위, 함께 입력한 좌표의 X 범위를 차례로 사용하며, 둘 다 없으면 일반 X축은 0~1, 로그 X축은 1~10을 사용합니다. `Curve resolution`은 계산점 개수이며, 일반 X축에서는 선형 간격, 로그 X축에서는 로그 간격으로 배치됩니다. `Line-Equation`과 `Region-Equation` 모두 적용됩니다. 데이터에 연결하는 `Point from data`와 `Region-Data`는 해당 Y 데이터를 선택해야 합니다. Excel을 불러온 뒤 Y 데이터를 모두 해제해도 Elements만 그릴 수 있습니다.

Axis 설정의 `X log scale`, `Y1 log scale`, `Y2 log scale`에서 각 축의 로그 스케일을 On/Off로 선택할 수 있습니다. 기본값은 Off이며, On은 밑이 10인 로그 축을 사용합니다. 설정을 바꾼 뒤 Plot을 눌러 적용하며, `.cbj` 프로젝트에 함께 저장됩니다. Y2 설정은 Y2 데이터를 사용할 때, X 설정은 숫자형 X축에서 활성화됩니다.

로그 축은 양수만 표시합니다. 직접 입력하는 Min/Max와 원점도 양수여야 하며, 로그 축의 눈금 간격은 자동으로 설정됩니다. 해당 축에 표시할 양수 데이터가 없으면 오류 메시지를 표시합니다.

주눈금과 보조눈금의 두께는 X·Y1·Y2 모두 Axis의 `Line width`를 따릅니다. Tick의 Default/Custom 모드와 관계없이 적용되며, 기존 프로젝트에 저장된 별도 Tick 두께보다 Axis 두께를 우선합니다.

축 범위에는 `1e3` 또는 `10^3`처럼 입력할 수 있습니다. 둘 다 1000을 의미합니다. 표준 과학적 표기인 `10e3`은 10000이므로, 10³~10⁸ 범위에는 Min `10^3`, Max `10^8`을 입력합니다. X, Y1, Y2에 동일하게 적용됩니다.

로그 스케일이 On이면 해당 축의 Step 입력칸이 `X/Y1/Y2 tick values`로 바뀝니다. `10, 20, 30, 40`처럼 쉼표로 구분한 양수를 입력하면 실제 값 위치에 주눈금과 숫자를 표시합니다. 축 간격은 로그 스케일을 유지하며, 범위 밖의 눈금은 표시되지 않습니다. 빈칸은 자동 로그 눈금을 사용합니다. 로그 On/Off 전환 시 일반 Step과 로그 눈금 목록을 각각 보존하고 프로젝트에도 저장합니다.

Design의 `Axis-data space`는 축 선과 바깥쪽 눈금 끝에서 눈금 숫자까지의 간격이며, `Data-label space`는 눈금 숫자에서 축 제목까지의 간격입니다. X, Y1, Y2별로 cm 단위로 설정하고 Plot을 눌러 적용합니다. 실제 텍스트 경계를 측정해 간격을 맞추며, 글자가 차지하는 공간은 별도로 캔버스 크기에 포함됩니다. PNG/PDF와 PowerPoint용 SVG에도 해당 간격이 반영됩니다.

여러 데이터 열이 서로 다른 행을 사용하는 표에서는 각 열별로 X·Y 값이 모두 유효한 행만 불러옵니다. 빈 셀 때문에 Line이 끊기지 않으며, 두 행에만 값이 있는 Fitting 열도 두 점을 연결해 표시합니다. 데이터의 행 순서와 X·Y 쌍은 유지됩니다.

주 소스 파일은 `Graph_maker.py`입니다. 수정 후 소스로 실행하여 다음 기능을 확인합니다.

- 프로그램 시작 및 종료
- Excel 또는 CSV 데이터 불러오기
- `.cbj` 프로젝트 저장 및 다시 열기
- SVG, PNG, PDF 등의 그래프 내보내기
- 한글과 공백이 포함된 경로에서 파일 열기 및 저장

## 주요 파일과 폴더

```text
graph_maker/
├─ Graph_maker.py          # 그래프 기능 및 기존 데스크톱 UI
├─ requirements.txt       # 현재 소스 실행에 필요한 Python 패키지
├─ setup.bat              # 로컬 Python 개발환경 구성
├─ run_graph_maker.bat    # Python 소스 실행
├─ git_upload.bat         # GitHub 변경사항 업로드 도우미
├─ git_download.bat       # GitHub main으로 로컬 파일 동기화
├─ assets/
│  └─ GraphMaker.png       # 향후 UI에 재사용할 수 있는 이미지 원본
├─ .gitignore
└─ .venv/                 # 로컬 가상환경 (Git 제외)
```

## GitHub에 변경사항 저장

`git_upload.bat`은 변경사항 확인, 커밋, `origin/main` 동기화와 업로드를 진행합니다. 직접 저장하려면 다음 명령을 사용합니다.

```powershell
git add .
git commit -m "변경 내용 설명"
git push
```

`git_download.bat`은 로컬 수정사항과 로컬 커밋을 백업한 뒤 추적 파일을 GitHub의 `main` 상태로 교체합니다. 작업 중인 변경사항이 있는 경우 이 동작을 확인한 뒤 사용합니다.

가상환경, 캐시, 로그 및 프로젝트 루트의 사용자 데이터·그래프 출력은 `.gitignore`에 의해 업로드에서 제외됩니다. `build/`와 `dist/`는 일반적인 생성 산출물 제외 규칙으로 유지합니다.

## 문제 해결

- Python을 찾지 못하면 Python 3.11 이상 설치 여부와 PATH를 확인하고 `setup.bat`을 다시 실행합니다.
- 패키지 설치에 실패하면 인터넷 연결과 오류 메시지를 확인합니다.
- 실행 환경이 없다는 메시지가 나타나면 먼저 `setup.bat`을 실행합니다.

### Editable PowerPoint export

The default Export format is PPTX. It creates one slide at the graph canvas size with editable vector shapes and centered text boxes, using the original point sizes without SVG compensation. No Ungroup is needed. Raster images and gradients remain images; math expressions are vector outlines. Native PowerPoint hatch fills may differ from Matplotlib patterns. PowerPoint slide dimensions must be 2.54–142.24 cm per side. Install the updated requirements (including python-pptx) when updating an existing environment.

### Total size or plot size

New projects default to Fixed total size (15 × 10 cm). Set Total width/height, then click Plot: axis text is measured and the plot area fits inside that exact body canvas, excluding the legend. Font sizes and line widths stay unchanged. Outer margins remain configurable; Advanced size settings reveals axis spacing. Fixed plot size retains the former behavior of enlarging the canvas around a fixed plot rectangle. Projects saved before this feature open in Fixed plot size. If text or legends cannot fit, increase total size or adjust fonts, spacing or legend columns.

Total Canvas Size (excluding legend) reports the graph body size. Legend overflow adds space around the body without shrinking it or changing legend columns. The resulting export/slide can be larger than the displayed body size. PPTX legends are separate Legend groups for easy repositioning.
