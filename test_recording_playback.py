#!/usr/bin/env python3
import sys
import os
import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst

def test_mp4_file(filepath):
    """MP4 파일이 재생 가능한지 테스트"""
    Gst.init(None)

    if not os.path.exists(filepath):
        print(f"파일을 찾을 수 없습니다: {filepath}")
        return False

    print(f"파일 테스트 중: {filepath}")
    print(f"파일 크기: {os.path.getsize(filepath) / 1024 / 1024:.2f} MB")

    # GStreamer 파이프라인으로 파일 검증
    pipeline_str = f"""
        filesrc location={filepath} !
        decodebin !
        fakesink
    """

    pipeline = Gst.parse_launch(pipeline_str)
    pipeline.set_state(Gst.State.PLAYING)

    # 메시지 버스 확인
    bus = pipeline.get_bus()
    msg = bus.timed_pop_filtered(
        10 * Gst.SECOND,
        Gst.MessageType.ERROR | Gst.MessageType.EOS
    )

    if msg:
        if msg.type == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            print(f"❌ 파일 재생 실패: {err}")
            pipeline.set_state(Gst.State.NULL)
            return False
        elif msg.type == Gst.MessageType.EOS:
            print(f"✅ 파일이 정상적으로 재생 가능합니다!")
            pipeline.set_state(Gst.State.NULL)
            return True

    pipeline.set_state(Gst.State.NULL)
    print("⚠️  타임아웃 - 파일이 너무 크거나 처리 중입니다")
    return False

def fix_mp4_file(filepath):
    """MP4 파일 복구 시도 (moov atom 재생성)"""
    print(f"\n파일 복구 시도 중: {filepath}")

    output_file = filepath.replace('.mp4', '_fixed.mp4')

    # qtmux의 recovery-file 기능 사용
    pipeline_str = f"""
        filesrc location={filepath} !
        qtdemux !
        h264parse !
        mp4mux streamable=true faststart=true !
        filesink location={output_file}
    """

    try:
        pipeline = Gst.parse_launch(pipeline_str)
        pipeline.set_state(Gst.State.PLAYING)

        bus = pipeline.get_bus()
        msg = bus.timed_pop_filtered(
            30 * Gst.SECOND,
            Gst.MessageType.ERROR | Gst.MessageType.EOS
        )

        pipeline.set_state(Gst.State.NULL)

        if msg and msg.type == Gst.MessageType.EOS:
            print(f"✅ 복구 완료: {output_file}")
            return output_file
        else:
            print("❌ 복구 실패")
            if os.path.exists(output_file):
                os.remove(output_file)
            return None
    except Exception as e:
        print(f"❌ 복구 중 오류: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python test_recording_playback.py <mp4_file>")
        print("예시: python test_recording_playback.py recordings/Camera_1_20250126_120000.mp4")
        sys.exit(1)

    filepath = sys.argv[1]

    # 파일 테스트
    if test_mp4_file(filepath):
        print("\n파일이 정상입니다. VLC나 다른 플레이어에서 재생 가능합니다.")
    else:
        print("\n파일에 문제가 있습니다. 복구를 시도합니다...")
        fixed_file = fix_mp4_file(filepath)
        if fixed_file and test_mp4_file(fixed_file):
            print(f"\n복구된 파일을 사용하세요: {fixed_file}")
        else:
            print("\n파일을 복구할 수 없습니다. 녹화 설정을 확인하세요.")
            print("\n권장사항:")
            print("1. 녹화 형식을 MKV로 변경해보세요 (설정에서 recording_format: 'mkv')")
            print("2. 녹화 중지 시 충분한 시간을 두고 중지하세요")
            print("3. 프로그램 종료 전에 모든 녹화를 먼저 중지하세요")