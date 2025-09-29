#!/bin/bash
# Raspberry Pi NVR 설치 스크립트
# OS 버전에 따라 적절한 패키지 설치

echo "=== Raspberry Pi NVR 설치 스크립트 ==="

# OS 버전 확인
OS_VERSION=$(lsb_release -cs 2>/dev/null || cat /etc/os-release | grep VERSION_CODENAME | cut -d'=' -f2)
echo "OS 버전: $OS_VERSION"

# 공통 패키지 설치
echo "공통 패키지 설치 중..."
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv python3-pyqt5 \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav \
    gstreamer1.0-x \
    gstreamer1.0-alsa \
    gstreamer1.0-gl \
    python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
    libgstreamer1.0-0 \
    libgstreamer-plugins-base1.0-0

# OS 버전별 추가 패키지
case "$OS_VERSION" in
    "stretch"|"buster")
        echo "구버전 OS 감지: OMX 패키지 설치"
        sudo apt-get install -y gstreamer1.0-omx-rpi gstreamer1.0-omx-rpi-config
        ;;
    "bullseye"|"bookworm")
        echo "신버전 OS 감지: V4L2 패키지 설치"
        sudo apt-get install -y gstreamer1.0-v4l2 v4l-utils libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev
        
        # V4L2 코덱 활성화
        echo "V4L2 코덱 활성화..."
        sudo modprobe bcm2835-v4l2
        echo "bcm2835-v4l2" | sudo tee -a /etc/modules
        ;;
    *)
        echo "알 수 없는 OS 버전: $OS_VERSION"
        echo "수동으로 적절한 패키지를 설치하세요"
        ;;
esac

# GPU 메모리 설정 (config.txt)
echo "GPU 메모리 설정 확인..."
if ! grep -q "gpu_mem=" /boot/config.txt 2>/dev/null; then
    echo "GPU 메모리 설정 추가 (128MB)"
    echo "gpu_mem=128" | sudo tee -a /boot/config.txt
else
    echo "GPU 메모리 이미 설정됨"
fi

# Python 가상환경 생성
echo "Python 가상환경 생성..."
python3 -m venv nvr_env
source nvr_env/bin/activate

# Python 패키지 설치
echo "Python 패키지 설치..."
pip install --upgrade pip
pip install psutil numpy opencv-python

# 플랫폼 정보 확인
echo "플랫폼 정보 확인..."
python3 platform_utils.py

echo "=== 설치 완료 ==="
echo "다음 명령으로 NVR을 실행하세요:"
echo "  source nvr_env/bin/activate"
echo "  python3 nvr_gstreamer.py"
echo ""
echo "재부팅이 필요할 수 있습니다 (GPU 메모리 설정 적용)"