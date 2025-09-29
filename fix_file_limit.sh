#!/bin/bash
# 라즈베리파이 파일 디스크립터 제한 증가 스크립트

echo "=== 파일 디스크립터 제한 설정 ==="

# 현재 제한 확인
echo "현재 파일 디스크립터 제한:"
ulimit -n

# 임시로 제한 증가 (현재 세션)
ulimit -n 65536
echo "현재 세션 제한을 65536으로 증가"

# 영구적으로 제한 증가
echo "영구 설정 적용 중..."

# /etc/security/limits.conf 수정
if ! grep -q "^* soft nofile" /etc/security/limits.conf; then
    echo "* soft nofile 65536" | sudo tee -a /etc/security/limits.conf
    echo "* hard nofile 65536" | sudo tee -a /etc/security/limits.conf
    echo "root soft nofile 65536" | sudo tee -a /etc/security/limits.conf
    echo "root hard nofile 65536" | sudo tee -a /etc/security/limits.conf
    echo "/etc/security/limits.conf 업데이트 완료"
else
    echo "/etc/security/limits.conf 이미 설정됨"
fi

# systemd 서비스용 설정
if [ -d /etc/systemd/system.conf.d ]; then
    echo "[Manager]
DefaultLimitNOFILE=65536" | sudo tee /etc/systemd/system.conf.d/10-file-limit.conf
    echo "systemd 설정 완료"
fi

# sysctl 설정
echo "fs.file-max = 2097152" | sudo tee -a /etc/sysctl.conf
echo "fs.nr_open = 1048576" | sudo tee -a /etc/sysctl.conf
sudo sysctl -p

echo ""
echo "=== 설정 완료 ==="
echo "재부팅 후 적용됩니다."
echo "또는 다음 명령으로 현재 세션에 적용:"
echo "  ulimit -n 65536"
echo ""
echo "확인 명령:"
echo "  ulimit -n"