# NVR System for Raspberry Pi

Python 기반 RTSP 카메라 NVR(Network Video Recorder) 시스템으로, 라즈베리파이에서 최적화된 성능을 제공합니다.

## 특징

- **동적 카메라 설정**: 1~4개 RTSP 카메라 동시 지원
- **두 가지 구현 방식**:
  - OpenCV + PyQt5 (범용)
  - GStreamer + PyQt5 (권장, 하드웨어 가속 지원)
- **실시간 시스템 모니터링**: CPU, 메모리, 온도, 디스크, 네트워크 상태
- **비디오 녹화**: 세그먼트 단위 저장, 다양한 포맷 지원
- **고급 기능**: 모션 감지, 재연결, 버퍼 관리

## 시스템 요구사항

### 하드웨어
- Raspberry Pi 3B+ 이상 권장
- 최소 2GB RAM
- 충분한 저장공간 (녹화용)
- 안정적인 네트워크 연결

### 소프트웨어
- Python 3.7+
- PyQt5
- OpenCV (opencv-python)
- GStreamer 1.0+ (선택사항, 권장)

## 설치 방법

### 1. 기본 패키지 설치

```bash
# 시스템 업데이트
sudo apt-get update
sudo apt-get upgrade

# Python 및 PyQt5 설치
sudo apt-get install python3 python3-pip python3-pyqt5

# Python 패키지 설치
pip3 install -r requirements.txt
```

### 2. OpenCV 버전 설치

```bash
# OpenCV 설치
pip3 install opencv-python
```

### 3. GStreamer 버전 설치 (권장)

```bash
# GStreamer 및 플러그인 설치
sudo apt-get install gstreamer1.0-tools \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav \
    python3-gi python3-gi-cairo gir1.2-gtk-3.0

# 라즈베리파이 하드웨어 가속 (OMX)
sudo apt-get install gstreamer1.0-omx-rpi \
    gstreamer1.0-omx-rpi-config
```

## 사용 방법

### OpenCV 버전 실행

```bash
python3 nvr_opencv.py
```

### GStreamer 버전 실행 (권장)

```bash
python3 nvr_gstreamer.py
```

## 설정 항목

### 카메라 설정
- **RTSP URL**: `rtsp://username:password@ip:port/stream`
- **카메라 이름**: 식별용 이름
- **활성화/비활성화**: 카메라 사용 여부
- **녹화**: 자동 녹화 여부

### 녹화 설정
- **저장 경로**: 비디오 파일 저장 위치
- **세그먼트 길이**: 파일 분할 시간 (분)
- **녹화 포맷**: mp4, avi, mkv
- **코덱**: h264, h265, mjpeg
- **비트레이트**: 영상 품질 설정

### 고급 설정
- **FPS 제한**: 프레임 레이트 제한
- **버퍼 크기**: 네트워크 버퍼 설정
- **재연결 설정**: 연결 실패 시 재시도
- **모션 감지**: 움직임 감지 기능

## 성능 비교

| 항목 | OpenCV | GStreamer |
|------|--------|-----------|
| CPU 사용률 | 높음 (40-60%) | 낮음 (20-30%) |
| 지연시간 | 중간 (200-300ms) | 낮음 (100-150ms) |
| 하드웨어 가속 | ❌ | ✅ (OMX) |
| 안정성 | 좋음 | 매우 좋음 |
| 설정 난이도 | 쉬움 | 중간 |

## 시스템 모니터링

상태바에 실시간으로 표시되는 정보:
- **CPU**: 사용률 (%)
- **MEM**: 메모리 사용률 및 용량
- **TEMP**: CPU 온도
- **DISK**: 디스크 사용률 및 용량
- **NET**: 네트워크 업/다운로드 속도
- **I/O**: 디스크 읽기/쓰기 속도

## 문제 해결

### RTSP 연결 실패
1. RTSP URL 확인 (username, password, IP, port)
2. 네트워크 연결 상태 확인
3. 카메라 RTSP 서비스 활성화 확인
4. 방화벽 설정 확인

### 높은 CPU 사용률
1. GStreamer 버전 사용 (하드웨어 가속)
2. 해상도 낮추기
3. FPS 제한 설정
4. 카메라 수 줄이기

### 녹화 파일 문제
1. 저장 경로 권한 확인
2. 디스크 공간 확인
3. 코덱 호환성 확인

## 권장 설정

### 라즈베리파이 4 (4GB)
- 카메라: 최대 4개 (1080p)
- 코덱: h264
- 비트레이트: 2000 kbps
- FPS: 25
- 구현: GStreamer (하드웨어 가속)

### 라즈베리파이 3B+
- 카메라: 최대 2개 (720p)
- 코덱: h264
- 비트레이트: 1500 kbps
- FPS: 20
- 구현: GStreamer (하드웨어 가속)

## 추가 기능 제안

1. **클라우드 백업**: AWS S3, Google Drive 연동
2. **웹 인터페이스**: 원격 모니터링 지원
3. **AI 기능**: 객체 인식, 얼굴 인식
4. **알림 시스템**: 이메일, 푸시 알림
5. **스케줄링**: 시간대별 녹화 설정
6. **ONVIF 지원**: 표준 프로토콜 지원

## 라이선스

MIT License

## 지원

문제가 있거나 기능 제안이 있으시면 이슈를 등록해주세요.