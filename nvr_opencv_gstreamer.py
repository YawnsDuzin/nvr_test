import sys
import os

# Qt 플랫폼 플러그인 충돌 방지 (라즈베리파이)
if sys.platform == 'linux':
    os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = '/usr/lib/aarch64-linux-gnu/qt5/plugins'
    # OpenCV의 Qt 플러그인 비활성화
    os.environ.pop('QT_PLUGIN_PATH', None)

import cv2
import numpy as np
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from datetime import datetime
import threading
import queue
import time
import os
from config_manager import ConfigManager, CameraConfig
from system_monitor import SystemMonitor

class CameraThread(QThread):
    """OpenCV + GStreamer 카메라 스트림 처리 스레드"""
    frameReady = pyqtSignal(np.ndarray, int)
    statusUpdate = pyqtSignal(str, int)

    def __init__(self, camera_index: int, config: CameraConfig, save_path: str, segment_minutes: int):
        super().__init__()
        self.camera_index = camera_index
        self.config = config
        self.save_path = save_path
        self.segment_minutes = segment_minutes
        self.is_running = True
        self.is_recording = False
        self.video_writer = None
        self.last_segment_time = None
        self.reconnect_count = 0
        self.max_reconnect = 10
        self.first_write_error = True  # 첫 번째 쓰기 오류만 출력

    def create_gstreamer_pipeline(self, rtsp_url: str):
        """GStreamer 파이프라인 생성"""
        # RTSP 스트림을 위한 GStreamer 파이프라인
        # rtspsrc: RTSP 스트림 소스
        # rtph264depay: RTP H.264 디페이로드
        # h264parse: H.264 파싱
        # decodebin: 자동 디코더 선택 (하드웨어/소프트웨어)
        # videoconvert: 비디오 형식 변환
        # appsink: OpenCV로 프레임 전달

        pipeline = (
            f"rtspsrc location={rtsp_url} latency=100 protocols=tcp ! "
            f"rtph264depay ! "
            f"h264parse ! "
            f"decodebin ! "
            f"videoconvert ! "
            f"video/x-raw,format=BGR ! "
            f"appsink max-buffers=1 drop=true"
        )

        return pipeline

    def create_recording_pipeline(self, filename: str, fps: float, width: int, height: int):
        """녹화용 GStreamer 파이프라인 생성"""
        # appsrc: OpenCV에서 프레임 받기
        # videoconvert: 비디오 형식 변환
        # x264enc: H.264 인코딩
        # mp4mux: MP4 컨테이너
        # filesink: 파일 저장

        # Windows와 Linux 모두에서 사용 가능한 인코더 선택
        if sys.platform == 'linux':
            # 라즈베리파이에서는 하드웨어 인코더 시도
            encoder = "v4l2h264enc ! video/x-h264,profile=baseline ! h264parse"
            # 하드웨어 인코더 실패 시 소프트웨어 인코더 사용
            # encoder = "x264enc tune=zerolatency bitrate=2000 speed-preset=ultrafast"
        else:
            # Windows에서는 소프트웨어 인코더 사용
            encoder = "x264enc tune=zerolatency bitrate=2000 speed-preset=ultrafast"

        pipeline = (
            f"appsrc ! "
            f"videoconvert ! "
            f"video/x-raw,format=I420,width={width},height={height},framerate={int(fps)}/1 ! "
            f"{encoder} ! "
            f"mp4mux ! "
            f"filesink location={filename}"
        )

        return pipeline

    def run(self):
        """카메라 스트림 실행"""
        while self.is_running:
            cap = None
            try:
                # GStreamer 파이프라인으로 RTSP 스트림 연결
                pipeline = self.create_gstreamer_pipeline(self.config.rtsp_url)
                print(f"[Camera {self.camera_index+1}] GStreamer 파이프라인: {pipeline}")

                # cv2.CAP_GSTREAMER 백엔드 사용
                cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)

                if not cap.isOpened():
                    raise Exception("카메라 연결 실패")

                self.statusUpdate.emit(f"연결됨: {self.config.name}", self.camera_index)
                self.reconnect_count = 0

                # FPS 정보 가져오기
                fps = cap.get(cv2.CAP_PROP_FPS)
                if fps == 0 or fps > 60 or fps < 10:
                    fps = 25  # 기본 FPS (10 미만이거나 0, 60 초과시 25로 설정)

                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

                # 프레임 크기가 0인 경우 기본값 설정
                if width == 0 or height == 0:
                    width = 1920
                    height = 1080
                    print(f"[Camera {self.camera_index+1}] 프레임 크기를 가져올 수 없음. 기본값 사용: {width}x{height}")

                print(f"[Camera {self.camera_index+1}] 스트림 정보 - FPS: {fps}, 해상도: {width}x{height}")

                frame_count = 0
                while self.is_running:
                    ret, frame = cap.read()

                    if not ret:
                        self.statusUpdate.emit("프레임 읽기 실패", self.camera_index)
                        break

                    # 프레임 전송
                    self.frameReady.emit(frame.copy(), self.camera_index)

                    # 녹화 처리 - is_recording 플래그만 확인 (전체 녹화 버튼으로 제어)
                    if self.is_recording:
                        self.handle_recording(frame, fps, width, height)
                        frame_count += 1
                        # 매 30프레임마다 녹화 상태 출력
                        if frame_count % 30 == 0:
                            print(f"[Camera {self.camera_index+1}] 녹화 중... ({frame_count} 프레임)")

                    # CPU 부하 감소를 위한 짧은 대기
                    self.msleep(30)

            except Exception as e:
                self.statusUpdate.emit(f"오류: {str(e)}", self.camera_index)
                self.reconnect_count += 1

                if self.reconnect_count < self.max_reconnect:
                    self.statusUpdate.emit(f"재연결 시도 {self.reconnect_count}/{self.max_reconnect}", self.camera_index)
                    time.sleep(5)
                else:
                    self.statusUpdate.emit("연결 실패", self.camera_index)
                    break

            finally:
                if cap:
                    cap.release()
                if self.video_writer:
                    self.video_writer.release()
                    self.video_writer = None

    def handle_recording(self, frame, fps, width, height):
        """녹화 처리"""
        current_time = datetime.now()

        # 세그먼트 시간 체크 및 새 파일 생성
        if self.last_segment_time is None or \
           (current_time - self.last_segment_time).total_seconds() > self.segment_minutes * 60:

            if self.video_writer:
                self.video_writer.release()

            # 녹화 경로 확인 및 생성
            os.makedirs(self.save_path, exist_ok=True)

            # 새 파일명 생성
            timestamp = current_time.strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(
                self.save_path,
                f"{self.config.name.replace(' ', '_')}_{timestamp}.mp4"
            )

            # GStreamer 파이프라인으로 비디오 라이터 생성
            try:
                # GStreamer 파이프라인 생성
                pipeline = self.create_recording_pipeline(filename, fps, width, height)
                print(f"[Camera {self.camera_index+1}] 녹화 파이프라인: {pipeline}")

                # cv2.CAP_GSTREAMER 백엔드로 VideoWriter 생성
                self.video_writer = cv2.VideoWriter(pipeline, cv2.CAP_GSTREAMER, 0, fps, (width, height))

                if self.video_writer.isOpened():
                    self.last_segment_time = current_time
                    self.writer_size = (width, height)  # VideoWriter 크기 저장
                    self.statusUpdate.emit(f"녹화 시작: {os.path.basename(filename)}", self.camera_index)
                    print(f"[Camera {self.camera_index+1}] 녹화 파일 생성 성공: {filename}")
                    print(f"  - GStreamer 백엔드, FPS: {fps}, 해상도: {width}x{height}")
                else:
                    print(f"[Camera {self.camera_index+1}] GStreamer VideoWriter 열기 실패")
                    self.video_writer = None

                    # 폴백: 일반 코덱 사용
                    print(f"[Camera {self.camera_index+1}] 일반 코덱으로 폴백 시도...")
                    fourcc = cv2.VideoWriter_fourcc(*'MJPG')
                    self.video_writer = cv2.VideoWriter(filename.replace('.mp4', '.avi'), fourcc, fps, (width, height))

                    if self.video_writer.isOpened():
                        self.last_segment_time = current_time
                        self.writer_size = (width, height)
                        self.statusUpdate.emit(f"녹화 시작 (MJPG): {os.path.basename(filename)}", self.camera_index)
                        print(f"[Camera {self.camera_index+1}] MJPG 코덱으로 녹화 시작")
                    else:
                        self.video_writer = None
                        print(f"[Camera {self.camera_index+1}] 녹화 실패: VideoWriter를 열 수 없음")

            except Exception as e:
                print(f"[Camera {self.camera_index+1}] 녹화 파이프라인 생성 오류: {e}")
                if self.video_writer:
                    self.video_writer.release()
                    self.video_writer = None

        # 프레임 저장
        if self.video_writer and self.video_writer.isOpened():
            # 프레임 크기 확인 및 조정
            h, w = frame.shape[:2]
            if hasattr(self, 'writer_size'):
                writer_w, writer_h = self.writer_size
                if w != writer_w or h != writer_h:
                    # 크기가 다르면 리사이즈
                    frame = cv2.resize(frame, (writer_w, writer_h))

            # BGR 형식 확인 (OpenCV 기본 형식)
            if len(frame.shape) == 2:  # 그레이스케일인 경우
                frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            elif frame.shape[2] == 4:  # BGRA인 경우
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

            success = self.video_writer.write(frame)
            if not success and self.first_write_error:
                print(f"[Camera {self.camera_index+1}] 프레임 쓰기 실패")
                print(f"  - Frame shape: {frame.shape}")
                print(f"  - Frame dtype: {frame.dtype}")
                print(f"  - Writer size: {self.writer_size if hasattr(self, 'writer_size') else 'Unknown'}")
                print(f"  - Frame min/max: {frame.min()}/{frame.max()}")
                self.first_write_error = False

    def start_recording(self):
        """녹화 시작"""
        self.is_recording = True
        print(f"[Camera {self.camera_index+1}] 녹화 플래그 설정: True")
        print(f"[Camera {self.camera_index+1}] 녹화 경로: {self.save_path}")

    def stop_recording(self):
        """녹화 중지"""
        self.is_recording = False
        print(f"[Camera {self.camera_index+1}] 녹화 플래그 설정: False")
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None
            print(f"[Camera {self.camera_index+1}] 비디오 라이터 해제")

    def stop(self):
        """스레드 중지"""
        self.is_running = False
        self.wait()

class CameraWidget(QLabel):
    """카메라 뷰 위젯"""

    def __init__(self, camera_index: int):
        super().__init__()
        self.camera_index = camera_index
        self.setScaledContents(True)
        self.setStyleSheet("border: 2px solid #333; background-color: #000;")
        self.setMinimumSize(320, 240)

        # 크기 정책 설정 - 위젯이 가능한 모든 공간을 사용하도록
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 기본 이미지 표시
        self.show_no_signal()

    def show_no_signal(self):
        """신호 없음 표시"""
        pixmap = QPixmap(320, 240)
        pixmap.fill(Qt.black)
        painter = QPainter(pixmap)
        painter.setPen(Qt.white)
        painter.setFont(QFont("Arial", 14))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, f"Camera {self.camera_index + 1}\nNo Signal")
        painter.end()
        self.setPixmap(pixmap)

    def update_frame(self, frame: np.ndarray):
        """프레임 업데이트"""
        height, width, channel = frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        self.setPixmap(QPixmap.fromImage(q_image))

class NVRMainWindow(QMainWindow):
    """OpenCV + GStreamer 기반 NVR 메인 윈도우"""

    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.system_monitor = SystemMonitor()
        self.camera_threads = []
        self.camera_widgets = []

        # GStreamer 백엔드 확인
        self.check_gstreamer_backend()

        self.init_ui()
        self.setup_timers()

    def check_gstreamer_backend(self):
        """GStreamer 백엔드 사용 가능 확인"""
        backend_info = cv2.getBuildInformation()
        if "GStreamer" in backend_info:
            print("OpenCV GStreamer 백엔드 지원 확인됨")
            print("-" * 50)
            # GStreamer 관련 정보 출력
            for line in backend_info.split('\n'):
                if 'GStreamer' in line:
                    print(line.strip())
            print("-" * 50)
        else:
            print("경고: OpenCV가 GStreamer 백엔드를 지원하지 않습니다.")
            print("GStreamer를 사용하려면 OpenCV를 다시 컴파일해야 할 수 있습니다.")

    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle("NVR System - OpenCV + GStreamer")
        self.setGeometry(100, 100, 980, 630)

        # 메인 위젯
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)

        # 툴바
        toolbar = self.create_toolbar()
        main_layout.addWidget(toolbar)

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

        # 전체 녹화 버튼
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
        except Exception as e:
            print(f"시스템 모니터링 오류: {e}")
            self.status_label.setText("시스템 모니터링 일시 중단")

    def start_camera(self, index: int):
        """카메라 시작"""
        camera_config = self.config_manager.get_camera(index)

        if not camera_config or not camera_config.rtsp_url:
            QMessageBox.warning(self, "경고", f"카메라 {index + 1}의 RTSP URL이 설정되지 않았습니다.")
            return

        # 기존 스레드 중지
        self.stop_camera(index)

        # 카메라 스레드 리스트 크기 조정
        while len(self.camera_threads) <= index:
            self.camera_threads.append(None)

        # 새 스레드 생성 및 시작
        thread = CameraThread(
            index,
            camera_config,
            self.config_manager.config.video_save_path,
            self.config_manager.config.video_segment_minutes
        )

        thread.frameReady.connect(self.update_camera_frame)
        thread.statusUpdate.connect(self.update_camera_status)

        self.camera_threads[index] = thread
        thread.start()

        print(f"Camera {index + 1} 시작됨 (GStreamer 백엔드)")

        # 녹화 시작 (설정된 경우)
        if camera_config.recording:
            print(f"Camera {index + 1}: 설정에 따라 자동 녹화 시작")
            thread.start_recording()

    def stop_camera(self, index: int):
        """카메라 중지"""
        if index < len(self.camera_threads) and self.camera_threads[index]:
            self.camera_threads[index].stop()
            self.camera_threads[index] = None
            self.camera_widgets[index].show_no_signal()

    def update_camera_frame(self, frame: np.ndarray, camera_index: int):
        """카메라 프레임 업데이트"""
        if camera_index < len(self.camera_widgets):
            self.camera_widgets[camera_index].update_frame(frame)

    def update_camera_status(self, status: str, camera_index: int):
        """카메라 상태 업데이트"""
        print(f"Camera {camera_index + 1}: {status}")

    def toggle_all_recording(self):
        """전체 녹화 토글"""
        is_recording = self.record_all_btn.text() == "전체 녹화 시작"

        # 녹화 경로 생성
        if is_recording:
            os.makedirs(self.config_manager.config.video_save_path, exist_ok=True)
            print(f"녹화 경로 확인: {self.config_manager.config.video_save_path}")

        recording_count = 0
        for i in range(len(self.camera_widgets)):  # 모든 카메라 인덱스 확인
            if i < len(self.camera_threads) and self.camera_threads[i]:
                thread = self.camera_threads[i]
                if thread.isRunning():
                    if is_recording:
                        print(f"Camera {i+1}: 녹화 시작")
                        thread.start_recording()
                        recording_count += 1
                    else:
                        print(f"Camera {i+1}: 녹화 중지")
                        thread.stop_recording()

        if is_recording and recording_count == 0:
            QMessageBox.warning(self, "경고", "실행 중인 카메라가 없습니다.")
            return

        self.record_all_btn.setText("전체 녹화 중지" if is_recording else "전체 녹화 시작")

        if is_recording:
            QMessageBox.information(self, "녹화 시작", f"{recording_count}개 카메라 녹화를 시작했습니다.\n경로: {self.config_manager.config.video_save_path}")
        else:
            QMessageBox.information(self, "녹화 중지", "모든 카메라 녹화를 중지했습니다.")

    def change_layout(self, count: int):
        """레이아웃 변경"""
        # 모든 위젯 숨기기
        for widget in self.camera_widgets:
            widget.hide()

        # 그리드 stretch 초기화
        for i in range(2):
            self.camera_grid.setRowStretch(i, 0)
            self.camera_grid.setColumnStretch(i, 0)

        # 선택된 개수만큼 표시
        if count == 1:
            self.camera_widgets[0].show()
            self.camera_grid.addWidget(self.camera_widgets[0], 0, 0, 1, 2)
            self.camera_grid.setRowStretch(0, 1)
            self.camera_grid.setColumnStretch(0, 1)
            self.camera_grid.setColumnStretch(1, 1)
        else:
            for i in range(min(count, 4)):
                self.camera_widgets[i].show()
                row = i // 2
                col = i % 2
                self.camera_grid.addWidget(self.camera_widgets[i], row, col)
                self.camera_grid.setRowStretch(row, 1)
                self.camera_grid.setColumnStretch(col, 1)

    def open_settings(self):
        """설정 대화상자 열기"""
        dialog = SettingsDialog(self.config_manager, self)
        if dialog.exec_():
            # 설정 저장
            self.config_manager.save_config()

    def show_about(self):
        """프로그램 정보 표시"""
        QMessageBox.about(
            self,
            "NVR System",
            "NVR System v1.0\n"
            "OpenCV + GStreamer 버전\n\n"
            "RTSP 카메라 모니터링 및 녹화 시스템\n"
            "GStreamer 백엔드를 사용한 하드웨어 가속 지원"
        )

    def closeEvent(self, event):
        """종료 이벤트"""
        # 모든 카메라 스레드 중지
        for thread in self.camera_threads:
            if thread:
                thread.stop()

        event.accept()

class SettingsDialog(QDialog):
    """설정 대화상자"""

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

        # 고급 설정 탭
        advanced_tab = self.create_advanced_tab()
        tabs.addTab(advanced_tab, "고급 설정")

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

            form_layout.addRow("활성화:", enabled_cb)
            form_layout.addRow("이름:", name_edit)
            form_layout.addRow("RTSP URL:", url_edit)
            form_layout.addRow("녹화:", recording_cb)

            group.setLayout(form_layout)
            layout.addWidget(group)

            self.camera_forms.append({
                'enabled': enabled_cb,
                'name': name_edit,
                'url': url_edit,
                'recording': recording_cb
            })

        layout.addStretch()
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
        self.format_combo.setCurrentText(self.config_manager.config.recording_format)

        # 코덱
        self.codec_combo = QComboBox()
        self.codec_combo.addItems(["h264", "h265", "mjpeg"])
        self.codec_combo.setCurrentText(self.config_manager.config.codec)

        # 비트레이트
        self.bitrate_spin = QSpinBox()
        self.bitrate_spin.setRange(500, 10000)
        self.bitrate_spin.setValue(self.config_manager.config.bitrate)
        self.bitrate_spin.setSuffix(" kbps")

        layout.addRow("저장 경로:", path_layout)
        layout.addRow("세그먼트 길이:", self.segment_spin)
        layout.addRow("녹화 포맷:", self.format_combo)
        layout.addRow("코덱:", self.codec_combo)
        layout.addRow("비트레이트:", self.bitrate_spin)

        return widget

    def create_advanced_tab(self):
        """고급 설정 탭 생성"""
        widget = QWidget()
        layout = QFormLayout(widget)

        # FPS 제한
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 60)
        self.fps_spin.setValue(self.config_manager.config.fps_limit)

        # 버퍼 크기
        self.buffer_spin = QSpinBox()
        self.buffer_spin.setRange(256, 8192)
        self.buffer_spin.setValue(self.config_manager.config.buffer_size)
        self.buffer_spin.setSuffix(" KB")

        # 재연결 간격
        self.reconnect_spin = QSpinBox()
        self.reconnect_spin.setRange(1, 60)
        self.reconnect_spin.setValue(self.config_manager.config.reconnect_interval)
        self.reconnect_spin.setSuffix(" 초")

        # 최대 재연결 시도
        self.max_reconnect_spin = QSpinBox()
        self.max_reconnect_spin.setRange(1, 100)
        self.max_reconnect_spin.setValue(self.config_manager.config.max_reconnect_attempts)

        # 모션 감지
        self.motion_cb = QCheckBox("모션 감지 활성화")
        self.motion_cb.setChecked(self.config_manager.config.motion_detection)

        # 모션 감지 민감도
        self.motion_sensitivity_slider = QSlider(Qt.Horizontal)
        self.motion_sensitivity_slider.setRange(0, 100)
        self.motion_sensitivity_slider.setValue(self.config_manager.config.motion_sensitivity)
        self.motion_sensitivity_label = QLabel(f"{self.config_manager.config.motion_sensitivity}%")
        self.motion_sensitivity_slider.valueChanged.connect(
            lambda v: self.motion_sensitivity_label.setText(f"{v}%")
        )

        sensitivity_layout = QHBoxLayout()
        sensitivity_layout.addWidget(self.motion_sensitivity_slider)
        sensitivity_layout.addWidget(self.motion_sensitivity_label)

        layout.addRow("FPS 제한:", self.fps_spin)
        layout.addRow("버퍼 크기:", self.buffer_spin)
        layout.addRow("재연결 간격:", self.reconnect_spin)
        layout.addRow("최대 재연결 시도:", self.max_reconnect_spin)
        layout.addRow("", self.motion_cb)
        layout.addRow("모션 감지 민감도:", sensitivity_layout)

        return widget

    def browse_save_path(self):
        """저장 경로 찾아보기"""
        path = QFileDialog.getExistingDirectory(self, "녹화 저장 경로 선택")
        if path:
            self.save_path_edit.setText(path)

    def save_settings(self):
        """설정 저장"""
        # 카메라 설정 저장
        for i, form in enumerate(self.camera_forms):
            camera = self.config_manager.config.cameras[i]
            camera.enabled = form['enabled'].isChecked()
            camera.name = form['name'].text()
            camera.rtsp_url = form['url'].text()
            camera.recording = form['recording'].isChecked()

        # 녹화 설정 저장
        self.config_manager.config.video_save_path = self.save_path_edit.text()
        self.config_manager.config.video_segment_minutes = self.segment_spin.value()
        self.config_manager.config.recording_format = self.format_combo.currentText()
        self.config_manager.config.codec = self.codec_combo.currentText()
        self.config_manager.config.bitrate = self.bitrate_spin.value()

        # 고급 설정 저장
        self.config_manager.config.fps_limit = self.fps_spin.value()
        self.config_manager.config.buffer_size = self.buffer_spin.value()
        self.config_manager.config.reconnect_interval = self.reconnect_spin.value()
        self.config_manager.config.max_reconnect_attempts = self.max_reconnect_spin.value()
        self.config_manager.config.motion_detection = self.motion_cb.isChecked()
        self.config_manager.config.motion_sensitivity = self.motion_sensitivity_slider.value()

        self.accept()

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    window = NVRMainWindow()
    window.show()

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()