# GStreamer Test Application

RTSP 카메라 스트리밍과 GStreamer의 다양한 설정을 테스트할 수 있는 PyQt5 GUI 애플리케이션입니다.

## 개발 환경 구성

### Windows 개발 환경

1. **Python 설치** (3.8 이상)
   - https://www.python.org/downloads/

2. **GStreamer 설치**
   - https://gstreamer.freedesktop.org/download/ 에서 Windows용 설치
   - MSVC 64-bit runtime installer와 development installer 모두 설치
   - 설치 시 "Complete" 옵션 선택
   - 환경 변수 설정:
     ```
     GSTREAMER_1_0_ROOT_MSVC_X86_64=C:\gstreamer\1.0\msvc_x86_64
     PATH에 %GSTREAMER_1_0_ROOT_MSVC_X86_64%\bin 추가
     ```

3. **Python 패키지 설치**
   ```bash
   pip install PyQt5
   pip install PyGObject
   ```

   PyGObject 설치 오류 시:
   ```bash
   # MSYS2 설치 후
   pacman -S mingw-w64-x86_64-gtk3 mingw-w64-x86_64-python3-gobject
   ```

### Raspberry Pi (Linux) 환경

1. **시스템 업데이트**
   ```bash
   sudo apt update
   sudo apt upgrade
   ```

2. **GStreamer 설치**
   ```bash
   sudo apt install -y gstreamer1.0-tools gstreamer1.0-plugins-base \
       gstreamer1.0-plugins-good gstreamer1.0-plugins-bad \
       gstreamer1.0-plugins-ugly gstreamer1.0-libav \
       libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
       python3-gi python3-gi-cairo gir1.2-gstreamer-1.0
   ```

3. **PyQt5 설치**
   ```bash
   sudo apt install python3-pyqt5
   # 또는
   pip3 install PyQt5
   ```

4. **하드웨어 가속 (Raspberry Pi)**
   ```bash
   # OMX 하드웨어 인코더 사용을 위한 설정
   sudo apt install gstreamer1.0-omx-rpi \
       gstreamer1.0-omx-rpi-config
   ```

## 실행 방법

```bash
python gstreamer_test.py
```

## 기능

### 1. 비디오 소스
- **videotestsrc**: 테스트 패턴 생성
- **filesrc**: 비디오 파일 재생
- **rtspsrc**: RTSP 스트림 수신
- **v4l2src**: Linux 웹캠
- **ksvideosrc**: Windows 웹캠
- **avfvideosrc**: macOS 웹캠

### 2. 비디오 처리
- 해상도 및 프레임레이트 설정
- 비디오 형식 변환
- 이미지 플립 (수평/수직)
- 색상 조정 (밝기, 대비, 채도)
- 디인터레이싱

### 3. 인코딩
- H.264, H.265, VP8, VP9 등 다양한 코덱
- 비트레이트 및 품질 설정
- 키프레임 간격 조정
- 인코딩 프리셋 선택

### 4. 네트워크
- UDP, TCP, RTMP 스트리밍
- 멀티캐스트 지원
- QoS 설정

### 5. 출력
- 화면 출력
- 파일 저장
- 텍스트 오버레이
- 타임스탬프 표시

## 사용 예시

### RTSP 카메라 스트리밍
1. Source 탭에서 "rtspsrc" 선택
2. RTSP URL 입력 (예: rtsp://192.168.1.100:554/stream)
3. Start Stream 클릭

### 테스트 패턴 생성
1. Source 탭에서 "videotestsrc" 선택
2. 원하는 테스트 패턴 선택
3. Video Processing 탭에서 해상도 설정
4. Start Stream 클릭

### 파일 저장
1. 원하는 소스 설정
2. Sink 탭에서 "filesink" 선택
3. 출력 파일명 입력
4. Encoding 탭에서 코덱 및 품질 설정
5. Start Stream 클릭

## 문제 해결

### Windows에서 GStreamer 모듈을 찾을 수 없을 때
- GStreamer 설치 확인
- 환경 변수 PATH 확인
- Python 비트(32/64bit)와 GStreamer 비트 일치 확인

### Raspberry Pi에서 하드웨어 가속이 안 될 때
- GPU 메모리 할당 확인: `sudo raspi-config` > Advanced Options > Memory Split
- OMX 플러그인 설치 확인: `gst-inspect-1.0 | grep omx`

### RTSP 스트림이 연결되지 않을 때
- 네트워크 연결 확인
- 방화벽 설정 확인
- RTSP URL 및 포트 확인
- Protocol을 TCP로 변경 시도