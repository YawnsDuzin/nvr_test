#!/bin/bash

# Qt 플랫폼 플러그인 충돌 방지를 위한 환경 변수 설정
export QT_QPA_PLATFORM_PLUGIN_PATH=/usr/lib/aarch64-linux-gnu/qt5/plugins

# OpenCV의 Qt 플러그인 경로 제거
unset QT_PLUGIN_PATH

# X11 디스플레이 설정 (SSH 접속 시)
if [ -z "$DISPLAY" ]; then
    export DISPLAY=:0
fi

# 대안 플랫폼 설정 (필요시)
# export QT_QPA_PLATFORM=eglfs  # 또는 linuxfb, offscreen

echo "Qt 플랫폼 플러그인 경로: $QT_QPA_PLATFORM_PLUGIN_PATH"
echo "디스플레이: $DISPLAY"

# NVR 실행
python3 nvr_opencv.py