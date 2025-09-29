#!/usr/bin/env python3
"""OpenCV 녹화 기능 테스트 스크립트"""

import cv2
import numpy as np
import os
from datetime import datetime

def test_video_writer():
    """비디오 라이터 테스트"""
    print("OpenCV 버전:", cv2.__version__)
    print("빌드 정보:", cv2.getBuildInformation())
    
    # 테스트 프레임 생성 (빨간색 화면)
    width, height = 640, 480
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:, :] = (0, 0, 255)  # BGR 형식으로 빨간색
    
    # 녹화 경로 생성
    os.makedirs("test_recordings", exist_ok=True)
    
    # 여러 코덱 테스트
    codecs = [
        ('XVID', 'test_xvid.avi'),
        ('MJPG', 'test_mjpg.avi'),
        ('mp4v', 'test_mp4v.mp4'),
        ('H264', 'test_h264.mp4'),
        ('DIVX', 'test_divx.avi'),
        ('FMP4', 'test_fmp4.avi'),
        ('X264', 'test_x264.mp4'),
    ]
    
    print("\n=== 코덱 테스트 시작 ===")
    
    for codec_name, filename in codecs:
        filepath = os.path.join("test_recordings", filename)
        print(f"\n테스트: {codec_name} -> {filename}")
        
        try:
            # FourCC 코드 생성
            fourcc = cv2.VideoWriter_fourcc(*codec_name)
            
            # VideoWriter 생성
            writer = cv2.VideoWriter(filepath, fourcc, 25.0, (width, height))
            
            if writer.isOpened():
                print(f"  [OK] VideoWriter 열기 성공")
                
                # 100프레임 쓰기 (4초 분량)
                for i in range(100):
                    # 프레임에 번호 표시
                    test_frame = frame.copy()
                    cv2.putText(test_frame, f"Frame {i}", (10, 50), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    
                    success = writer.write(test_frame)
                    if not success and i == 0:
                        print(f"  [FAIL] 프레임 쓰기 실패")
                        break
                
                writer.release()
                
                # 파일 크기 확인
                if os.path.exists(filepath):
                    size = os.path.getsize(filepath)
                    if size > 0:
                        print(f"  [OK] 파일 생성 성공: {size:,} bytes")
                    else:
                        print(f"  [FAIL] 파일 크기 0")
                        os.remove(filepath)
                else:
                    print(f"  [FAIL] 파일 생성 실패")
                    
            else:
                print(f"  [FAIL] VideoWriter 열기 실패")
                writer.release()
                
        except Exception as e:
            print(f"  [ERROR] 오류: {e}")
    
    print("\n=== 사용 가능한 백엔드 확인 ===")
    backends = [
        (cv2.CAP_FFMPEG, "FFMPEG"),
        (cv2.CAP_MSMF, "Media Foundation"),
        (cv2.CAP_VFW, "Video for Windows"),
        (cv2.CAP_DSHOW, "DirectShow"),
        (cv2.CAP_GSTREAMER, "GStreamer"),
    ]
    
    for backend_id, backend_name in backends:
        # 더미 VideoCapture로 백엔드 테스트
        test_cap = cv2.VideoCapture("test.mp4", backend_id)
        if test_cap.isOpened():
            print(f"  [OK] {backend_name} 사용 가능")
        else:
            print(f"  [FAIL] {backend_name} 사용 불가")
        test_cap.release()
    
    print("\n=== 테스트 완료 ===")
    print("test_recordings 폴더를 확인하세요.")

if __name__ == "__main__":
    test_video_writer()