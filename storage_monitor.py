#!/usr/bin/env python3
"""
NVR 저장소 관리 시스템
디스크 사용률 모니터링 및 자동 정리 기능
"""

import os
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import logging

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class StorageStatus:
    """저장소 상태 정보"""
    total_gb: float
    used_gb: float
    free_gb: float
    usage_percent: float
    recordings_path: str
    recordings_size_gb: float
    is_critical: bool  # 90% 이상
    is_warning: bool   # 80% 이상

@dataclass
class RecordingFile:
    """녹화 파일 정보"""
    filepath: str
    filename: str
    camera_name: str
    timestamp: datetime
    size_mb: float
    age_days: float
    is_protected: bool = False


class StorageMonitor:
    """저장소 모니터링 클래스"""

    def __init__(self, recordings_path: str = "./recordings"):
        self.recordings_path = Path(recordings_path)
        self.last_check_time = None
        self.last_cleanup_time = None

    def get_disk_usage(self) -> StorageStatus:
        """디스크 사용률 확인"""
        try:
            # 디스크 전체 정보
            stat = shutil.disk_usage(self.recordings_path)
            total_gb = stat.total / (1024**3)
            used_gb = stat.used / (1024**3)
            free_gb = stat.free / (1024**3)
            usage_percent = (stat.used / stat.total) * 100

            # 녹화 폴더 크기 계산
            recordings_size = self._calculate_directory_size(self.recordings_path)
            recordings_size_gb = recordings_size / (1024**3)

            # 상태 판단
            is_critical = usage_percent >= 90
            is_warning = usage_percent >= 80

            status = StorageStatus(
                total_gb=round(total_gb, 2),
                used_gb=round(used_gb, 2),
                free_gb=round(free_gb, 2),
                usage_percent=round(usage_percent, 1),
                recordings_path=str(self.recordings_path),
                recordings_size_gb=round(recordings_size_gb, 2),
                is_critical=is_critical,
                is_warning=is_warning
            )

            self.last_check_time = datetime.now()
            return status

        except Exception as e:
            logger.error(f"디스크 사용률 확인 실패: {e}")
            raise

    def _calculate_directory_size(self, path: Path) -> int:
        """디렉토리 전체 크기 계산 (바이트)"""
        total_size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(path):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    if os.path.exists(filepath):
                        total_size += os.path.getsize(filepath)
        except Exception as e:
            logger.warning(f"디렉토리 크기 계산 중 오류: {e}")
        return total_size

    def check_minimum_space(self, minimum_gb: float = 5.0) -> bool:
        """최소 여유 공간 확인"""
        status = self.get_disk_usage()
        return status.free_gb >= minimum_gb

    def get_alert_level(self) -> str:
        """경고 수준 반환"""
        status = self.get_disk_usage()
        if status.is_critical:
            return "CRITICAL"
        elif status.is_warning:
            return "WARNING"
        else:
            return "NORMAL"


class RecordingFileManager:
    """녹화 파일 관리 클래스"""

    def __init__(self, recordings_path: str = "./recordings"):
        self.recordings_path = Path(recordings_path)
        self.protected_files = set()  # 보호된 파일 목록

    def scan_recordings(self, extensions: List[str] = None) -> List[RecordingFile]:
        """녹화 파일 스캔"""
        if extensions is None:
            extensions = ['.mp4', '.mkv', '.avi']

        recording_files = []

        try:
            if not self.recordings_path.exists():
                logger.warning(f"녹화 폴더가 없음: {self.recordings_path}")
                return recording_files

            for file_path in self.recordings_path.rglob('*'):
                if file_path.is_file() and file_path.suffix.lower() in extensions:
                    recording_file = self._create_recording_file(file_path)
                    if recording_file:
                        recording_files.append(recording_file)

        except Exception as e:
            logger.error(f"파일 스캔 실패: {e}")

        # 오래된 순으로 정렬
        recording_files.sort(key=lambda x: x.timestamp)
        return recording_files

    def _create_recording_file(self, file_path: Path) -> Optional[RecordingFile]:
        """RecordingFile 객체 생성"""
        try:
            stat = file_path.stat()

            # 파일명에서 카메라 정보 추출 (예: Camera_1_20250126_120000.mp4)
            filename = file_path.name
            parts = filename.split('_')
            camera_name = '_'.join(parts[:2]) if len(parts) >= 2 else "Unknown"

            # 파일 생성 시간
            timestamp = datetime.fromtimestamp(stat.st_mtime)
            age_days = (datetime.now() - timestamp).total_seconds() / (24 * 3600)

            # 보호 여부 확인
            is_protected = str(file_path) in self.protected_files

            return RecordingFile(
                filepath=str(file_path),
                filename=filename,
                camera_name=camera_name,
                timestamp=timestamp,
                size_mb=stat.st_size / (1024 * 1024),
                age_days=round(age_days, 2),
                is_protected=is_protected
            )
        except Exception as e:
            logger.warning(f"파일 정보 읽기 실패 {file_path}: {e}")
            return None

    def get_oldest_files(self, count: int = 10,
                        exclude_recent_hours: int = 24) -> List[RecordingFile]:
        """가장 오래된 파일 목록 반환"""
        all_files = self.scan_recordings()

        # 최근 N시간 내 파일 제외
        cutoff_time = datetime.now() - timedelta(hours=exclude_recent_hours)
        eligible_files = [
            f for f in all_files
            if f.timestamp < cutoff_time and not f.is_protected
        ]

        return eligible_files[:count]

    def get_deletable_files(self, target_size_gb: float,
                           exclude_recent_hours: int = 24) -> List[RecordingFile]:
        """삭제할 파일 목록 계산 (목표 크기만큼)"""
        all_files = self.scan_recordings()

        # 최근 파일 제외
        cutoff_time = datetime.now() - timedelta(hours=exclude_recent_hours)
        eligible_files = [
            f for f in all_files
            if f.timestamp < cutoff_time and not f.is_protected
        ]

        # 오래된 순으로 정렬
        eligible_files.sort(key=lambda x: x.timestamp)

        # 목표 크기만큼 선택
        selected_files = []
        total_size_gb = 0

        for file in eligible_files:
            selected_files.append(file)
            total_size_gb += file.size_mb / 1024

            if total_size_gb >= target_size_gb:
                break

        return selected_files

    def protect_file(self, filepath: str):
        """파일 보호 설정"""
        self.protected_files.add(filepath)

    def unprotect_file(self, filepath: str):
        """파일 보호 해제"""
        self.protected_files.discard(filepath)


class StorageCleanup:
    """저장소 정리 실행 클래스"""

    def __init__(self, storage_monitor: StorageMonitor,
                 file_manager: RecordingFileManager):
        self.storage_monitor = storage_monitor
        self.file_manager = file_manager
        self.deleted_files = []
        self.failed_files = []

    def execute_cleanup(self,
                        threshold_percent: float = 85,
                        target_percent: float = 70,
                        minimum_free_gb: float = 10,
                        batch_size: int = 10,
                        dry_run: bool = False) -> Dict:
        """저장소 정리 실행"""

        logger.info("저장소 정리 시작...")

        # 현재 상태 확인
        status = self.storage_monitor.get_disk_usage()
        logger.info(f"현재 디스크 사용률: {status.usage_percent}%")

        # 정리 필요 여부 확인
        if status.usage_percent < threshold_percent and status.free_gb >= minimum_free_gb:
            logger.info("정리가 필요하지 않음")
            return {
                'executed': False,
                'reason': 'Threshold not reached',
                'current_usage': status.usage_percent
            }

        # 삭제할 크기 계산
        target_free_gb = status.total_gb * (100 - target_percent) / 100
        size_to_free_gb = max(0, target_free_gb - status.free_gb)

        # 최소 여유 공간 확보를 위한 추가 계산
        if status.free_gb < minimum_free_gb:
            size_to_free_gb = max(size_to_free_gb, minimum_free_gb - status.free_gb)

        logger.info(f"삭제 목표: {size_to_free_gb:.2f} GB")

        # 삭제할 파일 선택
        files_to_delete = self.file_manager.get_deletable_files(
            target_size_gb=size_to_free_gb,
            exclude_recent_hours=24
        )

        if not files_to_delete:
            logger.warning("삭제할 파일이 없음")
            return {
                'executed': False,
                'reason': 'No deletable files',
                'current_usage': status.usage_percent
            }

        # 삭제 실행
        self.deleted_files = []
        self.failed_files = []
        total_deleted_mb = 0

        for i, file in enumerate(files_to_delete):
            if i >= batch_size:  # 배치 크기 제한
                break

            if dry_run:
                logger.info(f"[DRY RUN] 삭제 예정: {file.filename} ({file.size_mb:.2f} MB)")
                self.deleted_files.append(file)
                total_deleted_mb += file.size_mb
            else:
                success = self._delete_file(file)
                if success:
                    self.deleted_files.append(file)
                    total_deleted_mb += file.size_mb
                else:
                    self.failed_files.append(file)

        # 결과 확인
        new_status = self.storage_monitor.get_disk_usage()

        result = {
            'executed': True,
            'dry_run': dry_run,
            'deleted_count': len(self.deleted_files),
            'failed_count': len(self.failed_files),
            'deleted_size_mb': round(total_deleted_mb, 2),
            'deleted_size_gb': round(total_deleted_mb / 1024, 2),
            'previous_usage': status.usage_percent,
            'current_usage': new_status.usage_percent,
            'deleted_files': [f.filename for f in self.deleted_files],
            'failed_files': [f.filename for f in self.failed_files]
        }

        logger.info(f"정리 완료: {result['deleted_count']}개 파일 삭제 "
                   f"({result['deleted_size_gb']} GB)")
        logger.info(f"사용률 변화: {result['previous_usage']:.1f}% → "
                   f"{result['current_usage']:.1f}%")

        return result

    def _delete_file(self, file: RecordingFile) -> bool:
        """파일 삭제"""
        try:
            file_path = Path(file.filepath)
            if file_path.exists():
                file_path.unlink()
                logger.info(f"삭제됨: {file.filename} ({file.size_mb:.2f} MB, "
                          f"{file.age_days:.1f}일 경과)")
                return True
            else:
                logger.warning(f"파일이 존재하지 않음: {file.filepath}")
                return False
        except Exception as e:
            logger.error(f"파일 삭제 실패 {file.filepath}: {e}")
            return False

    def get_cleanup_summary(self) -> Dict:
        """정리 요약 정보"""
        return {
            'total_deleted': len(self.deleted_files),
            'total_failed': len(self.failed_files),
            'total_size_mb': sum(f.size_mb for f in self.deleted_files),
            'oldest_deleted': min(self.deleted_files, key=lambda x: x.timestamp).filename
                             if self.deleted_files else None,
            'newest_deleted': max(self.deleted_files, key=lambda x: x.timestamp).filename
                             if self.deleted_files else None
        }


class StorageManager:
    """통합 저장소 관리자"""

    def __init__(self, recordings_path: str = "./recordings",
                 config: Dict = None):
        self.recordings_path = recordings_path
        self.monitor = StorageMonitor(recordings_path)
        self.file_manager = RecordingFileManager(recordings_path)
        self.cleanup = StorageCleanup(self.monitor, self.file_manager)

        # 기본 설정
        self.config = config or {
            'enabled': True,
            'check_interval_minutes': 30,
            'threshold_percent': 85,
            'target_percent': 70,
            'minimum_free_gb': 10,
            'batch_size': 10,
            'exclude_recent_hours': 24
        }

        self.last_check_time = None
        self.last_cleanup_time = None

    def check_and_cleanup(self, force: bool = False) -> Dict:
        """상태 확인 및 필요시 정리"""

        # 강제 실행이 아니면 인터벌 확인
        if not force and self.last_check_time:
            elapsed = (datetime.now() - self.last_check_time).total_seconds() / 60
            if elapsed < self.config['check_interval_minutes']:
                return {'skipped': True, 'reason': 'Check interval not reached'}

        self.last_check_time = datetime.now()

        # 상태 확인
        status = self.monitor.get_disk_usage()

        # 정리 실행 여부 결정
        needs_cleanup = (
            status.usage_percent >= self.config['threshold_percent'] or
            status.free_gb < self.config['minimum_free_gb']
        )

        result = {
            'timestamp': datetime.now().isoformat(),
            'status': {
                'usage_percent': status.usage_percent,
                'free_gb': status.free_gb,
                'alert_level': self.monitor.get_alert_level()
            }
        }

        if needs_cleanup:
            logger.info("저장소 정리 필요함")
            cleanup_result = self.cleanup.execute_cleanup(
                threshold_percent=self.config['threshold_percent'],
                target_percent=self.config['target_percent'],
                minimum_free_gb=self.config['minimum_free_gb'],
                batch_size=self.config['batch_size']
            )
            result['cleanup'] = cleanup_result
            self.last_cleanup_time = datetime.now()
        else:
            result['cleanup'] = {'executed': False, 'reason': 'Not needed'}

        return result

    def get_statistics(self) -> Dict:
        """통계 정보 반환"""
        status = self.monitor.get_disk_usage()
        files = self.file_manager.scan_recordings()

        # 카메라별 통계
        camera_stats = {}
        for file in files:
            if file.camera_name not in camera_stats:
                camera_stats[file.camera_name] = {
                    'count': 0,
                    'size_gb': 0,
                    'oldest': file.timestamp,
                    'newest': file.timestamp
                }

            stats = camera_stats[file.camera_name]
            stats['count'] += 1
            stats['size_gb'] += file.size_mb / 1024
            stats['oldest'] = min(stats['oldest'], file.timestamp)
            stats['newest'] = max(stats['newest'], file.timestamp)

        # GB 단위 반올림
        for stats in camera_stats.values():
            stats['size_gb'] = round(stats['size_gb'], 2)

        return {
            'disk': {
                'total_gb': status.total_gb,
                'used_gb': status.used_gb,
                'free_gb': status.free_gb,
                'usage_percent': status.usage_percent,
                'recordings_size_gb': status.recordings_size_gb
            },
            'files': {
                'total_count': len(files),
                'total_size_gb': round(sum(f.size_mb for f in files) / 1024, 2),
                'oldest_file': min(files, key=lambda x: x.timestamp).filename if files else None,
                'newest_file': max(files, key=lambda x: x.timestamp).filename if files else None
            },
            'cameras': camera_stats,
            'last_check': self.last_check_time.isoformat() if self.last_check_time else None,
            'last_cleanup': self.last_cleanup_time.isoformat() if self.last_cleanup_time else None
        }


if __name__ == "__main__":
    # 테스트 코드
    manager = StorageManager("./recordings")

    print("=== 저장소 상태 ===")
    stats = manager.get_statistics()
    print(f"디스크 사용률: {stats['disk']['usage_percent']}%")
    print(f"여유 공간: {stats['disk']['free_gb']} GB")
    print(f"녹화 파일: {stats['files']['total_count']}개 ({stats['files']['total_size_gb']} GB)")

    print("\n=== 정리 테스트 (Dry Run) ===")
    cleanup = StorageCleanup(manager.monitor, manager.file_manager)
    result = cleanup.execute_cleanup(
        threshold_percent=0,  # 강제 실행
        dry_run=True
    )

    if result['executed']:
        print(f"삭제 예정: {result['deleted_count']}개 파일 ({result['deleted_size_gb']} GB)")
        for filename in result['deleted_files'][:5]:
            print(f"  - {filename}")