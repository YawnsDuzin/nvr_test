#!/usr/bin/env python3
"""녹화 파일 문제 진단 스크립트"""

import os
import sys
import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst
import subprocess

def check_file_header(filepath):
    """파일 헤더 확인"""
    print(f"\n=== 파일 헤더 분석: {filepath} ===")

    if not os.path.exists(filepath):
        print(f"❌ 파일이 존재하지 않습니다")
        return False

    file_size = os.path.getsize(filepath)
    print(f"📁 파일 크기: {file_size / 1024 / 1024:.2f} MB")

    with open(filepath, 'rb') as f:
        # 첫 32바이트 읽기
        header = f.read(32)

        # ftyp atom 확인 (MP4 시그니처)
        if header[4:8] == b'ftyp':
            print("✅ MP4 파일 헤더(ftyp) 감지됨")

            # moov atom 찾기
            f.seek(0)
            content = f.read(min(file_size, 1024*1024))  # 최대 1MB 읽기

            if b'moov' in content[:1024*100]:  # 처음 100KB에서 moov 찾기
                print("✅ moov atom이 파일 앞쪽에 있음 (streamable)")
            elif b'moov' in content:
                print("⚠️  moov atom이 있지만 앞쪽에 없음")
            else:
                # 파일 끝부분 확인
                f.seek(max(0, file_size - 1024*100))
                tail = f.read()
                if b'moov' in tail:
                    print("⚠️  moov atom이 파일 끝에 있음 (정상 종료됨)")
                else:
                    print("❌ moov atom을 찾을 수 없음 (파일 손상)")
                    return False

            # mdat atom 확인
            if b'mdat' in content:
                print("✅ mdat atom (비디오 데이터) 있음")
            else:
                print("❌ mdat atom을 찾을 수 없음")
                return False

        elif header[:4] == b'\x1a\x45\xdf\xa3':  # MKV 시그니처
            print("✅ MKV(Matroska) 파일 감지됨")
        else:
            print(f"❓ 알 수 없는 파일 형식: {header[:8].hex()}")
            return False

    return True

def test_with_gstreamer(filepath):
    """GStreamer로 재생 테스트"""
    print(f"\n=== GStreamer 재생 테스트 ===")

    Gst.init(None)

    # 파이프라인 생성
    pipeline = Gst.parse_launch(f"filesrc location={filepath} ! decodebin ! fakesink")

    # 파이프라인 실행
    pipeline.set_state(Gst.State.PLAYING)

    # 버스 메시지 확인
    bus = pipeline.get_bus()
    msg = bus.timed_pop_filtered(
        5 * Gst.SECOND,
        Gst.MessageType.ERROR | Gst.MessageType.EOS | Gst.MessageType.ASYNC_DONE
    )

    if msg:
        if msg.type == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            print(f"❌ GStreamer 오류: {err}")
            print(f"   디버그: {debug}")
            result = False
        elif msg.type == Gst.MessageType.EOS:
            print("✅ GStreamer로 정상 재생 가능")
            result = True
        elif msg.type == Gst.MessageType.ASYNC_DONE:
            print("✅ GStreamer로 파일 열기 성공")
            result = True
    else:
        print("⏱️ 타임아웃 - 파일이 크거나 처리 중")
        result = True

    pipeline.set_state(Gst.State.NULL)
    return result

def test_with_ffprobe(filepath):
    """ffprobe로 파일 분석"""
    print(f"\n=== FFprobe 분석 ===")

    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_format', '-show_streams', filepath],
            capture_output=True, text=True, timeout=5
        )

        if result.returncode == 0:
            # 스트림 정보 파싱
            lines = result.stdout.split('\n')
            for line in lines:
                if 'codec_name=' in line:
                    print(f"  코덱: {line.split('=')[1]}")
                elif 'duration=' in line and '[FORMAT]' not in line:
                    duration = line.split('=')[1]
                    if duration != 'N/A':
                        print(f"  길이: {duration}초")
            print("✅ ffprobe 분석 성공")
            return True
        else:
            print(f"❌ ffprobe 오류: {result.stderr}")
            return False
    except FileNotFoundError:
        print("⚠️  ffprobe가 설치되지 않음")
        return None
    except subprocess.TimeoutExpired:
        print("⚠️  ffprobe 타임아웃")
        return False

def suggest_fix(filepath):
    """문제 해결 제안"""
    print(f"\n=== 해결 방법 제안 ===")

    print("\n📌 즉시 시도할 수 있는 해결책:")
    print("1. MKV 형식으로 변경:")
    print("   nvr_config.json에서 \"recording_format\": \"mkv\"로 수정")

    print("\n2. 파일 복구 시도:")
    print(f"   python test_recording_playback.py {filepath}")

    print("\n3. ffmpeg로 복구 (ffmpeg 설치 필요):")
    output_file = filepath.replace('.mp4', '_fixed.mp4')
    print(f"   ffmpeg -i {filepath} -c copy {output_file}")

    print("\n📌 코드 수정 제안:")
    print("1. splitmuxsink 사용 (자동 파일 관리):")
    print("   파이프라인을 splitmuxsink로 변경하면 자동으로 파일 종료 처리")

    print("\n2. 녹화 중지 시 더 긴 대기:")
    print("   EOS 처리 후 2-3초 대기")

    print("\n3. qtmux 사용:")
    print("   mp4mux 대신 qtmux 사용 (더 안정적)")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python diagnose_recording.py <video_file>")
        print("예시: python diagnose_recording.py recordings/Camera_1.mp4")

        # recordings 폴더의 최신 파일 찾기
        if os.path.exists("recordings"):
            files = [f for f in os.listdir("recordings") if f.endswith(('.mp4', '.mkv', '.avi'))]
            if files:
                files.sort(key=lambda x: os.path.getmtime(os.path.join("recordings", x)), reverse=True)
                latest = os.path.join("recordings", files[0])
                print(f"\n최신 파일 발견: {latest}")
                print(f"실행: python diagnose_recording.py {latest}")
        sys.exit(1)

    filepath = sys.argv[1]

    print(f"{'='*50}")
    print(f" 녹화 파일 진단: {os.path.basename(filepath)}")
    print(f"{'='*50}")

    # 파일 헤더 확인
    header_ok = check_file_header(filepath)

    # GStreamer 테스트
    gst_ok = test_with_gstreamer(filepath)

    # ffprobe 테스트
    ffprobe_ok = test_with_ffprobe(filepath)

    # 종합 판정
    print(f"\n{'='*50}")
    print(" 진단 결과")
    print(f"{'='*50}")

    if header_ok and gst_ok:
        print("✅ 파일이 정상적으로 보입니다")
        print("   VLC 설정을 확인하거나 다른 플레이어를 시도하세요")
    elif not header_ok:
        print("❌ 파일이 손상되었습니다 (moov atom 누락)")
        suggest_fix(filepath)
    else:
        print("⚠️  부분적으로 손상된 파일입니다")
        suggest_fix(filepath)