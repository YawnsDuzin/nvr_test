import sys
import os
import platform

# Windows DLL 경로 추가
#  - 목적: Windows에서 GStreamer DLL 파일을 찾을 수 있도록 경로 추가
#  - 왜 필요한가?: Windows는 Linux와 달리 GStreamer 라이브러리를 자동으로 못 찾음
if platform.system() == 'Windows':
    # GStreamer 경로 추가 (설치 경로에 맞게 수정)
    gst_path = r'C:\gstreamer\1.0\msvc_x86_64\bin'
    if os.path.exists(gst_path):
        os.add_dll_directory(gst_path)
        os.environ['PATH'] = gst_path + os.pathsep + os.environ['PATH']

import gi
gi.require_version('Gst', '1.0')                # GStreamer 1.0 버전 사용 명시
gi.require_version('GstVideo', '1.0')
from gi.repository import Gst, GstVideo, GLib

# GStreamer 디버깅 활성화 (필요시 주석 해제)
# os.environ['GST_DEBUG'] = '3'  # 0=none, 1=ERROR, 2=WARNING, 3=INFO, 4=DEBUG
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QPushButton, QLabel, QGroupBox, QToolBar, QStatusBar,
    QMessageBox, QSizePolicy, QFormLayout, QDialog, QTabWidget,
    QCheckBox, QLineEdit, QSpinBox, QComboBox, QScrollArea,
    QFileDialog, QAction, QSlider
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QIcon
from datetime import datetime
import time
from config_manager import ConfigManager, CameraConfig
from system_monitor import SystemMonitor
from platform_utils import get_optimal_pipeline_elements, get_platform_info
from storage_monitor import StorageManager

# GStreamer 초기화 (필수!)
#  - 중요: Gst.init()을 호출하지 않으면 GStreamer가 작동하지 않음
#  - gi: GObject Introspection - Python에서 C 라이브러리 사용 가능하게 함
Gst.init(None)

# X11 스레드 안전성을 위한 설정 (라즈베리파이)
if platform.system() == 'Linux':
    try:
        from gi.repository import GObject
        GObject.threads_init()
    except:
        pass

class GStreamerPipeline(QObject):
    """GStreamer 파이프라인 관리 클래스"""
    
    frameReady = pyqtSignal(object, int)
    statusUpdate = pyqtSignal(str, int)
    
    def __init__(self, camera_index: int, config: CameraConfig, widget, save_path: str, segment_minutes: int):
        super().__init__()
        self.camera_index = camera_index
        self.config = config
        self.widget = widget
        self.save_path = save_path
        self.segment_minutes = segment_minutes

        self.pipeline = None                        # GStreamer 파이프라인 객체 (pipeline: 비디오 처리 흐름을 담는 컨테이너)
        self.is_recording = False                   # 녹화 상태
        self.filesink = None
        self.last_segment_time = None
        self.recording_branch = None
        self.recording_timer = None
        self.hardware_failed = False                # 하드웨어 가속 실패 플래그 (hardware_failed: 하드웨어 디코더 실패 시 소프트웨어로 자동 전환용)
        
    def create_pipeline(self):
        """GStreamer 파이프라인 생성"""
        try:
            # 파이프라인 문자열 생성
            if self.is_hardware_accelerated() and not self.hardware_failed:
                # 하드웨어 가속 파이프라인 시도 (이전에 실패하지 않은 경우)
                pipeline_str = self.create_hardware_pipeline()
                try:
                    # 먼저 하드웨어 파이프라인 시도
                    self.pipeline = Gst.parse_launch(pipeline_str)
                    print(f"[DEBUG] Camera {self.camera_index}: 하드웨어 가속 파이프라인 생성 성공")
                except Exception as hw_error:
                    # 하드웨어 실패 시 소프트웨어로 폴백
                    print(f"[WARNING] Camera {self.camera_index}: 하드웨어 가속 실패, 소프트웨어로 폴백: {hw_error}")
                    self.hardware_failed = True  # 다음에는 시도하지 않음
                    pipeline_str = self.create_software_pipeline()
                    self.pipeline = Gst.parse_launch(pipeline_str)
            else:
                # 소프트웨어 파이프라인
                pipeline_str = self.create_software_pipeline()

                # 문자열 → 파이프라인 객체 변환
                self.pipeline = Gst.parse_launch(pipeline_str)
            
            # 메시지 버스 설정
            #   - 버스: 파이프라인에서 발생하는 모든 이벤트 전달
            #   - 비동기 처리: 메인 스레드 블로킹 없이 메시지 처리
            bus = self.pipeline.get_bus()
            bus.add_signal_watch()
            bus.connect("message", self.on_message)
            
            # sync 메시지 핸들러 설정 (window handle 처리용)
            bus.enable_sync_message_emission()
            bus.connect("sync-message::element", self.on_sync_message)
            
            # 비디오 위젯에 연결 - sync-message 핸들러에서 처리하도록 변경
            # window handle은 파이프라인이 PLAYING 상태가 될 때 설정됨
            
            return True
            
        except Exception as e:
            self.statusUpdate.emit(f"파이프라인 생성 실패: {str(e)}", self.camera_index)
            return False
    
    def is_hardware_accelerated(self):
        """하드웨어 가속 가능 여부 확인"""
        config = get_optimal_pipeline_elements()
        return config.get('hardware_accelerated', False)
    
    def create_software_pipeline(self):
        """소프트웨어 디코딩 파이프라인"""
        config = get_optimal_pipeline_elements()
        # decodebin 사용으로 변경 - 자동으로 적절한 디코더 선택
        encoder = config.get('encoder', 'x264enc')
        videosink = config.get('videosink', 'autovideosink')
        
        # 녹화 기능이 포함된 파이프라인
        if self.config.recording:
            # 초기 녹화 파일 경로 생성
            os.makedirs(self.save_path, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            # 설정에서 파일 형식 가져오기
            recording_format = getattr(self.config_manager.config, 'recording_format', 'mp4') if hasattr(self, 'config_manager') else 'mp4'
            initial_filename = os.path.join(
                self.save_path,
                f"{self.config.name.replace(' ', '_')}_{timestamp}.{recording_format}"
            )
            
            # decodebin 사용으로 자동 디코더 선택
            # H264 스트림 직접 복사 (재인코딩 없음 - CPU 부하 최소)
            # 1. rtspsrc: CCTV에서 RTSP 스트림 수신
            #     - location: RTSP URL (rtsp://admin:pass@192.168.0.100)
            #     - latency=200: 200ms 버퍼 (네트워크 지연 대응)
            #     - protocols=tcp: TCP 사용 (안정적)
            # 2. queue: 버퍼 역할
            #     - max-size-buffers=200: 최대 200개 프레임 저장
            #     - 앞뒤 요소 속도 차이 흡수
            # 3. rtph264depay: RTP 패킷에서 H.264 추출
            #     - RTSP는 RTP로 전송되므로 필수
            # 4. h264parse: H.264 스트림 정리
            #     - 프레임 경계 식별
            #     - 디코더가 이해할 수 있게 정리
            # 5. tee: 스트림 분기
            #     - 하나의 입력 → 여러 출력
            #     - 디스플레이와 녹화 동시 처리
            # 6. decodebin: 자동 디코더 선택
            #     - 라즈베리파이: v4l2h264dec 우선
            #     - PC: avdec_h264 사용
            #     - 실패 시 자동으로 다른 디코더 시도
            # 7. videoconvert: 색공간 변환
            #     - YUV → RGB (화면 표시용)
            #     - 디코더와 디스플레이 형식 맞춤
            # 8. videoscale: 비디오 스케일링
            #     - add-borders=false: 검은 테두리 없이 전체 화면 채움
            # 9. videosink: 화면 출력
            #     - sync=false: 실시간 재생 (버퍼링 최소화)
            #     - force-aspect-ratio=false: 위젯 크기에 맞춰 전체 표시

            # =======================================================================
            # 💡 핵심 개념 - 파이프라인:
            # [RTSP 소스] → [큐] → [디페이로더] → [파서] → [티] → [디코더] → [화면]
            #                                                 └→ [녹화]
            # =======================================================================

            # 📊 데이터 흐름 다이어그램

            # [IP 카메라]
            #     ↓ RTSP
            # [rtspsrc] ← 네트워크 수신
            #     ↓ RTP 패킷
            # [rtph264depay] ← RTP 헤더 제거
            #     ↓ H.264 스트림
            # [h264parse] ← 프레임 정리
            #     ↓
            # [tee] ← 스트림 분기
            #     ├→ [decodebin] → [videoconvert] → [화면 표시]
            #     └→ [mp4mux] → [filesink] → [파일 저장]

            # =======================================================================
            
            # splitmuxsink 사용: 자동 세그먼트 및 정상 종료 보장
            # max-size-time: 세그먼트 크기 (나노초 단위)
            segment_duration_ns = self.segment_minutes * 60 * 1000000000  # 분을 나노초로 변환

            # 파일 형식에 따른 muxer 선택
            recording_format = getattr(self.config_manager.config, 'recording_format', 'mkv') if hasattr(self, 'config_manager') else 'mkv'

            if recording_format == 'mkv':
                # MKV: 가장 안정적, 비정상 종료에도 재생 가능
                muxer = 'matroskamux streamable=true'
            elif recording_format == 'avi':
                muxer = 'avimux'
            else:  # mp4
                muxer = 'mp4mux streamable=true faststart=true'

            # splitmuxsink는 %05d 패턴으로 자동 파일명 생성
            # 예: Camera_1_20250126_120000_00000.mp4, Camera_1_20250126_120000_00001.mp4
            location_pattern = initial_filename.rsplit('.', 1)[0] + '_%05d.' + recording_format

            pipeline = f"""
                rtspsrc location={self.config.rtsp_url} latency=200 protocols=tcp !
                queue max-size-buffers=200 max-size-time=0 max-size-bytes=0 !
                rtph264depay ! h264parse config-interval=-1 !
                tee name=t !
                queue ! decodebin ! videoconvert ! videoscale add-borders=false !
                {videosink} name=videosink sync=false force-aspect-ratio=false
                t. ! queue ! splitmuxsink name=splitmux
                    location="{location_pattern}"
                    max-size-time={segment_duration_ns}
                    muxer="{muxer}"
            """
            
            print(f"[DEBUG] Initial recording file: {initial_filename}")
        else:
            # 디스플레이만 - decodebin 사용
            pipeline = f"""
                rtspsrc location={self.config.rtsp_url} latency=200 protocols=tcp ! 
                queue max-size-buffers=200 max-size-time=0 max-size-bytes=0 ! 
                rtph264depay ! h264parse ! 
                decodebin ! 
                videoconvert ! 
                videoscale add-borders=false ! 
                {videosink} name=videosink sync=false force-aspect-ratio=false
            """
        
        print(f"[DEBUG] Software pipeline: {pipeline}")
        return pipeline
    
    def create_hardware_pipeline(self):
        """하드웨어 가속 파이프라인 (라즈베리파이)"""
        config = get_optimal_pipeline_elements()
        # decodebin으로 변경 - 자동으로 적절한 디코더 선택
        # decoder = config.get('decoder', 'v4l2h264dec')  # v4l2 우선, omx 대체
        encoder = config.get('encoder', 'v4l2h264enc')
        videosink = config.get('videosink', 'autovideosink')
        
        # glimagesink 문제 회피 - ximagesink 또는 xvimagesink 사용
        if videosink == 'glimagesink':
            # glimagesink는 다중 카메라에서 X11 동시성 문제 발생
            videosink = 'ximagesink'
        
        # decodebin 사용 - 자동으로 최적의 디코더 선택
        print(f"[INFO] Camera {self.camera_index}: decodebin 사용 - 자동 디코더 선택")
        
        # 녹화 기능이 포함된 파이프라인
        if self.config.recording:
            # 초기 녹화 파일 경로 생성
            os.makedirs(self.save_path, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            # 설정에서 파일 형식 가져오기
            recording_format = getattr(self.config_manager.config, 'recording_format', 'mp4') if hasattr(self, 'config_manager') else 'mp4'
            initial_filename = os.path.join(
                self.save_path,
                f"{self.config.name.replace(' ', '_')}_{timestamp}.{recording_format}"
            )
            
            # splitmuxsink로 자동 세그먼트 및 정상 종료
            segment_duration_ns = self.segment_minutes * 60 * 1000000000

            # 파일 형식에 따른 muxer 선택
            recording_format = getattr(self.config_manager.config, 'recording_format', 'mkv') if hasattr(self, 'config_manager') else 'mkv'

            if recording_format == 'mkv':
                muxer = 'matroskamux streamable=true'
            elif recording_format == 'avi':
                muxer = 'avimux'
            else:
                muxer = 'mp4mux streamable=true faststart=true'

            # 자동 파일명 패턴
            location_pattern = initial_filename.rsplit('.', 1)[0] + '_%05d.' + recording_format

            pipeline = f"""
                rtspsrc location={self.config.rtsp_url} latency=200 protocols=tcp !
                queue max-size-buffers=200 max-size-time=0 max-size-bytes=0 !
                rtph264depay ! h264parse config-interval=-1 !
                tee name=t !
                queue ! decodebin ! videoconvert ! videoscale add-borders=false !
                {videosink} name=videosink sync=false force-aspect-ratio=false
                t. ! queue ! splitmuxsink name=splitmux
                    location="{location_pattern}"
                    max-size-time={segment_duration_ns}
                    muxer="{muxer}"
            """
            
            print(f"[DEBUG] Initial recording file: {initial_filename}")
        else:
            # 디스플레이만 - decodebin 사용으로 자동 디코더 선택
            pipeline = f"""
                rtspsrc location={self.config.rtsp_url} latency=200 protocols=tcp ! 
                queue max-size-buffers=200 max-size-time=0 max-size-bytes=0 ! 
                rtph264depay ! h264parse ! 
                decodebin ! 
                videoconvert ! 
                videoscale add-borders=false ! 
                {videosink} name=videosink sync=false force-aspect-ratio=false
            """
        
        print(f"[DEBUG] Hardware pipeline (using decodebin): {pipeline}")
        print(f"[DEBUG] Videosink: {videosink}")
        return pipeline
    
    def start(self):
        """파이프라인 시작"""
        if not self.pipeline:
            if not self.create_pipeline():
                return False
        
        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.statusUpdate.emit("스트림 시작 실패", self.camera_index)
            return False
        
        self.statusUpdate.emit(f"연결됨: {self.config.name}", self.camera_index)
        
        # 녹화 시작 (설정된 경우)
        if self.config.recording:
            self.start_recording()
        
        return True
    
    def stop(self):
        """파이프라인 중지"""
        if self.pipeline:
            # 파이프라인 정지 전 버스 정리
            # 녹화 중이면 EOS 전송하여 파일 정상 종료
            if self.is_recording:
                self.pipeline.send_event(Gst.Event.new_eos())
                # EOS 처리 대기 (최대 2초)
                self.pipeline.get_state(2 * Gst.SECOND)

            bus = self.pipeline.get_bus()
            if bus:
                bus.remove_signal_watch()
                bus.set_sync_handler(None)

            # 파이프라인 NULL 상태로 설정
            self.pipeline.set_state(Gst.State.NULL)
            
            # 명시적으로 파이프라인 해제
            self.pipeline = None
            
        # 타이머 정리
        if hasattr(self, 'recording_timer') and self.recording_timer:
            self.recording_timer.stop()
            self.recording_timer = None
            
        self.statusUpdate.emit("중지됨", self.camera_index)
    
    def start_recording(self):
        """녹화 시작"""
        if not self.pipeline:
            return
        
        # 파이프라인에 녹화 브랜치가 없으면 재생성
        if not self.config.recording:
            self.config.recording = True
            # 파이프라인 재생성
            #   - 한계: 실행 중 파이프라인 수정 불가
            #   - 해결: 파이프라인 재시작으로 녹화 브랜치 추가/제거
            self.stop()         # 파이프라인 재생성 필요
            self.start()        # 녹화 브랜치 포함된 새 파이프라인
            return
        
        self.is_recording = True

        # splitmuxsink 확인
        splitmux = self.pipeline.get_by_name("splitmux")
        if splitmux:
            # splitmuxsink는 자동으로 파일을 관리하므로 별도 처리 불필요
            print(f"[DEBUG] Recording with splitmuxsink (auto-segment)")
            self.statusUpdate.emit(f"녹화 중 (splitmuxsink)", self.camera_index)
        else:
            # fallback to filesink
            filesink = self.pipeline.get_by_name("filesink")
            if filesink:
                current_location = filesink.get_property("location")
                print(f"[DEBUG] Already recording to: {current_location}")
                self.statusUpdate.emit(f"녹화: {os.path.basename(current_location)}", self.camera_index)

        # splitmuxsink는 자체 세그먼트 기능이 있으므로 타이머 불필요
    
    def stop_recording(self):
        """녹화 중지"""
        self.is_recording = False

        # 녹화 타이머 중지
        if hasattr(self, 'recording_timer') and self.recording_timer:
            self.recording_timer.stop()

        # splitmuxsink 사용 시
        if self.pipeline:
            splitmux = self.pipeline.get_by_name("splitmux")
            if splitmux:
                # splitmuxsink에 EOS 전송 (자동으로 현재 파일 정상 종료)
                splitmux.send_event(Gst.Event.new_eos())
                # EOS 처리 대기
                import time
                time.sleep(1)
            else:
                # fallback to filesink
                filesink = self.pipeline.get_by_name("filesink")
                if filesink:
                    filesink.send_event(Gst.Event.new_eos())
                    import time
                    time.sleep(0.5)

        # 녹화를 중지하려면 파이프라인 재시작 필요
        self.config.recording = False
        self.stop()
        self.start()
    
    def create_new_segment(self):
        """새 세그먼트 파일 생성 (파이프라인 재시작)"""
        if not self.is_recording:
            return

        print(f"[DEBUG] Creating new segment for camera {self.camera_index}")

        # splitmuxsink 사용 시 자동 세그먼트 처리되므로 별도 조치 불필요
        splitmux = self.pipeline.get_by_name("splitmux") if self.pipeline else None
        if splitmux:
            print(f"[DEBUG] Splitmuxsink handles segmentation automatically")
            # splitmuxsink는 max-size-time에 따라 자동으로 세그먼트 처리
            return

        # fallback: filesink 사용 시에만 수동 세그먼트
        if self.pipeline:
            filesink = self.pipeline.get_by_name("filesink")
            if filesink:
                # 현재 파일명 출력
                current_location = filesink.get_property("location")
                print(f"[DEBUG] Closing current file: {current_location}")
                # filesink에 EOS 전송
                filesink.send_event(Gst.Event.new_eos())
                # EOS 처리 대기
                import time
                time.sleep(0.5)

                # 파이프라인 재시작으로 새 파일 생성
                self.stop()
                self.start()  # 새 파일명으로 재시작
    
    def update_recording_file(self):
        """녹화 파일 업데이트 (세그먼트)"""
        if not self.is_recording or not self.pipeline:
            return
        
        # 저장 경로 생성
        os.makedirs(self.save_path, exist_ok=True)
        
        # 새 파일명 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(
            self.save_path,
            f"{self.config.name.replace(' ', '_')}_{timestamp}.mp4"
        )
        
        # filesink 요소 찾기
        filesink = self.pipeline.get_by_name("filesink")
        if filesink:
            # 현재 파일 위치 확인
            current_location = filesink.get_property("location")
            
            # /dev/null이거나 첫 번째 파일인 경우만 위치 변경
            if current_location == "/dev/null" or not os.path.exists(current_location):
                filesink.set_property("location", filename)
                print(f"[DEBUG] Recording to: {filename}")
                self.statusUpdate.emit(f"녹화: {os.path.basename(filename)}", self.camera_index)
            else:
                # 세그먼트 변경을 위해 새 파이프라인 필요
                print(f"[DEBUG] Segment change needed, current file: {current_location}")
                # 현재는 세그먼트 변경 스킵 (나중에 구현)
    
    def on_sync_message(self, bus, message):
        """GStreamer sync 메시지 처리"""
        if message.get_structure() is None:
            return
        
        # - 윈도우 핸들: 운영체제가 창을 식별하는 번호
        # - 임베딩: GStreamer 비디오를 Qt 위젯 안에 표시
        # - 이 설정이 없으면 별도 창에 비디오가 표시됨
        if message.get_structure().get_name() == "prepare-window-handle":
            # 비디오 싱크가 window handle을 요청할 때
            imagesink = message.src
            if self.widget and hasattr(self.widget, 'winId'):
                win_id = self.widget.winId()                    # Qt 위젯의 윈도우 ID
                if hasattr(imagesink, 'set_window_handle'):
                    imagesink.set_window_handle(win_id)         # GStreamer가 여기에 그리도록 설정
                elif hasattr(imagesink, 'set_xwindow_id'):
                    imagesink.set_xwindow_id(win_id)
    
    def on_message(self, bus, message):
        """GStreamer 메시지 처리"""
        msg_type = message.type
        
        if msg_type == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            print(f"[ERROR] Camera {self.camera_index}: {err}")
            print(f"[DEBUG] {debug}")
            
            # decodebin이 자동으로 적절한 디코더를 선택하므로 특별한 폴백 처리 불필요
            # 오류 발생 시 재연결 시도 (자동 복구: 네트워크 끊김 시 자동 재연결)
            self.statusUpdate.emit(f"오류: {err}", self.camera_index)
            self.stop()
            # 5초 후 재연결 시도
            QTimer.singleShot(5000, self.start)
            
        elif msg_type == Gst.MessageType.EOS:
            self.statusUpdate.emit("스트림 종료", self.camera_index)
            self.stop()
            
        elif msg_type == Gst.MessageType.STATE_CHANGED:
            if message.src == self.pipeline:
                old_state, new_state, pending = message.parse_state_changed()
                if new_state == Gst.State.PLAYING:
                    self.statusUpdate.emit("재생 중", self.camera_index)
                    # PLAYING 상태가 되면 window handle 설정 시도
                    self.set_window_handle()
        
        elif msg_type == Gst.MessageType.ELEMENT:
            # prepare-window-handle 메시지 처리
            if message.has_name("prepare-window-handle"):
                self.set_window_handle()
    
    def set_window_handle(self):
        """윈도우 핸들 설정"""
        if not self.widget or not hasattr(self.widget, 'winId'):
            return
            
        video_sink = self.pipeline.get_by_name("videosink")
        if not video_sink:
            return
        
        try:
            win_id = self.widget.winId()
            
            # autovideosink인 경우
            if video_sink.__class__.__name__ == 'GstAutoVideoSink':
                # autovideosink는 window handle을 직접 설정할 수 없으므로
                # 파이프라인에서 실제 sink를 찾아서 설정
                iterator = self.pipeline.iterate_sinks()
                while True:
                    result, elem = iterator.next()
                    if result != Gst.IteratorResult.OK:
                        break
                    # window-handle 속성이 있는 sink 찾기
                    if elem and hasattr(elem.props, 'window_handle'):
                        elem.set_window_handle(win_id)
                        break
            else:
                # 직접적인 video sink (ximagesink, xvimagesink 등)
                if hasattr(video_sink.props, 'window_handle'):
                    video_sink.set_window_handle(win_id)
                elif hasattr(video_sink, 'set_window_handle'):
                    video_sink.set_window_handle(win_id)
        except Exception as e:
            # 윈도우 핸들 설정 실패는 무시 (자동으로 새 창이 생성됨)
            pass

class CameraWidget(QWidget):
    """GStreamer 비디오 위젯"""
    
    def __init__(self, camera_index: int):
        super().__init__()
        self.camera_index = camera_index
        self.setMinimumSize(320, 240)
        self.setAttribute(Qt.WA_NativeWindow)
        self.setStyleSheet("background-color: black; border: 2px solid #333;")
        
        # 크기 정책 설정 - 위젯이 가능한 모든 공간을 사용하도록
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # 오버레이 레이블 (상태 표시용)
        self.status_label = QLabel(f"Camera {camera_index + 1}\nNo Signal", self)
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("""
            QLabel {
                color: white;
                background-color: rgba(0, 0, 0, 128);
                font-size: 14px;
                padding: 10px;
            }
        """)
        
    def resizeEvent(self, event):
        """리사이즈 이벤트"""
        super().resizeEvent(event)
        # 상태 레이블 중앙 정렬
        self.status_label.move(
            (self.width() - self.status_label.width()) // 2,
            (self.height() - self.status_label.height()) // 2
        )
    
    def show_status(self, text: str):
        """상태 메시지 표시"""
        self.status_label.setText(text)
        self.status_label.show()
    
    def hide_status(self):
        """상태 메시지 숨기기"""
        self.status_label.hide()

class GStreamerSettingsDialog(QDialog):
    """GStreamer NVR 설정 대화상자"""

    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.init_ui()

    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle("NVR 설정")
        self.setModal(True)
        self.resize(800, 600)

        layout = QVBoxLayout(self)

        # 탭 위젯
        tabs = QTabWidget()

        # 카메라 설정 탭
        camera_tab = self.create_camera_tab()
        tabs.addTab(camera_tab, "카메라 설정")

        # 녹화 설정 탭
        recording_tab = self.create_recording_tab()
        tabs.addTab(recording_tab, "녹화 설정")

        # GStreamer 설정 탭
        gstreamer_tab = self.create_gstreamer_tab()
        tabs.addTab(gstreamer_tab, "GStreamer 설정")

        # 저장소 관리 설정 탭
        storage_tab = self.create_storage_tab()
        tabs.addTab(storage_tab, "저장소 관리")

        layout.addWidget(tabs)

        # 버튼
        button_layout = QHBoxLayout()

        save_btn = QPushButton("저장")
        save_btn.clicked.connect(self.save_settings)

        cancel_btn = QPushButton("취소")
        cancel_btn.clicked.connect(self.reject)

        button_layout.addStretch()
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)

    def create_camera_tab(self):
        """카메라 설정 탭 생성"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)

        self.camera_forms = []

        for i in range(4):
            group = QGroupBox(f"카메라 {i + 1}")
            form_layout = QFormLayout()

            # 활성화 체크박스
            enabled_cb = QCheckBox("활성화")
            enabled_cb.setChecked(self.config_manager.config.cameras[i].enabled)

            # 카메라 이름
            name_edit = QLineEdit(self.config_manager.config.cameras[i].name)

            # RTSP URL
            url_edit = QLineEdit(self.config_manager.config.cameras[i].rtsp_url)
            url_edit.setPlaceholderText("rtsp://username:password@ip:port/stream")

            # 녹화 체크박스
            recording_cb = QCheckBox("녹화")
            recording_cb.setChecked(self.config_manager.config.cameras[i].recording)

            # 테스트 버튼
            test_btn = QPushButton("연결 테스트")
            test_btn.clicked.connect(lambda checked, idx=i: self.test_camera(idx))

            form_layout.addRow("활성화:", enabled_cb)
            form_layout.addRow("이름:", name_edit)
            form_layout.addRow("RTSP URL:", url_edit)
            form_layout.addRow("녹화:", recording_cb)
            form_layout.addRow("", test_btn)

            group.setLayout(form_layout)
            scroll_layout.addWidget(group)

            self.camera_forms.append({
                'enabled': enabled_cb,
                'name': name_edit,
                'url': url_edit,
                'recording': recording_cb
            })

        scroll_layout.addStretch()
        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)

        return widget

    def create_recording_tab(self):
        """녹화 설정 탭 생성"""
        widget = QWidget()
        layout = QFormLayout(widget)

        # 저장 경로
        self.save_path_edit = QLineEdit(self.config_manager.config.video_save_path)
        path_btn = QPushButton("찾아보기...")
        path_btn.clicked.connect(self.browse_save_path)

        path_layout = QHBoxLayout()
        path_layout.addWidget(self.save_path_edit)
        path_layout.addWidget(path_btn)

        # 세그먼트 길이
        self.segment_spin = QSpinBox()
        self.segment_spin.setRange(1, 60)
        self.segment_spin.setValue(self.config_manager.config.video_segment_minutes)
        self.segment_spin.setSuffix(" 분")

        # 녹화 포맷
        self.format_combo = QComboBox()
        self.format_combo.addItems(["mp4", "avi", "mkv"])
        current_format = getattr(self.config_manager.config, 'recording_format', 'mp4')
        self.format_combo.setCurrentText(current_format)

        # 코덱
        self.codec_combo = QComboBox()
        self.codec_combo.addItems(["h264", "h265", "mjpeg"])
        self.codec_combo.setCurrentText(self.config_manager.config.codec)

        layout.addRow("저장 경로:", path_layout)
        layout.addRow("세그먼트 길이:", self.segment_spin)
        layout.addRow("녹화 포맷:", self.format_combo)
        layout.addRow("코덱:", self.codec_combo)

        # 저장 공간 정보
        info_group = QGroupBox("저장 공간 정보")
        info_layout = QFormLayout()

        import shutil
        total, used, free = shutil.disk_usage(self.config_manager.config.video_save_path)

        info_layout.addRow("전체 용량:", QLabel(f"{total // (2**30)} GB"))
        info_layout.addRow("사용 중:", QLabel(f"{used // (2**30)} GB"))
        info_layout.addRow("여유 공간:", QLabel(f"{free // (2**30)} GB"))

        info_group.setLayout(info_layout)
        layout.addRow(info_group)

        return widget

    def create_gstreamer_tab(self):
        """GStreamer 설정 탭 생성"""
        widget = QWidget()
        layout = QFormLayout(widget)

        # 파이프라인 타입
        self.pipeline_type_combo = QComboBox()
        self.pipeline_type_combo.addItems(["software", "hardware"])
        current_type = getattr(self.config_manager.config, 'gstreamer_pipeline_type', 'software')
        self.pipeline_type_combo.setCurrentText(current_type)

        # 버퍼 크기
        self.buffer_spin = QSpinBox()
        self.buffer_spin.setRange(50, 1000)
        self.buffer_spin.setValue(self.config_manager.config.buffer_size)
        self.buffer_spin.setSuffix(" 프레임")

        # 지연 시간
        self.latency_spin = QSpinBox()
        self.latency_spin.setRange(0, 1000)
        current_latency = getattr(self.config_manager.config, 'rtsp_latency', 200)
        self.latency_spin.setValue(current_latency)
        self.latency_spin.setSuffix(" ms")

        # 재연결 지연
        self.reconnect_spin = QSpinBox()
        self.reconnect_spin.setRange(1000, 30000)
        self.reconnect_spin.setValue(self.config_manager.config.reconnect_interval * 1000)  # 초를 ms로 변환
        self.reconnect_spin.setSuffix(" ms")
        self.reconnect_spin.setSingleStep(1000)

        # 디버그 레벨
        self.debug_combo = QComboBox()
        self.debug_combo.addItems(["0 - None", "1 - ERROR", "2 - WARNING", "3 - INFO", "4 - DEBUG"])
        self.debug_combo.setCurrentIndex(0)

        layout.addRow("파이프라인 타입:", self.pipeline_type_combo)
        layout.addRow("버퍼 크기:", self.buffer_spin)
        layout.addRow("RTSP 지연시간:", self.latency_spin)
        layout.addRow("재연결 지연:", self.reconnect_spin)
        layout.addRow("디버그 레벨:", self.debug_combo)

        # GStreamer 정보
        info_group = QGroupBox("GStreamer 정보")
        info_layout = QFormLayout()

        # 버전 정보
        try:
            version = Gst.version()
            version_str = f"{version[0]}.{version[1]}.{version[2]}"
            info_layout.addRow("GStreamer 버전:", QLabel(version_str))
        except:
            info_layout.addRow("GStreamer 버전:", QLabel("확인 불가"))

        # 사용 가능한 요소 확인
        platform_config = get_optimal_pipeline_elements()
        info_layout.addRow("하드웨어 가속:",
                          QLabel("지원" if platform_config.get('hardware_accelerated') else "미지원"))
        info_layout.addRow("디코더:", QLabel(platform_config.get('decoder', 'N/A')))
        info_layout.addRow("인코더:", QLabel(platform_config.get('encoder', 'N/A')))

        info_group.setLayout(info_layout)
        layout.addRow(info_group)

        return widget

    def test_camera(self, index):
        """카메라 연결 테스트"""
        url = self.camera_forms[index]['url'].text()
        if not url:
            QMessageBox.warning(self, "경고", "RTSP URL을 입력하세요.")
            return

        # 간단한 연결 테스트
        test_pipeline = f"rtspsrc location={url} latency=0 ! fakesink"
        try:
            pipeline = Gst.parse_launch(test_pipeline)
            pipeline.set_state(Gst.State.PLAYING)

            # 3초 대기
            import time
            time.sleep(3)

            state = pipeline.get_state(0)[1]
            pipeline.set_state(Gst.State.NULL)

            if state == Gst.State.PLAYING:
                QMessageBox.information(self, "성공", f"카메라 {index + 1} 연결 성공!")
            else:
                QMessageBox.warning(self, "실패", f"카메라 {index + 1} 연결 실패")
        except Exception as e:
            QMessageBox.critical(self, "오류", f"연결 테스트 실패: {str(e)}")

    def create_storage_tab(self):
        """저장소 관리 설정 탭 생성"""
        widget = QWidget()
        main_layout = QVBoxLayout(widget)

        # 스크롤 영역
        scroll = QScrollArea()
        scroll_widget = QWidget()
        layout = QFormLayout(scroll_widget)

        # 기본 설정 그룹
        basic_group = QGroupBox("기본 설정")
        basic_layout = QFormLayout()

        # 자동 관리 활성화
        self.storage_enabled_check = QCheckBox("자동 저장소 관리 활성화")
        self.storage_enabled_check.setChecked(
            getattr(self.config_manager.config, 'storage_management_enabled', True)
        )
        basic_layout.addRow(self.storage_enabled_check)

        # 확인 주기
        self.storage_check_interval_spin = QSpinBox()
        self.storage_check_interval_spin.setRange(5, 1440)  # 5분 ~ 24시간
        self.storage_check_interval_spin.setValue(
            getattr(self.config_manager.config, 'storage_check_interval_minutes', 30)
        )
        self.storage_check_interval_spin.setSuffix(" 분")
        basic_layout.addRow("저장소 확인 주기:", self.storage_check_interval_spin)

        basic_group.setLayout(basic_layout)
        layout.addRow(basic_group)

        # 임계값 설정 그룹
        threshold_group = QGroupBox("임계값 설정")
        threshold_layout = QFormLayout()

        # 정리 시작 임계치
        self.storage_threshold_slider = QSlider(Qt.Horizontal)
        self.storage_threshold_slider.setRange(50, 95)
        self.storage_threshold_slider.setValue(
            int(getattr(self.config_manager.config, 'storage_threshold_percent', 85))
        )
        self.storage_threshold_slider.setTickPosition(QSlider.TicksBelow)
        self.storage_threshold_slider.setTickInterval(5)

        self.storage_threshold_label = QLabel(f"{self.storage_threshold_slider.value()}%")
        self.storage_threshold_slider.valueChanged.connect(
            lambda v: self.storage_threshold_label.setText(f"{v}%")
        )

        threshold_layout.addRow("정리 시작 사용률:", self.storage_threshold_slider)
        threshold_layout.addRow("", self.storage_threshold_label)

        # 목표 사용률
        self.storage_target_slider = QSlider(Qt.Horizontal)
        self.storage_target_slider.setRange(30, 80)
        self.storage_target_slider.setValue(
            int(getattr(self.config_manager.config, 'storage_target_percent', 70))
        )
        self.storage_target_slider.setTickPosition(QSlider.TicksBelow)
        self.storage_target_slider.setTickInterval(5)

        self.storage_target_label = QLabel(f"{self.storage_target_slider.value()}%")
        self.storage_target_slider.valueChanged.connect(
            lambda v: self.storage_target_label.setText(f"{v}%")
        )

        threshold_layout.addRow("목표 사용률:", self.storage_target_slider)
        threshold_layout.addRow("", self.storage_target_label)

        # 최소 여유 공간
        self.storage_minimum_spin = QSpinBox()
        self.storage_minimum_spin.setRange(1, 100)
        self.storage_minimum_spin.setValue(
            int(getattr(self.config_manager.config, 'storage_minimum_free_gb', 10))
        )
        self.storage_minimum_spin.setSuffix(" GB")
        threshold_layout.addRow("최소 여유 공간:", self.storage_minimum_spin)

        threshold_group.setLayout(threshold_layout)
        layout.addRow(threshold_group)

        # 삭제 정책 그룹
        policy_group = QGroupBox("삭제 정책")
        policy_layout = QFormLayout()

        # 배치 크기
        self.storage_batch_spin = QSpinBox()
        self.storage_batch_spin.setRange(1, 50)
        self.storage_batch_spin.setValue(
            getattr(self.config_manager.config, 'storage_cleanup_batch_size', 10)
        )
        self.storage_batch_spin.setSuffix(" 개")
        policy_layout.addRow("한번에 삭제할 파일 수:", self.storage_batch_spin)

        # 최근 파일 보호
        self.storage_protect_spin = QSpinBox()
        self.storage_protect_spin.setRange(1, 168)  # 1시간 ~ 7일
        self.storage_protect_spin.setValue(
            getattr(self.config_manager.config, 'storage_protect_recent_hours', 24)
        )
        self.storage_protect_spin.setSuffix(" 시간")
        policy_layout.addRow("최근 파일 보호:", self.storage_protect_spin)

        policy_group.setLayout(policy_layout)
        layout.addRow(policy_group)

        # 현재 상태 표시
        status_group = QGroupBox("현재 상태")
        status_layout = QVBoxLayout()

        self.storage_status_label = QLabel("저장소 상태를 확인 중...")
        status_layout.addWidget(self.storage_status_label)

        # 수동 정리 버튼
        manual_layout = QHBoxLayout()
        self.check_storage_btn = QPushButton("지금 확인")
        self.check_storage_btn.clicked.connect(self.check_storage_now)
        manual_layout.addWidget(self.check_storage_btn)

        self.cleanup_storage_btn = QPushButton("수동 정리")
        self.cleanup_storage_btn.clicked.connect(self.cleanup_storage_now)
        manual_layout.addWidget(self.cleanup_storage_btn)

        status_layout.addLayout(manual_layout)
        status_group.setLayout(status_layout)
        layout.addRow(status_group)

        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        main_layout.addWidget(scroll)

        # 초기 상태 확인
        self.update_storage_status()

        return widget

    def update_storage_status(self):
        """저장소 상태 업데이트"""
        try:
            from storage_monitor import StorageMonitor
            monitor = StorageMonitor(self.config_manager.config.video_save_path)
            status = monitor.get_disk_usage()

            status_text = f"""
📁 디스크 사용률: {status.usage_percent:.1f}%
💾 전체 용량: {status.total_gb:.1f} GB
📦 사용 중: {status.used_gb:.1f} GB
✅ 여유 공간: {status.free_gb:.1f} GB
🎥 녹화 폴더: {status.recordings_size_gb:.1f} GB
🔔 경고 수준: {monitor.get_alert_level()}
            """.strip()

            self.storage_status_label.setText(status_text)

            # 버튼 활성화 상태 업데이트
            if status.usage_percent >= 85 or status.free_gb < 10:
                self.cleanup_storage_btn.setEnabled(True)
                self.cleanup_storage_btn.setText("수동 정리 (권장)")
            else:
                self.cleanup_storage_btn.setText("수동 정리")

        except Exception as e:
            self.storage_status_label.setText(f"오류: {str(e)}")

    def check_storage_now(self):
        """지금 저장소 확인"""
        self.update_storage_status()
        QMessageBox.information(self, "확인 완료", "저장소 상태를 업데이트했습니다.")

    def cleanup_storage_now(self):
        """수동 저장소 정리"""
        reply = QMessageBox.question(
            self, "확인",
            "오래된 녹화 파일을 삭제하시겠습니까?\n"
            "(최근 24시간 파일은 보호됩니다)",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                from storage_monitor import StorageManager
                storage_config = {
                    'threshold_percent': self.storage_threshold_slider.value(),
                    'target_percent': self.storage_target_slider.value(),
                    'minimum_free_gb': self.storage_minimum_spin.value(),
                    'batch_size': self.storage_batch_spin.value(),
                    'exclude_recent_hours': self.storage_protect_spin.value()
                }
                manager = StorageManager(
                    self.config_manager.config.video_save_path,
                    storage_config
                )
                result = manager.check_and_cleanup(force=True)

                if result.get('cleanup', {}).get('executed'):
                    cleanup = result['cleanup']
                    QMessageBox.information(
                        self, "정리 완료",
                        f"{cleanup['deleted_count']}개 파일 ({cleanup['deleted_size_gb']:.2f} GB) 삭제됨\n"
                        f"사용률: {cleanup['previous_usage']:.1f}% → {cleanup['current_usage']:.1f}%"
                    )
                else:
                    QMessageBox.information(self, "정리 불필요", "정리가 필요하지 않습니다.")

                self.update_storage_status()

            except Exception as e:
                QMessageBox.critical(self, "오류", f"정리 실패: {str(e)}")

    def browse_save_path(self):
        """저장 경로 찾아보기"""
        from PyQt5.QtWidgets import QFileDialog
        path = QFileDialog.getExistingDirectory(self, "저장 경로 선택", self.save_path_edit.text())
        if path:
            self.save_path_edit.setText(path)

    def save_settings(self):
        """설정 저장"""
        # 카메라 설정 저장
        for i, form in enumerate(self.camera_forms):
            self.config_manager.config.cameras[i].enabled = form['enabled'].isChecked()
            self.config_manager.config.cameras[i].name = form['name'].text()
            self.config_manager.config.cameras[i].rtsp_url = form['url'].text()
            self.config_manager.config.cameras[i].recording = form['recording'].isChecked()

        # 녹화 설정 저장
        self.config_manager.config.video_save_path = self.save_path_edit.text()
        self.config_manager.config.video_segment_minutes = self.segment_spin.value()
        self.config_manager.config.codec = self.codec_combo.currentText()

        # recording_format이 없으면 추가
        if not hasattr(self.config_manager.config, 'recording_format'):
            self.config_manager.config.recording_format = self.format_combo.currentText()
        else:
            self.config_manager.config.recording_format = self.format_combo.currentText()

        # GStreamer 설정 저장
        self.config_manager.config.buffer_size = self.buffer_spin.value()
        self.config_manager.config.reconnect_interval = self.reconnect_spin.value() // 1000  # ms를 초로 변환

        # gstreamer_pipeline_type이 없으면 추가
        if not hasattr(self.config_manager.config, 'gstreamer_pipeline_type'):
            self.config_manager.config.gstreamer_pipeline_type = self.pipeline_type_combo.currentText()
        else:
            self.config_manager.config.gstreamer_pipeline_type = self.pipeline_type_combo.currentText()

        # rtsp_latency가 없으면 추가
        if not hasattr(self.config_manager.config, 'rtsp_latency'):
            self.config_manager.config.rtsp_latency = self.latency_spin.value()
        else:
            self.config_manager.config.rtsp_latency = self.latency_spin.value()

        # 저장소 관리 설정 저장
        if hasattr(self, 'storage_enabled_check'):
            # 기본 설정
            self.config_manager.config.storage_management_enabled = self.storage_enabled_check.isChecked()
            self.config_manager.config.storage_check_interval_minutes = self.storage_check_interval_spin.value()

            # 임계값 설정
            self.config_manager.config.storage_threshold_percent = float(self.storage_threshold_slider.value())
            self.config_manager.config.storage_target_percent = float(self.storage_target_slider.value())
            self.config_manager.config.storage_minimum_free_gb = float(self.storage_minimum_spin.value())

            # 삭제 정책
            self.config_manager.config.storage_cleanup_batch_size = self.storage_batch_spin.value()
            self.config_manager.config.storage_protect_recent_hours = self.storage_protect_spin.value()

        # 설정 파일에 저장
        if self.config_manager.save_config():
            print("[설정] 저장 완료")
        else:
            print("[설정] 저장 실패")

        self.accept()


class NVRGStreamerWindow(QMainWindow):
    """GStreamer 기반 NVR 메인 윈도우"""
    
    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.system_monitor = SystemMonitor()
        self.pipelines = []
        self.camera_widgets = []

        # 저장소 관리자 초기화
        self.storage_manager = None
        if getattr(self.config_manager.config, 'storage_management_enabled', True):
            storage_config = {
                'enabled': True,
                'check_interval_minutes': getattr(self.config_manager.config, 'storage_check_interval_minutes', 30),
                'threshold_percent': getattr(self.config_manager.config, 'storage_threshold_percent', 85),
                'target_percent': getattr(self.config_manager.config, 'storage_target_percent', 70),
                'minimum_free_gb': getattr(self.config_manager.config, 'storage_minimum_free_gb', 10),
                'batch_size': getattr(self.config_manager.config, 'storage_cleanup_batch_size', 10),
                'exclude_recent_hours': getattr(self.config_manager.config, 'storage_protect_recent_hours', 24)
            }
            self.storage_manager = StorageManager(
                self.config_manager.config.video_save_path,
                storage_config
            )

        self.init_ui()
        self.setup_timers()
        
    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle("NVR System - GStreamer + PyQt5 (권장)")
        self.setGeometry(100, 100, 980, 630)
        
        # 메인 위젯
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # 툴바
        toolbar = self.create_toolbar()
        main_layout.addWidget(toolbar)
        
        # 정보 패널
        info_panel = self.create_info_panel()
        main_layout.addWidget(info_panel)
        
        # 카메라 그리드
        self.camera_grid = QGridLayout()
        self.camera_grid.setSpacing(2)  # 카메라 간 간격 최소화
        camera_container = QWidget()
        camera_container.setLayout(self.camera_grid)
        
        # 4개 카메라 위젯 생성
        for i in range(4):
            widget = CameraWidget(i)
            self.camera_widgets.append(widget)
            row = i // 2
            col = i % 2
            # 균등한 공간 할당을 위해 stretch 설정
            self.camera_grid.addWidget(widget, row, col)
            self.camera_grid.setRowStretch(row, 1)
            self.camera_grid.setColumnStretch(col, 1)
        
        main_layout.addWidget(camera_container)
        
        # 상태바
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("시스템 모니터링 시작...")
        self.status_bar.addWidget(self.status_label)
        
        # 메뉴바
        self.create_menu()
        
    def create_info_panel(self):
        """정보 패널 생성"""
        panel = QGroupBox("GStreamer 파이프라인 정보")
        layout = QHBoxLayout()
        
        self.pipeline_info = QLabel("파이프라인 유형: ")
        self.codec_info = QLabel("코덱: ")
        self.performance_info = QLabel("성능 모드: ")
        
        # 플랫폼 및 파이프라인 정보 가져오기
        platform_info = get_platform_info()
        pipeline_config = get_optimal_pipeline_elements()
        
        # 하드웨어 가속 체크
        if pipeline_config.get('hardware_accelerated', False):
            if 'v4l2' in pipeline_config.get('decoder', ''):
                accel_text = "하드웨어 가속 (V4L2)"
            elif 'omx' in pipeline_config.get('decoder', ''):
                accel_text = "하드웨어 가속 (OMX)"
            else:
                accel_text = "하드웨어 가속"
            self.performance_info.setText("성능 모드: 하드웨어 가속")
        else:
            accel_text = "소프트웨어 디코딩"
            self.performance_info.setText("성능 모드: 소프트웨어")
        
        # 플랫폼별 추가 정보
        if platform_info['is_raspberry_pi']:
            accel_text += f" (RPi {platform_info.get('os_version', 'Unknown')})"
        elif platform_info['system'] == 'Windows':
            accel_text += " (Windows)"
        
        self.pipeline_info.setText(f"파이프라인: {accel_text}")
        self.codec_info.setText(f"디코더: {pipeline_config.get('decoder', 'N/A')} | 인코더: {pipeline_config.get('encoder', 'N/A')}")
        
        layout.addWidget(self.pipeline_info)
        layout.addWidget(self.codec_info)
        layout.addWidget(self.performance_info)
        layout.addStretch()
        
        panel.setLayout(layout)
        panel.setMaximumHeight(80)

        return panel

    def check_storage(self):
        """저장소 상태 확인 및 자동 정리"""
        if not self.storage_manager:
            return

        try:
            result = self.storage_manager.check_and_cleanup()

            # 상태바 업데이트
            if 'status' in result:
                status = result['status']
                alert_level = status['alert_level']
                usage_percent = status['usage_percent']
                free_gb = status['free_gb']

                # 경고 메시지
                if alert_level == 'CRITICAL':
                    msg = f"⚠️ 저장공간 부족: {usage_percent:.1f}% 사용 중 (여유: {free_gb:.1f}GB)"
                    self.status_bar.showMessage(msg, 5000)
                    print(f"[STORAGE] {msg}")
                elif alert_level == 'WARNING':
                    msg = f"ℹ️ 저장공간 경고: {usage_percent:.1f}% 사용 중"
                    self.status_bar.showMessage(msg, 3000)
                    print(f"[STORAGE] {msg}")

                # 정리 결과
                if 'cleanup' in result and result['cleanup'].get('executed'):
                    cleanup = result['cleanup']
                    msg = f"🗑️ 자동 정리 완료: {cleanup['deleted_count']}개 파일 ({cleanup['deleted_size_gb']:.2f}GB) 삭제됨"
                    self.status_bar.showMessage(msg, 5000)
                    print(f"[STORAGE] {msg}")
                    # 삭제된 파일 목록
                    for filename in cleanup.get('deleted_files', [])[:5]:
                        print(f"  - 삭제됨: {filename}")

        except Exception as e:
            print(f"[STORAGE] 저장소 확인 오류: {e}")
    
    def check_hardware_acceleration(self):
        """하드웨어 가속 지원 확인"""
        config = get_optimal_pipeline_elements()
        return config.get('hardware_accelerated', False)
    
    def create_toolbar(self):
        """툴바 생성"""
        toolbar = QToolBar()
        
        # 설정 버튼
        config_action = QAction(QIcon(), "카메라 설정", self)
        config_action.triggered.connect(self.open_settings)
        toolbar.addAction(config_action)
        
        toolbar.addSeparator()
        
        # 카메라 시작/중지 버튼들
        for i in range(4):
            start_btn = QPushButton(f"CAM{i+1} 시작")
            start_btn.clicked.connect(lambda checked, idx=i: self.start_camera(idx))
            toolbar.addWidget(start_btn)
            
            stop_btn = QPushButton(f"CAM{i+1} 중지")
            stop_btn.clicked.connect(lambda checked, idx=i: self.stop_camera(idx))
            toolbar.addWidget(stop_btn)
            
            toolbar.addSeparator()
        
        # 전체 제어 버튼
        self.start_all_btn = QPushButton("전체 시작")
        self.start_all_btn.clicked.connect(self.start_all_cameras)
        toolbar.addWidget(self.start_all_btn)
        
        self.stop_all_btn = QPushButton("전체 중지")
        self.stop_all_btn.clicked.connect(self.stop_all_cameras)
        toolbar.addWidget(self.stop_all_btn)
        
        toolbar.addSeparator()
        
        # 녹화 버튼
        self.record_all_btn = QPushButton("전체 녹화 시작")
        self.record_all_btn.clicked.connect(self.toggle_all_recording)
        toolbar.addWidget(self.record_all_btn)
        
        return toolbar
    
    def create_menu(self):
        """메뉴바 생성"""
        menubar = self.menuBar()
        
        # 파일 메뉴
        file_menu = menubar.addMenu("파일")
        
        settings_action = QAction("설정", self)
        settings_action.triggered.connect(self.open_settings)
        file_menu.addAction(settings_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("종료", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 보기 메뉴
        view_menu = menubar.addMenu("보기")
        
        layout_1x1 = QAction("1x1 레이아웃", self)
        layout_1x1.triggered.connect(lambda: self.change_layout(1))
        view_menu.addAction(layout_1x1)
        
        layout_2x2 = QAction("2x2 레이아웃", self)
        layout_2x2.triggered.connect(lambda: self.change_layout(4))
        view_menu.addAction(layout_2x2)
        
        view_menu.addSeparator()
        
        fullscreen_action = QAction("전체화면", self)
        fullscreen_action.setShortcut("F11")
        fullscreen_action.triggered.connect(self.toggle_fullscreen)
        view_menu.addAction(fullscreen_action)
        
        # 도구 메뉴
        tools_menu = menubar.addMenu("도구")
        
        pipeline_action = QAction("파이프라인 정보", self)
        pipeline_action.triggered.connect(self.show_pipeline_info)
        tools_menu.addAction(pipeline_action)
        
        performance_action = QAction("성능 분석", self)
        performance_action.triggered.connect(self.show_performance_analysis)
        tools_menu.addAction(performance_action)
        
        # 도움말 메뉴
        help_menu = menubar.addMenu("도움말")
        
        about_action = QAction("정보", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
    
    def setup_timers(self):
        """타이머 설정"""
        # 시스템 모니터링 타이머 (1초마다)
        self.monitor_timer = QTimer()
        self.monitor_timer.timeout.connect(self.update_system_status)
        self.monitor_timer.start(1000)
    
    def update_system_status(self):
        """시스템 상태 업데이트"""
        try:
            status_text = self.system_monitor.format_status_text()
            self.status_label.setText(status_text)
            
            # 에러가 많이 발생하면 모니터링 빈도 감소
            if self.system_monitor.error_count > 10:
                print("[WARNING] System monitoring errors detected, reducing frequency")
                self.monitor_timer.setInterval(5000)  # 5초로 증가
        except Exception as e:
            print(f"[ERROR] System status update failed: {e}")
            # 오류 발생시 기본 텍스트 표시
            self.status_label.setText("시스템 모니터링 일시 중단")
    
    def start_camera(self, index: int):
        """카메라 시작"""
        camera_config = self.config_manager.get_camera(index)
        
        if not camera_config or not camera_config.rtsp_url:
            QMessageBox.warning(self, "경고", f"카메라 {index + 1}의 RTSP URL이 설정되지 않았습니다.")
            return
        
        # 기존 파이프라인 중지
        self.stop_camera(index)
        
        # 위젯 상태 업데이트
        self.camera_widgets[index].hide_status()
        
        # 새 파이프라인 생성
        pipeline = GStreamerPipeline(
            index,
            camera_config,
            self.camera_widgets[index],
            self.config_manager.config.video_save_path,
            self.config_manager.config.video_segment_minutes
        )
        
        pipeline.statusUpdate.connect(self.update_camera_status)
        
        if index < len(self.pipelines):
            self.pipelines[index] = pipeline
        else:
            self.pipelines.append(pipeline)
        
        # 파이프라인 시작
        if pipeline.start():
            self.camera_widgets[index].hide_status()        # "No Signal" 숨김
        else:
            self.camera_widgets[index].show_status(f"Camera {index + 1}\n연결 실패")
    
    def stop_camera(self, index: int):
        """카메라 중지"""
        if index < len(self.pipelines) and self.pipelines[index]:
            self.pipelines[index].stop()
            self.pipelines[index] = None
            self.camera_widgets[index].show_status(f"Camera {index + 1}\nNo Signal")
    
    def start_all_cameras(self):
        """모든 카메라 시작 - 순차적으로 시작하여 초기화 충돌 방지"""
        self.cameras_to_start = []
        for i in range(4):
            camera_config = self.config_manager.get_camera(i)
            if camera_config and camera_config.enabled and camera_config.rtsp_url:
                self.cameras_to_start.append(i)
        
        # 첫 번째 카메라 시작 (나머지는 타이머로 순차 시작)
        if self.cameras_to_start:
            self.start_camera_sequential()
    
    def start_camera_sequential(self):
        """카메라를 순차적으로 시작"""
        if self.cameras_to_start:
            index = self.cameras_to_start.pop(0)
            self.start_camera(index)
            
            # 다음 카메라는 500ms 후에 시작 (초기화 시간 확보)
            # - 이유: 동시 시작 시 리소스 경쟁으로 실패 가능
            # - 해결: 순차적 시작으로 안정성 확보
            if self.cameras_to_start:
                QTimer.singleShot(500, self.start_camera_sequential)
    
    def stop_all_cameras(self):
        """모든 카메라 중지"""
        for i in range(4):
            self.stop_camera(i)
    
    def update_camera_status(self, status: str, camera_index: int):
        """카메라 상태 업데이트"""
        print(f"Camera {camera_index + 1}: {status}")
        
        # 연결 실패 시 위젯에 표시
        if "오류" in status or "실패" in status:
            self.camera_widgets[camera_index].show_status(f"Camera {camera_index + 1}\n{status}")
    
    def toggle_all_recording(self):
        """전체 녹화 토글"""
        is_recording = self.record_all_btn.text() == "전체 녹화 시작"
        
        for pipeline in self.pipelines:
            if pipeline:
                if is_recording:
                    pipeline.start_recording()
                else:
                    pipeline.stop_recording()
        
        self.record_all_btn.setText("전체 녹화 중지" if is_recording else "전체 녹화 시작")
    
    def change_layout(self, count: int):
        """레이아웃 변경"""
        # 모든 위젯 숨기기
        for widget in self.camera_widgets:
            widget.hide()
        
        # 선택된 개수만큼 표시
        if count == 1:
            self.camera_widgets[0].show()
            self.camera_grid.addWidget(self.camera_widgets[0], 0, 0, 1, 2)
        else:
            for i in range(min(count, 4)):
                self.camera_widgets[i].show()
                row = i // 2
                col = i % 2
                self.camera_grid.addWidget(self.camera_widgets[i], row, col)
    
    def toggle_fullscreen(self):
        """전체화면 토글"""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
    
    def show_pipeline_info(self):
        """파이프라인 정보 표시"""
        info = "GStreamer 파이프라인 정보\n\n"
        
        for i, pipeline in enumerate(self.pipelines):
            if pipeline and pipeline.pipeline:
                state = pipeline.pipeline.get_state(0)[1]
                info += f"카메라 {i+1}: {state.value_nick}\n"
            else:
                info += f"카메라 {i+1}: 비활성\n"
        
        info += f"\n파이프라인 유형: {'하드웨어 가속' if self.check_hardware_acceleration() else '소프트웨어'}"
        
        QMessageBox.information(self, "파이프라인 정보", info)
    
    def show_performance_analysis(self):
        """성능 분석 표시"""
        stats = self.system_monitor.get_all_stats()
        
        analysis = "시스템 성능 분석\n\n"
        analysis += f"CPU 사용률: {stats['cpu_usage']:.1f}%\n"
        analysis += f"메모리 사용률: {stats['memory']['percent']:.1f}%\n"
        
        if stats['cpu_temp']:
            analysis += f"CPU 온도: {stats['cpu_temp']:.1f}°C\n"
            
            # 온도 경고
            if stats['cpu_temp'] > 70:
                analysis += "⚠️ CPU 온도가 높습니다. 냉각 상태를 확인하세요.\n"
        
        analysis += f"\n네트워크 I/O:\n"
        analysis += f"  업로드: {stats['network']['upload_mbps']:.2f} Mbps\n"
        analysis += f"  다운로드: {stats['network']['download_mbps']:.2f} Mbps\n"
        
        analysis += f"\n디스크 I/O:\n"
        analysis += f"  읽기: {stats['disk']['read_mb']:.1f} MB/s\n"
        analysis += f"  쓰기: {stats['disk']['write_mb']:.1f} MB/s\n"
        
        # 성능 권장사항
        analysis += "\n\n권장사항:\n"
        
        if stats['cpu_usage'] > 80:
            analysis += "• CPU 사용률이 높습니다. 카메라 수를 줄이거나 해상도를 낮추세요.\n"
        
        if stats['memory']['percent'] > 80:
            analysis += "• 메모리 사용률이 높습니다. 버퍼 크기를 줄이세요.\n"
        
        if self.check_hardware_acceleration():
            analysis += "• 하드웨어 가속이 활성화되어 있습니다. (최적)\n"
        else:
            analysis += "• 하드웨어 가속을 사용할 수 없습니다. CPU 부하가 높을 수 있습니다.\n"
        
        QMessageBox.information(self, "성능 분석", analysis)
    
    def open_settings(self):
        """설정 대화상자 열기"""
        dialog = GStreamerSettingsDialog(self.config_manager, self)
        if dialog.exec_():
            # 설정 저장
            self.config_manager.save_config()
            # 정보 패널 업데이트
            self.codec_info.setText(f"코덱: {self.config_manager.config.codec}")
    
    def show_about(self):
        """프로그램 정보 표시"""
        QMessageBox.about(
            self,
            "NVR System",
            "NVR System v1.0\n"
            "GStreamer + PyQt5 버전 (권장)\n\n"
            "하드웨어 가속 지원\n"
            "낮은 지연시간과 높은 성능\n"
            "RTSP 카메라 모니터링 및 녹화 시스템"
        )
    
    def closeEvent(self, event):
        """종료 이벤트"""
        # 저장소 확인 타이머 중지
        if hasattr(self, 'storage_check_timer'):
            self.storage_check_timer.stop()

        # 모든 파이프라인 중지
        for pipeline in self.pipelines:
            if pipeline:
                pipeline.stop()

        event.accept()

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = NVRGStreamerWindow()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()