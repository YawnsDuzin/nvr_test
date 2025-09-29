import psutil
import platform
import time
from datetime import datetime
from typing import Dict, Optional
import os

class SystemMonitor:
    """라즈베리파이 시스템 모니터링 클래스"""
    
    def __init__(self):
        self.last_net_io = None
        self.last_disk_io = None
        self.last_time = None
        self.error_count = 0  # 연속 오류 카운터
        
    def get_cpu_usage(self) -> float:
        """CPU 사용률 (%)"""
        try:
            return psutil.cpu_percent(interval=0.1)
        except (OSError, IOError) as e:
            # 파일 디스크립터 고갈 등의 오류 처리
            print(f"[WARNING] CPU usage read failed: {e}")
            return 0.0
    
    def get_memory_usage(self) -> Dict[str, float]:
        """메모리 사용률 정보"""
        try:
            mem = psutil.virtual_memory()
            return {
                'percent': mem.percent,
                'used_gb': mem.used / (1024**3),
                'total_gb': mem.total / (1024**3),
                'available_gb': mem.available / (1024**3)
            }
        except (OSError, IOError) as e:
            print(f"[WARNING] Memory usage read failed: {e}")
            return {
                'percent': 0.0,
                'used_gb': 0.0,
                'total_gb': 0.0,
                'available_gb': 0.0
            }
    
    def get_cpu_temperature(self) -> Optional[float]:
        """CPU 온도 (라즈베리파이)"""
        try:
            # 라즈베리파이 온도 파일
            if os.path.exists('/sys/class/thermal/thermal_zone0/temp'):
                with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                    temp = float(f.read()) / 1000.0
                    return temp
            # Windows나 다른 플랫폼에서는 psutil 사용
            elif hasattr(psutil, 'sensors_temperatures'):
                temps = psutil.sensors_temperatures()
                if temps:
                    for name, entries in temps.items():
                        if entries:
                            return entries[0].current
        except:
            pass
        return None
    
    def get_disk_usage(self) -> Dict[str, any]:
        """디스크 사용률"""
        disk = psutil.disk_usage('/')
        io_counters = psutil.disk_io_counters()
        
        disk_io = {
            'percent': disk.percent,
            'total_gb': disk.total / (1024**3),
            'used_gb': disk.used / (1024**3),
            'free_gb': disk.free / (1024**3),
            'read_mb': 0,
            'write_mb': 0
        }
        
        current_time = time.time()
        
        if self.last_disk_io and self.last_time:
            time_delta = current_time - self.last_time
            if time_delta > 0:
                read_delta = (io_counters.read_bytes - self.last_disk_io.read_bytes) / (1024**2)
                write_delta = (io_counters.write_bytes - self.last_disk_io.write_bytes) / (1024**2)
                disk_io['read_mb'] = read_delta / time_delta
                disk_io['write_mb'] = write_delta / time_delta
        
        self.last_disk_io = io_counters
        
        return disk_io
    
    def get_network_io(self) -> Dict[str, float]:
        """네트워크 I/O 정보"""
        net_io = psutil.net_io_counters()
        current_time = time.time()
        
        network_stats = {
            'sent_mb': net_io.bytes_sent / (1024**2),
            'recv_mb': net_io.bytes_recv / (1024**2),
            'upload_mbps': 0,
            'download_mbps': 0
        }
        
        if self.last_net_io and self.last_time:
            time_delta = current_time - self.last_time
            if time_delta > 0:
                sent_delta = (net_io.bytes_sent - self.last_net_io.bytes_sent) / (1024**2)
                recv_delta = (net_io.bytes_recv - self.last_net_io.bytes_recv) / (1024**2)
                network_stats['upload_mbps'] = (sent_delta * 8) / time_delta  # Mbps
                network_stats['download_mbps'] = (recv_delta * 8) / time_delta  # Mbps
        
        self.last_net_io = net_io
        self.last_time = current_time
        
        return network_stats
    
    def get_all_stats(self) -> Dict[str, any]:
        """모든 시스템 정보 수집"""
        try:
            stats = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'cpu_usage': self.get_cpu_usage(),
                'memory': self.get_memory_usage(),
                'cpu_temp': self.get_cpu_temperature(),
                'disk': self.get_disk_usage(),
                'network': self.get_network_io()
            }
            self.error_count = 0  # 성공시 카운터 리셋
            return stats
        except Exception as e:
            self.error_count += 1
            print(f"[ERROR] Failed to get system stats (count: {self.error_count}): {e}")
            # 기본값 반환
            return {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'cpu_usage': 0.0,
                'memory': {'percent': 0.0, 'used_gb': 0.0, 'total_gb': 0.0, 'available_gb': 0.0},
                'cpu_temp': None,
                'disk': {'percent': 0.0, 'total_gb': 0.0, 'used_gb': 0.0, 'free_gb': 0.0, 'read_mb': 0.0, 'write_mb': 0.0},
                'network': {'sent_mb': 0.0, 'recv_mb': 0.0, 'upload_mbps': 0.0, 'download_mbps': 0.0}
            }
    
    def format_status_text(self) -> str:
        """상태바 표시용 텍스트 포맷"""
        stats = self.get_all_stats()
        
        temp_str = f"{stats['cpu_temp']:.1f}°C" if stats['cpu_temp'] else "N/A"
        
        status = (
            f"CPU: {stats['cpu_usage']:.1f}% | "
            f"MEM: {stats['memory']['percent']:.1f}% ({stats['memory']['used_gb']:.1f}/{stats['memory']['total_gb']:.1f}GB) | "
            f"TEMP: {temp_str} | "
            f"DISK: {stats['disk']['percent']:.1f}% ({stats['disk']['used_gb']:.1f}/{stats['disk']['total_gb']:.1f}GB) | "
            f"NET: ↑{stats['network']['upload_mbps']:.2f} ↓{stats['network']['download_mbps']:.2f} Mbps | "
            f"I/O: R:{stats['disk']['read_mb']:.1f} W:{stats['disk']['write_mb']:.1f} MB/s"
        )
        
        return status