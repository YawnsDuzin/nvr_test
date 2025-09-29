#!/usr/bin/env python3
"""
Simple RTSP test with working configuration
"""

import sys
import os
import platform

# Windows DLL 경로 추가
if platform.system() == 'Windows':
    gst_path = r'C:\gstreamer\1.0\msvc_x86_64\bin'
    if os.path.exists(gst_path):
        os.add_dll_directory(gst_path)
        os.environ['PATH'] = gst_path + os.pathsep + os.environ['PATH']

import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib

# GStreamer 초기화
Gst.init(None)

def create_pipeline(rtsp_url):
    """작동하는 파이프라인 생성"""
    
    # decodebin을 사용한 자동 디코딩 (가장 안정적)
    pipeline_str = f"""
        rtspsrc location={rtsp_url} latency=200 protocols=tcp ! 
        queue ! decodebin ! 
        videoconvert ! 
        autovideosink sync=false
    """
    
    print(f"Pipeline: {pipeline_str}")
    return Gst.parse_launch(pipeline_str)

def main():
    if len(sys.argv) < 2:
        rtsp_url = "rtsp://admin:trolleycam1~@192.168.0.131:554/Streaming/Channels/102"
        print(f"Usage: {sys.argv[0]} <rtsp_url>")
        print(f"Using default URL: {rtsp_url}")
    else:
        rtsp_url = sys.argv[1]
    
    print(f"Testing RTSP stream: {rtsp_url}")
    print("-" * 50)
    
    # 파이프라인 생성
    pipeline = create_pipeline(rtsp_url)
    
    # 메시지 버스 설정
    bus = pipeline.get_bus()
    bus.add_signal_watch()
    
    # 에러 처리
    def on_message(bus, message):
        t = message.type
        if t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            print(f"Error: {err}")
            print(f"Debug: {debug}")
            loop.quit()
        elif t == Gst.MessageType.EOS:
            print("End of stream")
            loop.quit()
        elif t == Gst.MessageType.STATE_CHANGED:
            if message.src == pipeline:
                old_state, new_state, pending_state = message.parse_state_changed()
                print(f"State changed: {old_state.value_nick} -> {new_state.value_nick}")
    
    bus.connect("message", on_message)
    
    # 파이프라인 시작
    ret = pipeline.set_state(Gst.State.PLAYING)
    if ret == Gst.StateChangeReturn.FAILURE:
        print("Failed to start pipeline")
        return
    
    print("Pipeline started successfully!")
    print("Press Ctrl+C to stop...")
    
    # 메인 루프 실행
    loop = GLib.MainLoop()
    try:
        loop.run()
    except KeyboardInterrupt:
        print("\nStopping...")
    
    # 정리
    pipeline.set_state(Gst.State.NULL)
    print("Pipeline stopped")

if __name__ == "__main__":
    main()