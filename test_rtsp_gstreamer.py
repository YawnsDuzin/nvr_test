#!/usr/bin/env python3
"""
RTSP 연결 테스트 스크립트
GStreamer를 사용하여 RTSP 스트림을 테스트합니다.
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

def test_rtsp_stream(rtsp_url):
    """RTSP 스트림 테스트"""
    
    print(f"Testing RTSP URL: {rtsp_url}")
    print("-" * 50)
    
    # 테스트할 파이프라인 목록
    pipelines = [
        # 1. 가장 단순한 파이프라인
        (
            "Simple decode",
            f"rtspsrc location={rtsp_url} latency=200 protocols=tcp ! "
            "decodebin ! fakesink"
        ),
        
        # 2. H264 디코딩 테스트
        (
            "H264 decode", 
            f"rtspsrc location={rtsp_url} latency=200 protocols=tcp ! "
            "rtph264depay ! h264parse ! avdec_h264 ! fakesink"
        ),
        
        # 3. 비디오 출력 테스트
        (
            "Video output",
            f"rtspsrc location={rtsp_url} latency=200 protocols=tcp ! "
            "decodebin ! videoconvert ! autovideosink"
        ),
        
        # 4. 하드웨어 디코더 테스트 (라즈베리파이)
        (
            "Hardware decode (v4l2)",
            f"rtspsrc location={rtsp_url} latency=200 protocols=tcp ! "
            "rtph264depay ! h264parse ! v4l2h264dec ! videoconvert ! autovideosink"
        ),
    ]
    
    for name, pipeline_str in pipelines:
        print(f"\nTesting: {name}")
        print(f"Pipeline: {pipeline_str[:100]}...")
        
        try:
            pipeline = Gst.parse_launch(pipeline_str)
            
            # 메시지 버스 설정
            bus = pipeline.get_bus()
            bus.add_signal_watch()
            
            # 파이프라인 시작
            ret = pipeline.set_state(Gst.State.PLAYING)
            
            if ret == Gst.StateChangeReturn.FAILURE:
                print(f"  ❌ Failed to start pipeline")
                pipeline.set_state(Gst.State.NULL)
                continue
            
            print(f"  ⏳ Testing for 5 seconds...")
            
            # 5초간 실행
            success = True
            timeout = GLib.timeout_add_seconds(5, lambda: pipeline.send_event(Gst.Event.new_eos()))
            
            msg = bus.timed_pop_filtered(
                10 * Gst.SECOND,
                Gst.MessageType.ERROR | Gst.MessageType.EOS
            )
            
            if msg:
                if msg.type == Gst.MessageType.ERROR:
                    err, debug = msg.parse_error()
                    print(f"  ❌ Error: {err}")
                    print(f"     Debug: {debug}")
                    success = False
                elif msg.type == Gst.MessageType.EOS:
                    print(f"  ✅ Success!")
            
            # 정리
            pipeline.set_state(Gst.State.NULL)
            
        except Exception as e:
            print(f"  ❌ Exception: {e}")
    
    print("\n" + "=" * 50)
    print("Available elements check:")
    
    # 사용 가능한 요소 확인
    elements = [
        'rtspsrc', 'rtph264depay', 'h264parse',
        'avdec_h264', 'v4l2h264dec', 'omxh264dec',
        'videoconvert', 'autovideosink', 'ximagesink', 
        'xvimagesink', 'glimagesink'
    ]
    
    for element in elements:
        factory = Gst.ElementFactory.find(element)
        if factory:
            print(f"  ✅ {element}")
        else:
            print(f"  ❌ {element}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        # 기본 테스트 URL (로컬 테스트용)
        rtsp_url = "rtsp://admin:trolleycam1~@192.168.0.131:554/Streaming/Channels/102"
        print(f"Usage: {sys.argv[0]} <rtsp_url>")
        print(f"Using default URL: {rtsp_url}")
    else:
        rtsp_url = sys.argv[1]
    
    test_rtsp_stream(rtsp_url)