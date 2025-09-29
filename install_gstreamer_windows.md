# Windows GStreamer 개발환경 설정 가이드

## 1. GStreamer 바이너리 설치

### 1.1 다운로드
1. https://gstreamer.freedesktop.org/download/ 접속
2. Windows 섹션에서 다음 두 파일 모두 다운로드:
   - **MSVC 64-bit runtime installer** (실행용)
   - **MSVC 64-bit development installer** (개발용)

### 1.2 설치
1. 먼저 **runtime installer** 실행
   - 설치 경로: `C:\gstreamer` (기본값 권장)
   - 설치 옵션: **Complete** 선택 (모든 플러그인 포함)

2. 다음 **development installer** 실행
   - 같은 경로에 설치
   - 설치 옵션: **Complete** 선택

### 1.3 환경변수 설정
```powershell
# PowerShell 관리자 권한으로 실행

# 시스템 환경변수 설정
[Environment]::SetEnvironmentVariable("GSTREAMER_1_0_ROOT_MSVC_X86_64", "C:\gstreamer\1.0\msvc_x86_64", "Machine")
[Environment]::SetEnvironmentVariable("GST_PLUGIN_PATH", "C:\gstreamer\1.0\msvc_x86_64\lib\gstreamer-1.0", "Machine")

# PATH에 추가
$oldPath = [Environment]::GetEnvironmentVariable("Path", "Machine")
$newPath = "$oldPath;C:\gstreamer\1.0\msvc_x86_64\bin"
[Environment]::SetEnvironmentVariable("Path", $newPath, "Machine")

# 또는 수동으로 시스템 속성 > 환경 변수에서 추가
```

### 1.4 설치 확인
```bash
# 새 명령 프롬프트 열기 (환경변수 적용)
gst-launch-1.0 --version
gst-inspect-1.0 --version
```

## 2. Python 바인딩 (PyGObject) 설치

### 방법 1: MSYS2 사용 (권장)

#### 2.1 MSYS2 설치
1. https://www.msys2.org/ 에서 다운로드
2. 기본 경로 `C:\msys64`에 설치

#### 2.2 MSYS2 패키지 설치
```bash
# MSYS2 터미널에서 실행
pacman -S mingw-w64-x86_64-gtk3 \
          mingw-w64-x86_64-python3 \
          mingw-w64-x86_64-python3-gobject \
          mingw-w64-x86_64-python3-cairo \
          mingw-w64-x86_64-gstreamer \
          mingw-w64-x86_64-gst-plugins-base \
          mingw-w64-x86_64-gst-plugins-good
```

#### 2.3 Windows Python에서 MSYS2 라이브러리 사용
```python
# Python 스크립트 상단에 추가
import sys
import os

# MSYS2 Python 라이브러리 경로 추가
msys2_path = r'C:\msys64\mingw64\lib\python3.11\site-packages'
if os.path.exists(msys2_path):
    sys.path.insert(0, msys2_path)
```

### 방법 2: 미리 빌드된 휠 사용

#### Python 버전 확인
```bash
python --version  # Python 3.9, 3.10, 3.11 등 확인
```

#### 휠 파일 다운로드 및 설치
```bash
# Python 3.11용 예시
pip install https://download.lfd.uci.edu/pythonlibs/archived/PyGObject-3.42.2-cp311-cp311-win_amd64.whl

# 또는 로컬 다운로드 후 설치
# 1. https://www.lfd.uci.edu/~gohlke/pythonlibs/ 에서 PyGObject 검색
# 2. Python 버전에 맞는 whl 다운로드
# 3. pip install PyGObject-3.42.2-cp311-cp311-win_amd64.whl
```

### 방법 3: Conda 사용
```bash
# Anaconda/Miniconda 환경
conda install -c conda-forge pygobject
conda install -c conda-forge gstreamer
conda install -c conda-forge gst-plugins-base
conda install -c conda-forge gst-plugins-good
```

## 3. 설치 검증

### 3.1 테스트 스크립트
```python
# test_gstreamer.py
import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst

# GStreamer 초기화
Gst.init(None)

# 버전 확인
version = Gst.version()
print(f"GStreamer version: {version[0]}.{version[1]}.{version[2]}")

# 사용 가능한 요소 확인
print("\n사용 가능한 주요 요소:")
elements = ['videotestsrc', 'autovideosink', 'x264enc', 'rtph264depay']
for element in elements:
    factory = Gst.ElementFactory.find(element)
    if factory:
        print(f"✓ {element}")
    else:
        print(f"✗ {element} (설치 필요)")

# 간단한 파이프라인 테스트
pipeline_str = "videotestsrc ! autovideosink"
pipeline = Gst.parse_launch(pipeline_str)
print(f"\n테스트 파이프라인 생성: {'성공' if pipeline else '실패'}")
```

### 3.2 실행
```bash
python test_gstreamer.py
```

## 4. Visual Studio Code 설정

### 4.1 settings.json
```json
{
    "python.defaultInterpreterPath": "${workspaceFolder}\\nvr_env\\Scripts\\python.exe",
    "terminal.integrated.env.windows": {
        "GSTREAMER_1_0_ROOT_MSVC_X86_64": "C:\\gstreamer\\1.0\\msvc_x86_64",
        "GST_PLUGIN_PATH": "C:\\gstreamer\\1.0\\msvc_x86_64\\lib\\gstreamer-1.0",
        "PATH": "${env:PATH};C:\\gstreamer\\1.0\\msvc_x86_64\\bin"
    }
}
```

### 4.2 launch.json (디버깅 설정)
```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "NVR GStreamer Debug",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/nvr_gstreamer.py",
            "console": "integratedTerminal",
            "env": {
                "GSTREAMER_1_0_ROOT_MSVC_X86_64": "C:\\gstreamer\\1.0\\msvc_x86_64",
                "GST_PLUGIN_PATH": "C:\\gstreamer\\1.0\\msvc_x86_64\\lib\\gstreamer-1.0"
            }
        }
    ]
}
```

## 5. 문제 해결

### DLL 로드 오류
```python
# nvr_gstreamer.py 상단에 추가
import os
os.add_dll_directory(r'C:\gstreamer\1.0\msvc_x86_64\bin')
```

### gi 모듈 import 오류
```bash
# 가상환경 재생성
deactivate
python -m venv nvr_env_gst --system-site-packages
nvr_env_gst\Scripts\activate
pip install PyQt5 opencv-python psutil numpy
```

### 권한 오류
- Visual Studio Code를 관리자 권한으로 실행
- Windows Defender 예외 추가

## 6. 테스트 RTSP 스트림

### VLC 미디어 서버로 테스트 스트림 생성
1. VLC 실행
2. 미디어 > 스트림
3. 파일 추가 > 비디오 파일 선택
4. 스트림 > 다음
5. 새 대상: RTP/RTSP > 추가
6. 포트: 8554, 경로: /test
7. 스트림 시작

테스트 URL: `rtsp://localhost:8554/test`

## 7. 최종 확인

```bash
# 가상환경 활성화
nvr_env\Scripts\activate

# GStreamer 버전 실행
python nvr_gstreamer.py

# 설정에서 RTSP URL 입력
# rtsp://localhost:8554/test (테스트용)
# rtsp://실제카메라IP:554/stream (실제 카메라)
```

이제 Windows에서도 GStreamer 버전을 디버깅할 수 있습니다!