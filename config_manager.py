import json
import os
from typing import Dict, List, Any
from dataclasses import dataclass, asdict, field
from datetime import datetime

@dataclass
class CameraConfig:
    """카메라 설정 데이터 클래스"""
    enabled: bool = False
    rtsp_url: str = ""
    name: str = ""
    recording: bool = False
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict):
        return cls(**data)

@dataclass
class NVRConfig:
    """NVR 전체 설정 데이터 클래스"""
    cameras: List[CameraConfig] = field(default_factory=lambda: [
        CameraConfig(name="Camera 1"),
        CameraConfig(name="Camera 2"),
        CameraConfig(name="Camera 3"),
        CameraConfig(name="Camera 4")
    ])
    video_save_path: str = "./recordings"
    video_segment_minutes: int = 10
    buffer_size: int = 1024  # 버퍼 크기 (KB)
    reconnect_interval: int = 5  # 재연결 간격 (초)
    max_reconnect_attempts: int = 10  # 최대 재연결 시도
    fps_limit: int = 30  # FPS 제한
    resolution: str = "1920x1080"  # 기본 해상도
    codec: str = "h264"  # 비디오 코덱
    bitrate: int = 2000  # 비트레이트 (kbps)
    gstreamer_pipeline_type: str = "hardware"  # hardware/software
    recording_format: str = "mp4"  # mp4/avi/mkv
    motion_detection: bool = False  # 모션 감지
    motion_sensitivity: int = 50  # 모션 감지 민감도 (0-100)
    pre_record_seconds: int = 5  # 이벤트 전 녹화 시간
    post_record_seconds: int = 10  # 이벤트 후 녹화 시간

    # 저장소 관리 설정
    storage_management_enabled: bool = True  # 자동 저장소 관리 활성화
    storage_check_interval_minutes: int = 30  # 저장소 확인 주기 (분)
    storage_threshold_percent: float = 85  # 정리 시작 임계치 (%)
    storage_target_percent: float = 70  # 목표 사용률 (%)
    storage_minimum_free_gb: float = 10  # 최소 여유 공간 (GB)
    storage_cleanup_batch_size: int = 10  # 한 번에 삭제할 파일 수
    storage_protect_recent_hours: int = 24  # 최근 N시간 파일 보호
    
    def to_dict(self):
        data = asdict(self)
        data['cameras'] = [cam.to_dict() for cam in self.cameras]
        return data
    
    @classmethod
    def from_dict(cls, data: Dict):
        cameras_data = data.pop('cameras', [])
        cameras = [CameraConfig.from_dict(cam) for cam in cameras_data]
        return cls(cameras=cameras, **data)

class ConfigManager:
    """설정 관리 클래스"""
    
    def __init__(self, config_file: str = "nvr_config.json"):
        self.config_file = config_file
        self.config = self.load_config()
        
    def load_config(self) -> NVRConfig:
        """설정 파일 로드"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return NVRConfig.from_dict(data)
            except Exception as e:
                print(f"설정 파일 로드 실패: {e}")
                return NVRConfig()
        else:
            # 기본 설정으로 새 파일 생성
            config = NVRConfig()
            self.save_config(config)
            return config
    
    def save_config(self, config: NVRConfig = None):
        """설정 파일 저장"""
        if config:
            self.config = config
        
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config.to_dict(), f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"설정 파일 저장 실패: {e}")
            return False
    
    def update_camera(self, index: int, camera_config: CameraConfig):
        """카메라 설정 업데이트"""
        if 0 <= index < len(self.config.cameras):
            self.config.cameras[index] = camera_config
            self.save_config()
    
    def get_camera(self, index: int) -> CameraConfig:
        """카메라 설정 가져오기"""
        if 0 <= index < len(self.config.cameras):
            return self.config.cameras[index]
        return None
    
    def get_active_cameras(self) -> List[tuple]:
        """활성화된 카메라 목록 반환"""
        active = []
        for i, cam in enumerate(self.config.cameras):
            if cam.enabled and cam.rtsp_url:
                active.append((i, cam))
        return active
    
    def ensure_recording_directory(self):
        """녹화 디렉토리 생성"""
        if not os.path.exists(self.config.video_save_path):
            os.makedirs(self.config.video_save_path, exist_ok=True)
    
    def get_recording_filename(self, camera_index: int) -> str:
        """녹화 파일명 생성"""
        self.ensure_recording_directory()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        camera_name = self.config.cameras[camera_index].name.replace(" ", "_")
        ext = self.config.recording_format
        return os.path.join(
            self.config.video_save_path,
            f"{camera_name}_{timestamp}.{ext}"
        )