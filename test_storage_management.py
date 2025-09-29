#!/usr/bin/env python3
"""
저장소 관리 시스템 테스트 스크립트
"""

import os
import sys
import time
import shutil
from datetime import datetime, timedelta
from pathlib import Path

# 상위 디렉토리 경로 추가
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from storage_monitor import (
    StorageMonitor, RecordingFileManager,
    StorageCleanup, StorageManager
)

def create_test_files(path: str, count: int = 20, size_mb: float = 100):
    """테스트용 더미 파일 생성"""
    recordings_path = Path(path)
    recordings_path.mkdir(parents=True, exist_ok=True)

    print(f"\n📁 테스트 파일 생성 중...")
    created_files = []

    for i in range(count):
        # 시간차를 두고 파일 생성 (오래된 파일 시뮬레이션)
        days_ago = i * 2  # 2일씩 차이
        timestamp = (datetime.now() - timedelta(days=days_ago)).strftime("%Y%m%d_%H%M%S")

        # 카메라별 파일 생성
        camera_num = (i % 4) + 1
        filename = f"Camera_{camera_num}_{timestamp}.mp4"
        filepath = recordings_path / filename

        # 더미 파일 생성 (실제 크기)
        with open(filepath, 'wb') as f:
            # size_mb MB 크기의 파일 생성
            f.write(b'0' * int(size_mb * 1024 * 1024))

        # 파일 수정 시간 변경 (과거로)
        mod_time = time.time() - (days_ago * 24 * 3600)
        os.utime(filepath, (mod_time, mod_time))

        created_files.append(filename)
        print(f"  ✅ 생성: {filename} ({size_mb}MB, {days_ago}일 전)")

    print(f"총 {len(created_files)}개 파일 생성 완료")
    return created_files

def test_storage_monitor():
    """StorageMonitor 테스트"""
    print("\n" + "="*60)
    print("1. StorageMonitor 테스트")
    print("="*60)

    monitor = StorageMonitor("./test_recordings")
    status = monitor.get_disk_usage()

    print(f"📊 디스크 상태:")
    print(f"  - 전체: {status.total_gb} GB")
    print(f"  - 사용: {status.used_gb} GB ({status.usage_percent}%)")
    print(f"  - 여유: {status.free_gb} GB")
    print(f"  - 녹화 폴더: {status.recordings_size_gb} GB")
    print(f"  - 경고 수준: {monitor.get_alert_level()}")

    # 최소 공간 체크
    has_min_space = monitor.check_minimum_space(5.0)
    print(f"  - 최소 5GB 여유 공간: {'✅ 충족' if has_min_space else '❌ 부족'}")

    return status

def test_file_manager():
    """RecordingFileManager 테스트"""
    print("\n" + "="*60)
    print("2. RecordingFileManager 테스트")
    print("="*60)

    manager = RecordingFileManager("./test_recordings")

    # 파일 스캔
    files = manager.scan_recordings()
    print(f"\n📂 녹화 파일 스캔 결과: {len(files)}개")

    # 상위 5개 파일 정보
    print("\n가장 오래된 파일 5개:")
    for file in files[:5]:
        print(f"  - {file.filename}")
        print(f"    크기: {file.size_mb:.2f} MB")
        print(f"    나이: {file.age_days:.1f}일")
        print(f"    날짜: {file.timestamp.strftime('%Y-%m-%d %H:%M')}")

    # 삭제 가능 파일 확인
    deletable = manager.get_deletable_files(
        target_size_gb=0.5,  # 500MB
        exclude_recent_hours=24
    )
    print(f"\n🗑️ 삭제 가능한 파일: {len(deletable)}개")
    total_size = sum(f.size_mb for f in deletable) / 1024
    print(f"  총 크기: {total_size:.2f} GB")

    return files

def test_cleanup(dry_run: bool = True):
    """StorageCleanup 테스트"""
    print("\n" + "="*60)
    print(f"3. StorageCleanup 테스트 {'(DRY RUN)' if dry_run else '(실제 삭제)'}")
    print("="*60)

    monitor = StorageMonitor("./test_recordings")
    file_manager = RecordingFileManager("./test_recordings")
    cleanup = StorageCleanup(monitor, file_manager)

    # 정리 실행 (테스트이므로 낮은 임계값 사용)
    result = cleanup.execute_cleanup(
        threshold_percent=0,  # 강제 실행
        target_percent=50,     # 50%까지 정리
        minimum_free_gb=0,
        batch_size=5,         # 5개씩 삭제
        dry_run=dry_run
    )

    if result['executed']:
        print(f"\n🧹 정리 결과:")
        print(f"  - 삭제{'예정' if dry_run else '완료'}: {result['deleted_count']}개 파일")
        print(f"  - 확보{'예정' if dry_run else '완료'} 공간: {result['deleted_size_gb']:.2f} GB")
        print(f"  - 사용률: {result['previous_usage']:.1f}% → {result['current_usage']:.1f}%")

        if result['deleted_files']:
            print(f"\n삭제{'예정' if dry_run else '된'} 파일:")
            for filename in result['deleted_files'][:5]:
                print(f"  - {filename}")
    else:
        print(f"정리가 필요하지 않음: {result.get('reason')}")

    return result

def test_storage_manager():
    """통합 StorageManager 테스트"""
    print("\n" + "="*60)
    print("4. StorageManager 통합 테스트")
    print("="*60)

    config = {
        'enabled': True,
        'check_interval_minutes': 1,  # 테스트용 짧은 간격
        'threshold_percent': 85,
        'target_percent': 70,
        'minimum_free_gb': 5,
        'batch_size': 5,
        'exclude_recent_hours': 24
    }

    manager = StorageManager("./test_recordings", config)

    # 통계 정보
    stats = manager.get_statistics()

    print("\n📊 저장소 통계:")
    print(f"  디스크 사용: {stats['disk']['usage_percent']:.1f}%")
    print(f"  녹화 파일: {stats['files']['total_count']}개")
    print(f"  총 크기: {stats['files']['total_size_gb']:.2f} GB")

    if stats['files']['oldest_file']:
        print(f"  가장 오래된: {stats['files']['oldest_file']}")
        print(f"  가장 최근: {stats['files']['newest_file']}")

    # 카메라별 통계
    if stats['cameras']:
        print("\n📹 카메라별 통계:")
        for cam_name, cam_stats in stats['cameras'].items():
            print(f"  {cam_name}:")
            print(f"    - 파일: {cam_stats['count']}개")
            print(f"    - 크기: {cam_stats['size_gb']:.2f} GB")

    # 자동 정리 테스트
    print("\n🔄 자동 정리 체크...")
    result = manager.check_and_cleanup(force=True)

    if result.get('cleanup', {}).get('executed'):
        print("  ✅ 자동 정리 실행됨")
    else:
        print(f"  ℹ️ 정리 불필요: {result.get('cleanup', {}).get('reason')}")

    return stats

def cleanup_test_files():
    """테스트 파일 정리"""
    test_dir = Path("./test_recordings")
    if test_dir.exists():
        print(f"\n🧹 테스트 디렉토리 정리 중...")
        shutil.rmtree(test_dir)
        print("  ✅ 정리 완료")

def main():
    """메인 테스트 실행"""
    print("🚀 NVR 저장소 관리 시스템 테스트 시작")
    print("="*60)

    try:
        # 1. 테스트 환경 준비
        print("\n준비: 테스트 파일 생성")
        cleanup_test_files()  # 기존 파일 정리
        create_test_files("./test_recordings", count=20, size_mb=50)

        # 2. 각 모듈 테스트
        status = test_storage_monitor()
        files = test_file_manager()

        # 3. 정리 테스트 (Dry Run)
        cleanup_result = test_cleanup(dry_run=True)

        # 4. 통합 테스트
        stats = test_storage_manager()

        # 5. 실제 삭제 테스트 (옵션)
        print("\n" + "="*60)
        response = input("실제 파일 삭제를 테스트하시겠습니까? (y/N): ")
        if response.lower() == 'y':
            test_cleanup(dry_run=False)
            print("\n삭제 후 상태:")
            test_storage_monitor()

    except Exception as e:
        print(f"\n❌ 테스트 중 오류 발생: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 6. 정리
        print("\n" + "="*60)
        response = input("테스트 파일을 삭제하시겠습니까? (Y/n): ")
        if response.lower() != 'n':
            cleanup_test_files()

    print("\n✅ 테스트 완료!")

if __name__ == "__main__":
    main()