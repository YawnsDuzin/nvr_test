#!/usr/bin/env python3
"""이미지 시퀀스 기반 녹화 모듈"""

import os
import cv2
from datetime import datetime
import threading
import time

class ImageRecorder:
    """이미지 파일로 녹화하는 클래스"""
    
    def __init__(self, camera_index: int, save_path: str):
        self.camera_index = camera_index
        self.save_path = save_path
        self.is_recording = False
        self.frame_count = 0
        self.session_id = None
        
    def start_recording(self):
        """녹화 시작"""
        self.is_recording = True
        self.frame_count = 0
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 세션별 폴더 생성
        self.session_path = os.path.join(
            self.save_path,
            f"Camera_{self.camera_index+1}_{self.session_id}"
        )
        os.makedirs(self.session_path, exist_ok=True)
        print(f"[Camera {self.camera_index+1}] 이미지 녹화 시작: {self.session_path}")
        
    def stop_recording(self):
        """녹화 중지"""
        if self.is_recording:
            self.is_recording = False
            print(f"[Camera {self.camera_index+1}] 이미지 녹화 중지: {self.frame_count} 프레임 저장됨")
            
            # 이미지를 비디오로 변환 (옵션)
            if self.frame_count > 0:
                threading.Thread(target=self.convert_to_video).start()
    
    def record_frame(self, frame):
        """프레임을 이미지 파일로 저장"""
        if not self.is_recording:
            return False
            
        try:
            # 파일명 생성 (6자리 숫자로 패딩)
            filename = os.path.join(
                self.session_path,
                f"frame_{self.frame_count:06d}.jpg"
            )
            
            # JPEG으로 저장 (품질 85)
            success = cv2.imwrite(filename, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            
            if success:
                self.frame_count += 1
                
                # 100프레임마다 상태 출력
                if self.frame_count % 100 == 0:
                    print(f"[Camera {self.camera_index+1}] {self.frame_count} 프레임 저장됨")
                
                return True
            else:
                print(f"[Camera {self.camera_index+1}] 이미지 저장 실패: {filename}")
                return False
                
        except Exception as e:
            print(f"[Camera {self.camera_index+1}] 녹화 오류: {e}")
            return False
    
    def convert_to_video(self):
        """저장된 이미지를 비디오로 변환"""
        if not self.session_path or self.frame_count == 0:
            return
            
        print(f"[Camera {self.camera_index+1}] 비디오 변환 시작...")
        
        try:
            # 첫 번째 이미지로 크기 확인
            first_image = cv2.imread(os.path.join(self.session_path, "frame_000000.jpg"))
            if first_image is None:
                print(f"[Camera {self.camera_index+1}] 이미지 읽기 실패")
                return
                
            height, width = first_image.shape[:2]
            
            # 출력 비디오 파일명
            output_file = os.path.join(
                self.save_path,
                f"Camera_{self.camera_index+1}_{self.session_id}.mp4"
            )
            
            # VideoWriter 생성 (H264 코덱 시도)
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(output_file, fourcc, 25.0, (width, height))
            
            if not out.isOpened():
                print(f"[Camera {self.camera_index+1}] VideoWriter 생성 실패")
                return
            
            # 모든 이미지를 비디오로 변환
            for i in range(self.frame_count):
                filename = os.path.join(self.session_path, f"frame_{i:06d}.jpg")
                frame = cv2.imread(filename)
                
                if frame is not None:
                    out.write(frame)
                    
                    # 진행 상황 출력 (10%마다)
                    if i % (self.frame_count // 10 + 1) == 0:
                        progress = (i / self.frame_count) * 100
                        print(f"[Camera {self.camera_index+1}] 변환 중... {progress:.0f}%")
            
            out.release()
            print(f"[Camera {self.camera_index+1}] 비디오 변환 완료: {output_file}")
            
            # 이미지 파일 삭제 (옵션)
            # self.cleanup_images()
            
        except Exception as e:
            print(f"[Camera {self.camera_index+1}] 비디오 변환 실패: {e}")
    
    def cleanup_images(self):
        """이미지 파일 삭제"""
        try:
            import shutil
            shutil.rmtree(self.session_path)
            print(f"[Camera {self.camera_index+1}] 이미지 파일 삭제 완료")
        except Exception as e:
            print(f"[Camera {self.camera_index+1}] 이미지 삭제 실패: {e}")


# 테스트용 코드
if __name__ == "__main__":
    # 테스트 프레임 생성
    test_frame = cv2.imread("test.jpg")
    if test_frame is None:
        # 테스트 이미지가 없으면 생성
        import numpy as np
        test_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    
    # 레코더 생성
    recorder = ImageRecorder(0, "./test_recordings")
    
    # 녹화 시작
    recorder.start_recording()
    
    # 100프레임 녹화
    for i in range(100):
        recorder.record_frame(test_frame)
        time.sleep(0.04)  # 25 FPS 시뮬레이션
    
    # 녹화 중지
    recorder.stop_recording()
    
    print("테스트 완료")