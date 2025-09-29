# GStreamer 옵션 상세 설명

## 1. 소스 (Source) 옵션

### 1.1 비디오 소스 타입

#### videotestsrc
테스트 패턴을 생성하는 소스입니다. 실제 카메라 없이 GStreamer 파이프라인을 테스트할 때 유용합니다.

**주요 속성:**
- `pattern`: 테스트 패턴 종류
  - `smpte` (0): SMPTE 100% 컬러 바
  - `snow` (1): 랜덤 노이즈
  - `black` (2): 검정 화면
  - `white` (3): 흰색 화면
  - `red` (4): 빨간색 화면
  - `green` (5): 녹색 화면
  - `blue` (6): 파란색 화면
  - `checkers-1` (7): 체커보드 패턴 (1픽셀)
  - `checkers-2` (8): 체커보드 패턴 (2픽셀)
  - `checkers-4` (9): 체커보드 패턴 (4픽셀)
  - `checkers-8` (10): 체커보드 패턴 (8픽셀)
  - `circular` (11): 원형 패턴
  - `blink` (12): 검정/흰색 깜빡임

#### rtspsrc
RTSP (Real Time Streaming Protocol) 스트림을 수신하는 소스입니다. IP 카메라나 스트리밍 서버에서 비디오를 받을 때 사용합니다.

**주요 속성:**
- `location`: RTSP URL (예: rtsp://192.168.1.100:554/stream)
- `latency`: 버퍼링 지연 시간 (밀리초, 기본값: 200)
  - 낮은 값: 낮은 지연시간, 버퍼링 증가 가능
  - 높은 값: 안정적인 재생, 높은 지연시간
- `protocols`: 전송 프로토콜
  - `tcp`: TCP 전송 (안정적, 방화벽 친화적)
  - `udp`: UDP 전송 (낮은 지연시간)
  - `udp-mcast`: UDP 멀티캐스트
  - `http`: HTTP 터널링
- `buffer-mode`: 버퍼링 모드
  - `none` (0): 버퍼링 없음
  - `slave` (1): 슬레이브 모드
  - `buffer` (2): 버퍼 모드
  - `auto` (3): 자동 모드
  - `synced` (4): 동기화 모드

#### filesrc
파일에서 비디오를 읽는 소스입니다. 녹화된 비디오 파일을 재생할 때 사용합니다.

**주요 속성:**
- `location`: 파일 경로
- `blocksize`: 읽기 블록 크기 (바이트)

#### v4l2src (Linux)
Video4Linux2 디바이스 (웹캠, 캡처 카드)를 사용하는 소스입니다.

**주요 속성:**
- `device`: 디바이스 경로 (예: /dev/video0)
- `brightness`: 밝기 (-100000 ~ 100000)
- `contrast`: 대비 (-100000 ~ 100000)
- `saturation`: 채도 (-100000 ~ 100000)
- `hue`: 색조 (-100000 ~ 100000)

#### ksvideosrc (Windows)
Windows의 DirectShow 디바이스를 사용하는 소스입니다.

**주요 속성:**
- `device-index`: 디바이스 인덱스 (0부터 시작)
- `device-name`: 디바이스 이름

#### avfvideosrc (macOS)
macOS의 AVFoundation 프레임워크를 사용하는 소스입니다.

**주요 속성:**
- `device-index`: 디바이스 인덱스
- `capture-screen`: 화면 캡처 활성화

## 2. 비디오 처리 옵션

### 2.1 비디오 캡스 (Capabilities)

#### 해상도
- `width`: 비디오 너비 (픽셀)
  - 일반적인 값: 640, 1280, 1920, 3840
- `height`: 비디오 높이 (픽셀)
  - 일반적인 값: 480, 720, 1080, 2160

#### 프레임레이트
- `framerate`: 초당 프레임 수
  - 일반적인 값: 15, 24, 25, 30, 60, 120

#### 비디오 포맷
- `format`: 픽셀 포맷
  - `I420`: YUV 4:2:0 플레이너 (가장 일반적)
  - `NV12`: YUV 4:2:0 세미플레이너
  - `RGB`: RGB 24비트
  - `BGR`: BGR 24비트
  - `RGBA`: RGB + 알파 32비트
  - `BGRA`: BGR + 알파 32비트
  - `YUY2`: YUV 4:2:2 팩드
  - `UYVY`: YUV 4:2:2 팩드 (다른 순서)

### 2.2 비디오 효과

#### videoflip
이미지를 뒤집거나 회전시키는 엘리먼트입니다.

**속성:**
- `method`: 변환 방법
  - `0` (none): 변환 없음
  - `1` (clockwise): 90도 시계방향 회전
  - `2` (rotate-180): 180도 회전
  - `3` (counterclockwise): 90도 반시계방향 회전
  - `4` (horizontal-flip): 수평 뒤집기
  - `5` (vertical-flip): 수직 뒤집기
  - `6` (upper-left-diagonal): 대각선 뒤집기
  - `7` (upper-right-diagonal): 대각선 뒤집기

#### videobalance
색상 균형을 조정하는 엘리먼트입니다.

**속성:**
- `brightness`: 밝기 (-1.0 ~ 1.0, 기본값: 0.0)
- `contrast`: 대비 (0.0 ~ 2.0, 기본값: 1.0)
- `saturation`: 채도 (0.0 ~ 2.0, 기본값: 1.0)
- `hue`: 색조 (-1.0 ~ 1.0, 기본값: 0.0)

#### videoscale
비디오 크기를 조정하는 엘리먼트입니다.

**속성:**
- `method`: 스케일링 알고리즘
  - `0` (nearest): 최근접 이웃 (빠름, 품질 낮음)
  - `1` (bilinear): 이중선형 보간 (균형적)
  - `2` (bicubic): 이중삼차 보간 (고품질)
  - `3` (lanczos): Lanczos 필터 (최고품질, 느림)

#### deinterlace
인터레이스된 비디오를 프로그레시브로 변환합니다.

**속성:**
- `method`: 디인터레이싱 방법
  - `0` (tomsmocomp): 모션 보상
  - `1` (greedyh): Greedy 고품질
  - `2` (greedyl): Greedy 저품질
  - `3` (vfir): 수직 FIR 필터
  - `4` (linear): 선형 보간
  - `5` (linearblend): 선형 블렌딩
  - `6` (scalerbob): 스케일러 bob

### 2.3 오버레이

#### textoverlay
텍스트를 비디오에 오버레이합니다.

**속성:**
- `text`: 표시할 텍스트
- `valignment`: 수직 정렬
  - `baseline`, `bottom`, `top`, `center`
- `halignment`: 수평 정렬
  - `left`, `center`, `right`
- `font-desc`: 폰트 설명 (예: "Sans Bold 12")
- `color`: 텍스트 색상 (0xAARRGGBB)
- `shaded-background`: 배경 그림자

#### timeoverlay
타임스탬프를 비디오에 오버레이합니다.

**속성:**
- `time-mode`: 시간 표시 모드
  - `0` (buffer-time): 버퍼 타임스탬프
  - `1` (stream-time): 스트림 시간
  - `2` (running-time): 실행 시간
  - `3` (time-code): 타임코드

## 3. 인코딩 옵션

### 3.1 비디오 인코더

#### x264enc (H.264)
가장 널리 사용되는 H.264 인코더입니다.

**주요 속성:**
- `bitrate`: 비트레이트 (kbit/s)
- `key-int-max`: 최대 키프레임 간격
- `speed-preset`: 인코딩 속도 프리셋
  - `ultrafast`: 매우 빠름 (낮은 품질)
  - `superfast`: 아주 빠름
  - `veryfast`: 매우 빠름
  - `faster`: 더 빠름
  - `fast`: 빠름
  - `medium`: 중간 (기본값)
  - `slow`: 느림
  - `slower`: 더 느림
  - `veryslow`: 매우 느림 (높은 품질)
- `tune`: 튜닝 옵션
  - `film`: 영화 (고품질)
  - `animation`: 애니메이션
  - `grain`: 그레인 보존
  - `stillimage`: 정지 이미지
  - `psnr`: PSNR 최적화
  - `ssim`: SSIM 최적화
  - `fastdecode`: 빠른 디코딩
  - `zerolatency`: 제로 레이턴시
- `pass`: 패스 모드
  - `cbr`: 고정 비트레이트
  - `quant`: 고정 양자화
  - `qual`: 고정 품질
  - `pass1`: 2패스 인코딩 첫 번째
  - `pass2`: 2패스 인코딩 두 번째
- `quantizer`: 양자화 파라미터 (0-51, 낮을수록 고품질)
- `threads`: 인코딩 스레드 수
- `sliced-threads`: 슬라이스 스레드 활성화
- `b-adapt`: B프레임 적응
- `b-frames`: B프레임 수
- `cabac`: CABAC 엔트로피 코딩
- `ref`: 참조 프레임 수

#### x265enc (H.265/HEVC)
H.265/HEVC 인코더입니다. H.264보다 높은 압축률을 제공합니다.

**주요 속성:**
- `bitrate`: 비트레이트 (kbit/s)
- `speed-preset`: 인코딩 속도 프리셋 (x264enc와 동일)
- `tune`: 튜닝 옵션 (x264enc와 유사)
- `key-int-max`: 최대 키프레임 간격
- `crf`: Constant Rate Factor (0-51, 낮을수록 고품질)

#### openh264enc
Cisco의 오픈소스 H.264 인코더입니다.

**주요 속성:**
- `bitrate`: 비트레이트 (bit/s)
- `max-bitrate`: 최대 비트레이트
- `gop-size`: GOP (Group of Pictures) 크기
- `enable-frame-skip`: 프레임 스킵 활성화
- `complexity`: 복잡도 (low, medium, high)

#### vp8enc / vp9enc
WebM 비디오에 사용되는 VP8/VP9 인코더입니다.

**주요 속성:**
- `target-bitrate`: 목표 비트레이트 (bit/s)
- `min-quantizer`: 최소 양자화 값
- `max-quantizer`: 최대 양자화 값
- `cpu-used`: CPU 사용 레벨 (-16 ~ 16)
- `deadline`: 인코딩 데드라인
  - `best`: 최고 품질
  - `good`: 좋은 품질
  - `realtime`: 실시간
- `threads`: 스레드 수
- `error-resilient`: 오류 복원력
- `lag-in-frames`: 레이턴시 프레임 수

#### theoraenc
Ogg Theora 비디오 인코더입니다.

**주요 속성:**
- `bitrate`: 목표 비트레이트 (bit/s)
- `quality`: 품질 레벨 (0-63)
- `keyframe-auto`: 자동 키프레임
- `keyframe-freq`: 키프레임 빈도
- `keyframe-force`: 강제 키프레임 간격

### 3.2 컨테이너 포맷

#### mp4mux
MP4 컨테이너를 생성합니다.

**주요 속성:**
- `faststart`: 빠른 시작을 위한 메타데이터 배치
- `fragment-duration`: 프래그먼트 지속 시간
- `streamable`: 스트리밍 가능한 MP4 생성

#### matroskamux
Matroska (MKV) 컨테이너를 생성합니다.

**주요 속성:**
- `writing-app`: 작성 애플리케이션 이름
- `streamable`: 스트리밍 가능한 MKV 생성

#### avimux
AVI 컨테이너를 생성합니다.

**주요 속성:**
- `bigfile`: 2GB 이상 파일 지원

#### flvmux
Flash Video (FLV) 컨테이너를 생성합니다.

**주요 속성:**
- `streamable`: 스트리밍 가능한 FLV 생성

#### webmmux
WebM 컨테이너를 생성합니다.

**주요 속성:**
- `streamable`: 스트리밍 가능한 WebM 생성

#### mpegtsmux
MPEG-TS 컨테이너를 생성합니다.

**주요 속성:**
- `alignment`: 패킷 정렬
- `m2ts-mode`: M2TS 모드 활성화

## 4. 네트워크 옵션

### 4.1 네트워크 싱크

#### udpsink
UDP로 데이터를 전송합니다.

**주요 속성:**
- `host`: 대상 호스트 주소
- `port`: 대상 포트
- `sync`: 동기화 활성화
- `async`: 비동기 모드
- `auto-multicast`: 자동 멀티캐스트 감지
- `multicast-iface`: 멀티캐스트 인터페이스
- `ttl`: Time To Live
- `ttl-mc`: 멀티캐스트 TTL
- `loop`: 로컬 루프백 활성화
- `qos-dscp`: QoS DSCP 값
- `send-duplicates`: 중복 패킷 전송
- `buffer-size`: 소켓 버퍼 크기

#### tcpserversink
TCP 서버로 동작하여 클라이언트 연결을 기다립니다.

**주요 속성:**
- `host`: 바인드 주소
- `port`: 리스닝 포트
- `sync`: 동기화 활성화
- `recover-policy`: 복구 정책
  - `none`: 복구 없음
  - `latest`: 최신 키프레임
  - `soft-limit`: 소프트 제한
  - `key-unit`: 키 유닛
- `timeout`: 클라이언트 타임아웃
- `max-connections`: 최대 연결 수

#### tcpclientsink
TCP 클라이언트로 서버에 연결합니다.

**주요 속성:**
- `host`: 서버 주소
- `port`: 서버 포트
- `sync`: 동기화 활성화

#### rtmpsink
RTMP 서버로 스트리밍합니다.

**주요 속성:**
- `location`: RTMP URL (예: rtmp://server/live/stream)

#### rtspclientsink
RTSP 서버로 스트리밍합니다.

**주요 속성:**
- `location`: RTSP URL
- `protocols`: 전송 프로토콜 (tcp, udp)
- `profiles`: RTSP 프로파일
- `latency`: 레이턴시 설정

### 4.2 네트워크 설정

#### QoS (Quality of Service)
네트워크 품질 관리 설정입니다.

- `qos`: QoS 활성화
- `max-lateness`: 최대 지연 허용치 (나노초)
  - `-1`: 무제한
  - `0`: 지연 허용 안함
  - `양수`: 지연 허용치

#### 동기화
스트림 동기화 설정입니다.

- `sync`: 클럭 동기화
  - `true`: 동기화 활성화 (정확한 타이밍)
  - `false`: 동기화 비활성화 (빠른 처리)

#### 멀티캐스트
하나의 소스에서 여러 수신자에게 동시 전송합니다.

- `multicast`: 멀티캐스트 활성화
- `multicast-group`: 멀티캐스트 그룹 주소 (224.0.0.0 ~ 239.255.255.255)
- `ttl`: TTL 값
  - `1`: 로컬 네트워크만
  - `<32`: 사이트 로컬
  - `<64`: 지역
  - `<128`: 대륙
  - `<255`: 글로벌

## 5. 싱크 (출력) 옵션

### 5.1 비디오 싱크

#### autovideosink
시스템에 따라 자동으로 적절한 비디오 싱크를 선택합니다.

#### Windows 싱크

**d3dvideosink**
Direct3D를 사용하는 Windows 비디오 싱크입니다.

**속성:**
- `force-aspect-ratio`: 종횡비 유지
- `enable-navigation-events`: 네비게이션 이벤트 활성화

#### Linux 싱크

**xvimagesink**
X11 XVideo 확장을 사용하는 싱크입니다.

**속성:**
- `display`: X11 디스플레이
- `synchronous`: 동기 X11 호출
- `force-aspect-ratio`: 종횡비 유지
- `draw-borders`: 테두리 그리기
- `window-width`: 창 너비
- `window-height`: 창 높이

**ximagesink**
기본 X11을 사용하는 싱크입니다.

**속성:**
- `display`: X11 디스플레이
- `synchronous`: 동기 X11 호출
- `force-aspect-ratio`: 종횡비 유지

**waylandsink**
Wayland 디스플레이 서버를 사용하는 싱크입니다.

**속성:**
- `display`: Wayland 디스플레이
- `fullscreen`: 전체화면 모드

#### macOS 싱크

**osxvideosink**
macOS Core Video를 사용하는 싱크입니다.

**속성:**
- `enable-last-sample`: 마지막 샘플 활성화
- `force-aspect-ratio`: 종횡비 유지

### 5.2 파일 싱크

#### filesink
파일로 데이터를 저장합니다.

**속성:**
- `location`: 파일 경로
- `buffer-mode`: 버퍼 모드
  - `default`: 기본 버퍼링
  - `full`: 전체 버퍼링
  - `line`: 라인 버퍼링
  - `unbuffered`: 버퍼링 없음
- `buffer-size`: 버퍼 크기
- `append`: 추가 모드

#### fakesink
데이터를 소비하지만 출력하지 않는 싱크입니다. 테스트 용도로 사용합니다.

**속성:**
- `state-error`: 특정 상태에서 오류 발생
- `silent`: 조용한 모드
- `dump`: 데이터 덤프
- `signal-handoffs`: 핸드오프 시그널
- `drop-out-of-segment`: 세그먼트 외 드롭
- `num-buffers`: 처리할 버퍼 수

## 6. 파이프라인 구성

### 6.1 기본 파이프라인 구조

GStreamer 파이프라인은 엘리먼트들을 `!`로 연결하여 구성합니다.

```
source ! caps ! processing ! encoder ! muxer ! sink
```

### 6.2 캡스 (Capabilities) 필터

엘리먼트 간 데이터 형식을 지정합니다.

```
video/x-raw,width=1920,height=1080,framerate=30/1,format=I420
```

### 6.3 티 (Tee)와 큐 (Queue)

하나의 스트림을 여러 개로 분기할 때 사용합니다.

```
source ! tee name=t
  t. ! queue ! sink1
  t. ! queue ! sink2
```

### 6.4 동적 패드 연결

일부 엘리먼트는 실행 시간에 패드가 생성됩니다.

```python
# decodebin의 pad-added 시그널 처리
def on_pad_added(element, pad):
    # 패드 연결 코드
    pass
```

## 7. 성능 최적화

### 7.1 버퍼링

**queue 엘리먼트**
- `max-size-buffers`: 최대 버퍼 수
- `max-size-bytes`: 최대 바이트
- `max-size-time`: 최대 시간
- `leaky`: 오버플로우 처리
  - `no`: 리키 없음
  - `upstream`: 업스트림 리키
  - `downstream`: 다운스트림 리키

**queue2 엘리먼트**
디스크 버퍼링을 지원하는 향상된 큐입니다.
- `use-buffering`: 버퍼링 사용
- `temp-location`: 임시 파일 위치
- `max-size-buffers`: 최대 버퍼 수
- `max-size-bytes`: 최대 바이트
- `max-size-time`: 최대 시간

### 7.2 스레딩

**멀티스레드 파이프라인**
```
source ! queue ! processing ! queue ! sink
```
각 queue는 새로운 스레드를 생성합니다.

### 7.3 하드웨어 가속

#### NVIDIA (NVENC/NVDEC)
- `nvh264enc`: NVIDIA H.264 인코더
- `nvh265enc`: NVIDIA H.265 인코더
- `nvh264dec`: NVIDIA H.264 디코더
- `nvh265dec`: NVIDIA H.265 디코더

#### Intel (VA-API)
- `vaapih264enc`: Intel H.264 인코더
- `vaapih265enc`: Intel H.265 인코더
- `vaapih264dec`: Intel H.264 디코더
- `vaapih265dec`: Intel H.265 디코더

#### Raspberry Pi (OMX)
- `omxh264enc`: OMX H.264 인코더
- `omxh264dec`: OMX H.264 디코더

## 8. 디버깅

### 8.1 디버그 레벨

환경 변수로 디버그 출력을 제어합니다.

```bash
GST_DEBUG=2  # 경고 레벨
GST_DEBUG=3  # 정보 레벨
GST_DEBUG=4  # 디버그 레벨
GST_DEBUG=5  # 로그 레벨
GST_DEBUG=*:3  # 모든 카테고리 정보 레벨
GST_DEBUG=rtspsrc:5  # rtspsrc만 로그 레벨
```

### 8.2 파이프라인 그래프

파이프라인 구조를 시각화합니다.

```bash
GST_DEBUG_DUMP_DOT_DIR=/tmp
```

코드에서:
```python
Gst.debug_bin_to_dot_file(pipeline, Gst.DebugGraphDetails.ALL, "pipeline")
```

### 8.3 도구

**gst-inspect-1.0**
엘리먼트 정보를 확인합니다.
```bash
gst-inspect-1.0 x264enc
```

**gst-launch-1.0**
명령줄에서 파이프라인을 테스트합니다.
```bash
gst-launch-1.0 videotestsrc ! autovideosink
```

**gst-discoverer-1.0**
미디어 파일 정보를 확인합니다.
```bash
gst-discoverer-1.0 video.mp4
```

## 9. 일반적인 사용 시나리오

### 9.1 라이브 스트리밍

**RTSP 수신 및 디스플레이**
```
rtspsrc location=rtsp://camera.ip/stream latency=0 ! decodebin ! autovideosink
```

**웹캠을 RTMP로 스트리밍**
```
v4l2src ! videoconvert ! x264enc tune=zerolatency ! flvmux ! rtmpsink location=rtmp://server/live/stream
```

### 9.2 녹화

**RTSP를 파일로 녹화**
```
rtspsrc location=rtsp://camera.ip/stream ! rtph264depay ! h264parse ! mp4mux ! filesink location=recording.mp4
```

**재인코딩하여 녹화**
```
rtspsrc location=rtsp://camera.ip/stream ! decodebin ! x264enc bitrate=2000 ! mp4mux ! filesink location=recording.mp4
```

### 9.3 트랜스코딩

**파일 포맷 변환**
```
filesrc location=input.avi ! decodebin ! x264enc ! mp4mux ! filesink location=output.mp4
```

**해상도 변경**
```
filesrc location=input.mp4 ! decodebin ! videoscale ! video/x-raw,width=1280,height=720 ! x264enc ! mp4mux ! filesink location=output.mp4
```

### 9.4 멀티스트리밍

**하나의 소스를 여러 대상으로**
```
source ! tee name=t
  t. ! queue ! encoder1 ! sink1
  t. ! queue ! encoder2 ! sink2
```

## 10. 트러블슈팅

### 10.1 일반적인 오류와 해결방법

**"no element" 오류**
- 원인: 필요한 플러그인이 설치되지 않음
- 해결: 해당 플러그인 패키지 설치

**"not negotiated" 오류**
- 원인: 엘리먼트 간 캡스가 맞지 않음
- 해결: videoconvert, audioconvert 추가 또는 캡스 필터 조정

**"Internal data stream error"**
- 원인: 파이프라인 구성 오류
- 해결: 파이프라인 구조 확인, 디버그 로그 확인

**높은 CPU 사용률**
- 원인: 소프트웨어 인코딩/디코딩
- 해결: 하드웨어 가속 인코더/디코더 사용

**버퍼링/지연 문제**
- 원인: 네트워크 지연 또는 버퍼 설정
- 해결: latency, buffer-size, max-lateness 조정

### 10.2 플랫폼별 이슈

**Windows**
- DirectShow 필터 충돌: 다른 비디오 소프트웨어 종료
- 권한 문제: 관리자 권한으로 실행

**Linux**
- X11 권한: DISPLAY 환경변수 확인
- V4L2 권한: 사용자를 video 그룹에 추가

**Raspberry Pi**
- GPU 메모리 부족: gpu_mem 증가 (최소 128MB)
- 카메라 모듈: bcm2835-v4l2 모듈 로드 확인

## 11. 추가 리소스

### 공식 문서
- GStreamer Documentation: https://gstreamer.freedesktop.org/documentation/
- Plugin Reference: https://gstreamer.freedesktop.org/documentation/plugins_doc.html

### 커뮤니티
- GStreamer Discourse: https://discourse.gstreamer.org/
- Stack Overflow: https://stackoverflow.com/questions/tagged/gstreamer

### 예제 코드
- GStreamer Examples: https://gitlab.freedesktop.org/gstreamer/gstreamer/-/tree/main/subprojects/gst-examples
- Python Examples: https://github.com/GStreamer/gst-python/tree/master/examples

이 문서는 GStreamer의 주요 옵션과 설정에 대한 포괄적인 가이드입니다. 실제 사용 시에는 하드웨어 성능, 네트워크 환경, 요구사항에 따라 적절한 값을 조정해야 합니다.