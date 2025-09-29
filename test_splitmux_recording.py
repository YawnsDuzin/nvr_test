#!/usr/bin/env python3
"""
Splitmuxsink를 사용한 녹화 테스트
자동으로 파일을 정상 종료하고 세그먼트를 생성합니다.
"""

import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib
import sys
import os
import time

def test_splitmux_recording(rtsp_url, output_dir="test_recordings", duration=30):
    """
    splitmuxsink로 RTSP 스트림 녹화 테스트

    Args:
        rtsp_url: RTSP URL
        output_dir: 출력 디렉토리
        duration: 녹화 시간(초)
    """
    Gst.init(None)

    # 출력 디렉토리 생성
    os.makedirs(output_dir, exist_ok=True)

    # 파일 패턴 생성 (MKV 형식 권장)
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_pattern = os.path.join(output_dir, f"test_{timestamp}_%05d.mkv")

    print(f"녹화 시작: {rtsp_url}")
    print(f"출력 패턴: {output_pattern}")
    print(f"녹화 시간: {duration}초")
    print(f"세그먼트: 10초마다 새 파일")

    # 파이프라인 생성
    # splitmuxsink 사용 - 자동 파일 관리 및 정상 종료
    pipeline_str = f"""
        rtspsrc location={rtsp_url} latency=200 protocols=tcp !
        queue max-size-buffers=200 !
        rtph264depay ! h264parse config-interval=-1 !
        splitmuxsink
            location="{output_pattern}"
            max-size-time=10000000000
            muxer="matroskamux streamable=true"
    """

    try:
        pipeline = Gst.parse_launch(pipeline_str)
    except Exception as e:
        print(f"파이프라인 생성 실패: {e}")
        return False

    # 버스 설정
    bus = pipeline.get_bus()
    bus.add_signal_watch()

    def on_message(bus, message):
        t = message.type
        if t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            print(f"오류: {err}, {debug}")
            pipeline.set_state(Gst.State.NULL)
            loop.quit()
        elif t == Gst.MessageType.EOS:
            print("스트림 종료")
            pipeline.set_state(Gst.State.NULL)
            loop.quit()
        elif t == Gst.MessageType.ELEMENT:
            # splitmuxsink 메시지 확인
            structure = message.get_structure()
            if structure and structure.get_name() == "splitmuxsink-fragment-closed":
                location = structure.get_string("location")
                print(f"✅ 세그먼트 완료: {location}")

    bus.connect("message", on_message)

    # 파이프라인 시작
    print("\n파이프라인 시작 중...")
    ret = pipeline.set_state(Gst.State.PLAYING)
    if ret == Gst.StateChangeReturn.FAILURE:
        print("파이프라인 시작 실패")
        return False

    # 메인 루프 실행
    loop = GLib.MainLoop()

    # 타이머로 녹화 중지
    def stop_recording():
        print(f"\n녹화 중지 (총 {duration}초 녹화)")
        # EOS 전송하여 정상 종료
        pipeline.send_event(Gst.Event.new_eos())
        return False

    GLib.timeout_add_seconds(duration, stop_recording)

    try:
        print("녹화 중... (Ctrl+C로 중지 가능)")
        loop.run()
    except KeyboardInterrupt:
        print("\n사용자 중지")
        pipeline.send_event(Gst.Event.new_eos())
        time.sleep(1)
    finally:
        pipeline.set_state(Gst.State.NULL)
        print("\n파이프라인 정리 완료")

    # 생성된 파일 확인
    print("\n=== 생성된 파일 ===")
    files = [f for f in os.listdir(output_dir) if f.startswith(f"test_{timestamp}")]
    for f in sorted(files):
        filepath = os.path.join(output_dir, f)
        size = os.path.getsize(filepath) / 1024 / 1024
        print(f"  {f} ({size:.2f} MB)")

    if files:
        print(f"\n✅ 총 {len(files)}개 파일 생성됨")
        print("   모든 파일이 정상적으로 재생 가능해야 합니다.")
        print(f"   VLC로 재생: vlc {os.path.join(output_dir, files[0])}")
        return True
    else:
        print("\n❌ 파일이 생성되지 않음")
        return False

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python test_splitmux_recording.py <rtsp_url> [duration]")
        print("예시: python test_splitmux_recording.py rtsp://192.168.1.100:554/stream 60")
        sys.exit(1)

    rtsp_url = sys.argv[1]
    duration = int(sys.argv[2]) if len(sys.argv) > 2 else 30

    success = test_splitmux_recording(rtsp_url, duration=duration)
    sys.exit(0 if success else 1)