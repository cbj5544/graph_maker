# Graph Maker Beta 0.1.0

Graph Maker는 논문 및 발표 자료에 사용할 그래프를 제작하고, PowerPoint에서 편집 가능한 SVG 형식으로 내보내기 위한 Windows 프로그램입니다.

## 어떤 파일을 사용해야 하나요?

- 프로그램만 사용하려는 경우: `Graph Maker Beta 0.1.0 Portable.zip`의 압축을 푼 뒤 `Graph Maker Beta 0.1.0.exe`를 실행합니다. Python 설치가 필요하지 않습니다.
- 일반 사용자에게는 `Graph Maker Beta 0.1.0 Setup.exe` 배포를 권장합니다. 처음 실행하면 설치되고, 새 버전 Setup은 기존 설치본 위에 업데이트됩니다. 제거는 Windows의 설치된 앱 또는 시작 메뉴의 제거 바로가기에서 수행합니다.
- 소스 코드를 수정하거나 새 EXE를 만들려는 경우: 이 저장소를 내려받고 아래의 개발환경 구축 절차를 따릅니다.

## 개발환경 구축

### 1. Python 3.11 이상 설치

[Python 공식 다운로드 페이지](https://www.python.org/downloads/)에서 Python 3.11 이상의 64비트 버전을 설치합니다.

Windows 설치 화면에서 가능하면 **Add python.exe to PATH** 옵션을 활성화합니다.

### 2. 프로젝트 폴더 준비

GitHub에서 저장소를 Clone하거나 프로젝트 폴더 전체를 복사합니다.

다른 컴퓨터에서 기존 `.venv` 폴더를 그대로 복사해 사용하는 것은 권장하지 않습니다. `.venv`가 포함되어 있다면 삭제하고 다음 단계에서 새로 생성합니다.

### 3. `setup.bat` 실행

프로젝트 폴더의 `setup.bat`을 더블클릭합니다.

이 파일은 다음 작업을 자동으로 수행합니다.

1. 설치된 Python 3.11 이상을 검색합니다.
2. 프로젝트 내부에 `.venv` 가상환경을 생성합니다.
3. `requirements.txt`에 지정된 필수 패키지를 설치합니다.

패키지를 내려받아야 하므로 최초 설정 시 인터넷 연결이 필요합니다. 화면에 `Graph Maker setup is complete.`가 표시되면 설정이 완료된 것입니다.

### 4. Graph Maker 실행

`run_graph_maker.bat`을 더블클릭합니다.

기존 `.cbj` 프로젝트 파일이 Graph Maker에 연결되어 있다면 `.cbj` 파일을 더블클릭해서 바로 열 수도 있습니다.

## 코드 수정 및 테스트

프로그램의 주 소스 파일은 `Graph_maker.py`입니다. 원하는 Python 편집기나 IDE에서 이 파일을 수정할 수 있습니다.

수정 후 `run_graph_maker.bat`을 실행하여 동작을 확인합니다. 최소한 다음 기능을 점검하는 것을 권장합니다.

1. 프로그램 시작 및 종료
2. Excel 또는 CSV 데이터 불러오기
3. `.cbj` 프로젝트 저장 및 다시 열기
4. SVG, PNG, PDF 등의 그래프 내보내기
5. 한글과 공백이 포함된 경로에서 파일 열기 및 저장

## 포터블 EXE 만들기

개발환경 구축과 테스트를 마친 뒤 `build_portable.bat`을 실행합니다.

빌드 도구인 PyInstaller가 자동으로 설치되고 다음 위치에 포터블 프로그램이 생성됩니다.

```text
dist\Graph Maker Beta 0.1.0\Graph Maker Beta 0.1.0.exe
```

`Graph Maker Beta 0.1.0.exe` 옆의 `_internal` 폴더도 실행에 필요합니다. EXE만 따로 이동하지 말고 `Graph Maker Beta 0.1.0` 폴더 전체를 배포해야 합니다.

다른 사람에게 전달할 때는 `dist\Graph Maker Beta 0.1.0` 폴더 전체를 ZIP으로 압축하는 것을 권장합니다. 사용자는 압축을 완전히 푼 뒤 `Graph Maker Beta 0.1.0.exe`를 실행하면 됩니다.

## 설치/제거가 가능한 Setup 만들기

Inno Setup 6가 설치된 환경에서 `build_installer.bat`을 실행합니다. 결과 파일은 다음 위치에 생성됩니다.

```text
dist\Graph Maker Beta 0.1.0 Setup.exe
```

설치되지 않은 PC에서 Setup을 실행하면 사용자 계정에 설치합니다. 기존 버전이 설치된 PC에서 새 버전 Setup을 실행하면 같은 설치 경로에 업데이트하며, 같은 버전에서는 재설치됩니다. 제거는 Windows의 설치된 앱 또는 시작 메뉴의 제거 바로가기에서 수행합니다.

## 주요 파일과 폴더

```text
graph_maker/
├─ Graph_maker.py          # 프로그램 소스 코드
├─ setup.bat               # 개발 및 실행 환경 최초 구성
├─ run_graph_maker.bat     # Python 소스 버전 실행
├─ build_portable.bat      # 포터블 EXE 빌드
├─ requirements.txt        # 실행에 필요한 Python 패키지
├─ assets/                 # 프로그램 아이콘 원본
├─ .gitignore              # GitHub 업로드 제외 항목
├─ .venv/                  # 현재 컴퓨터의 가상환경(자동 생성, Git 제외)
├─ build/                  # 임시 빌드 파일(자동 생성, Git 제외)
└─ dist/                   # 완성된 배포 파일(자동 생성, Git 제외)
```

## GitHub에 변경사항 저장

저장소를 `git clone`으로 내려받고 GitHub 접근 권한이 있는 경우 `git_upload.bat`을 더블클릭하면 변경사항 확인, 커밋, `origin/main` 동기화, 업로드를 순서대로 진행합니다.

명령줄에서 직접 저장하려면 다음 명령을 사용합니다.

```powershell
git add .
git commit -m "변경 내용 설명"
git push
```

`.venv`, `build`, `dist`, `__pycache__` 등 다시 생성할 수 있거나 용량이 큰 파일은 `.gitignore`에 의해 GitHub에 업로드되지 않습니다.

## 문제가 발생했을 때

- Python을 찾을 수 없다는 메시지가 나타나면 Python 3.11 이상이 설치되었는지 확인하고 `setup.bat`을 다시 실행합니다.
- 필수 패키지 설치에 실패하면 인터넷 연결을 확인한 뒤 `setup.bat`을 다시 실행합니다.
- `run_graph_maker.bat` 실행 시 환경이 없다는 메시지가 나타나면 먼저 `setup.bat`을 실행합니다.
- EXE가 실행되지 않으면 `Graph Maker Beta 0.1.0.exe`와 `_internal` 폴더가 같은 `Graph Maker Beta 0.1.0` 폴더 안에 있는지 확인합니다.
