#!/bin/bash
# 라즈베리파이용 NVR 실행 스크립트

echo "=== 라즈베리파이 NVR 시작 ==="

# 파일 디스크립터 제한 증가
echo "파일 디스크립터 제한 설정..."
ulimit -n 65536
echo "현재 파일 디스크립터 제한: $(ulimit -n)"

# 메모리 정리
echo "메모리 정리 중..."
sync && echo 3 | sudo tee /proc/sys/vm/drop_caches > /dev/null

# GStreamer 캐시 정리 (선택사항)
if [ -d ~/.cache/gstreamer-1.0 ]; then
    echo "GStreamer 캐시 정리..."
    rm -rf ~/.cache/gstreamer-1.0/*
fi

# 환경 변수 설정
export GST_DEBUG=2  # 적절한 디버그 레벨
export GST_DEBUG_NO_COLOR=1  # 색상 없는 출력 (성능 향상)
export QT_QPA_PLATFORM=xcb  # Qt 플랫폼 명시

# Python 버퍼링 비활성화 (실시간 출력)
export PYTHONUNBUFFERED=1

# 가상환경 활성화 (있는 경우)
if [ -d "nvr_env" ]; then
    echo "가상환경 활성화..."
    source nvr_env/bin/activate
fi

# NVR 실행
echo "NVR 시작..."
echo "========================================="

# 오류 발생시 자동 재시작
while true; do
    python3 nvr_gstreamer.py
    EXIT_CODE=$?
    
    if [ $EXIT_CODE -eq 0 ]; then
        echo "NVR 정상 종료"
        break
    else
        echo "NVR 비정상 종료 (코드: $EXIT_CODE)"
        echo "10초 후 재시작..."
        sleep 10
        
        # 메모리 정리
        sync && echo 3 | sudo tee /proc/sys/vm/drop_caches > /dev/null
    fi
done

echo "NVR 종료"