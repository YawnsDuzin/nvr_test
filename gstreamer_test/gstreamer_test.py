#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import platform
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QLineEdit,
                             QComboBox, QSpinBox, QCheckBox, QGroupBox,
                             QTextEdit, QScrollArea, QSlider, QTabWidget,
                             QFormLayout, QMessageBox, QDoubleSpinBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt5.QtGui import QImage, QPixmap, QPalette, QColor

# GStreamer imports
try:
    import gi
    gi.require_version('Gst', '1.0')
    gi.require_version('GstVideo', '1.0')
    from gi.repository import Gst, GstVideo, GLib
except ImportError as e:
    print(f"Error importing GStreamer: {e}")
    print("Please install GStreamer and PyGObject")
    sys.exit(1)

# Initialize GStreamer
Gst.init(None)

class VideoWidget(QLabel):
    """Widget for displaying video stream"""
    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 480)
        self.setStyleSheet("QLabel { background-color: black; }")
        self.setAlignment(Qt.AlignCenter)
        self.setText("No Video Stream")
        self.setScaledContents(True)

class GStreamerThread(QThread):
    """Thread for running GStreamer pipeline"""
    frame_ready = pyqtSignal(QImage)
    error_occurred = pyqtSignal(str)
    state_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.pipeline = None
        self.pipeline_string = ""
        self.is_running = False

    def set_pipeline(self, pipeline_string):
        """Set the pipeline string"""
        self.pipeline_string = pipeline_string

    def run(self):
        """Run the GStreamer pipeline"""
        try:
            if not self.pipeline_string:
                self.error_occurred.emit("Pipeline string is empty")
                return

            # Create pipeline
            self.pipeline = Gst.parse_launch(self.pipeline_string)

            # Set up bus
            bus = self.pipeline.get_bus()
            bus.add_signal_watch()
            bus.connect("message", self.on_message)

            # Start playing
            ret = self.pipeline.set_state(Gst.State.PLAYING)
            if ret == Gst.StateChangeReturn.FAILURE:
                self.error_occurred.emit("Failed to start pipeline")
                return

            self.is_running = True
            self.state_changed.emit("Playing")

            # Run main loop
            loop = GLib.MainLoop()
            loop.run()

        except Exception as e:
            self.error_occurred.emit(f"Pipeline error: {str(e)}")

    def on_message(self, bus, message):
        """Handle GStreamer messages"""
        msg_type = message.type

        if msg_type == Gst.MessageType.ERROR:
            err, debug_info = message.parse_error()
            self.error_occurred.emit(f"Error: {err.message}\nDebug: {debug_info}")
            self.stop_pipeline()

        elif msg_type == Gst.MessageType.EOS:
            self.state_changed.emit("End of Stream")
            self.stop_pipeline()

        elif msg_type == Gst.MessageType.STATE_CHANGED:
            old_state, new_state, pending_state = message.parse_state_changed()
            if message.src == self.pipeline:
                self.state_changed.emit(f"State: {new_state.value_nick}")

    def stop_pipeline(self):
        """Stop the pipeline"""
        self.is_running = False
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
        self.quit()

class GStreamerTestApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.gst_thread = None
        self.init_ui()
        self.load_default_values()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("GStreamer Test Application")
        self.setGeometry(100, 100, 1200, 800)

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        main_layout = QVBoxLayout(central_widget)

        # Top section - Video display
        video_group = QGroupBox("Video Stream")
        video_layout = QVBoxLayout()

        self.video_widget = VideoWidget()
        video_layout.addWidget(self.video_widget)

        # Control buttons
        control_layout = QHBoxLayout()
        self.btn_start = QPushButton("Start Stream")
        self.btn_stop = QPushButton("Stop Stream")
        self.btn_stop.setEnabled(False)
        self.btn_start.clicked.connect(self.start_stream)
        self.btn_stop.clicked.connect(self.stop_stream)

        control_layout.addWidget(self.btn_start)
        control_layout.addWidget(self.btn_stop)
        control_layout.addStretch()

        video_layout.addLayout(control_layout)
        video_group.setLayout(video_layout)
        main_layout.addWidget(video_group, 2)

        # Bottom section - GStreamer options
        options_group = QGroupBox("GStreamer Configuration Options")
        options_layout = QVBoxLayout()

        # Create tabs for different option categories
        self.tabs = QTabWidget()

        # Source tab
        self.create_source_tab()

        # Video Processing tab
        self.create_video_processing_tab()

        # Encoding tab
        self.create_encoding_tab()

        # Network tab
        self.create_network_tab()

        # Sink tab
        self.create_sink_tab()

        # Pipeline tab
        self.create_pipeline_tab()

        options_layout.addWidget(self.tabs)
        options_group.setLayout(options_layout)

        # Make options scrollable
        scroll_area = QScrollArea()
        scroll_area.setWidget(options_group)
        scroll_area.setWidgetResizable(True)
        main_layout.addWidget(scroll_area, 3)

        # Status bar
        self.status_label = QLabel("Ready")
        self.statusBar().addWidget(self.status_label)

    def create_source_tab(self):
        """Create source configuration tab"""
        source_widget = QWidget()
        layout = QFormLayout()

        # Source type
        self.source_type = QComboBox()
        self.source_type.addItems(["videotestsrc", "filesrc", "rtspsrc", "v4l2src", "ksvideosrc", "avfvideosrc"])
        self.source_type.currentTextChanged.connect(self.on_source_changed)
        layout.addRow("Source Type:", self.source_type)

        # RTSP URL
        self.rtsp_url = QLineEdit("rtsp://192.168.1.100:554/stream")
        layout.addRow("RTSP URL:", self.rtsp_url)

        # File path
        self.file_path = QLineEdit()
        layout.addRow("File Path:", self.file_path)

        # Test pattern
        self.test_pattern = QComboBox()
        self.test_pattern.addItems(["smpte", "snow", "black", "white", "red", "green", "blue", "checkers-1", "checkers-2", "checkers-4", "checkers-8", "circular", "blink"])
        layout.addRow("Test Pattern:", self.test_pattern)

        # Device
        self.device = QLineEdit("/dev/video0")
        layout.addRow("Device:", self.device)

        # Buffer settings
        self.latency = QSpinBox()
        self.latency.setRange(0, 10000)
        self.latency.setValue(200)
        self.latency.setSuffix(" ms")
        layout.addRow("Latency:", self.latency)

        self.buffer_size = QSpinBox()
        self.buffer_size.setRange(1, 1000)
        self.buffer_size.setValue(100)
        layout.addRow("Buffer Size:", self.buffer_size)

        # Protocol
        self.protocols = QComboBox()
        self.protocols.addItems(["tcp", "udp", "udp-mcast", "http"])
        layout.addRow("RTSP Protocol:", self.protocols)

        source_widget.setLayout(layout)
        self.tabs.addTab(source_widget, "Source")

    def create_video_processing_tab(self):
        """Create video processing tab"""
        video_widget = QWidget()
        layout = QFormLayout()

        # Resolution
        self.width = QSpinBox()
        self.width.setRange(160, 3840)
        self.width.setValue(1280)
        self.width.setSingleStep(160)
        layout.addRow("Width:", self.width)

        self.height = QSpinBox()
        self.height.setRange(120, 2160)
        self.height.setValue(720)
        self.height.setSingleStep(120)
        layout.addRow("Height:", self.height)

        # Framerate
        self.framerate = QSpinBox()
        self.framerate.setRange(1, 120)
        self.framerate.setValue(30)
        self.framerate.setSuffix(" fps")
        layout.addRow("Framerate:", self.framerate)

        # Video format
        self.video_format = QComboBox()
        self.video_format.addItems(["I420", "NV12", "RGB", "BGR", "RGBA", "BGRA", "YUY2", "UYVY"])
        layout.addRow("Video Format:", self.video_format)

        # Video effects
        self.flip_horizontal = QCheckBox("Horizontal Flip")
        layout.addRow(self.flip_horizontal)

        self.flip_vertical = QCheckBox("Vertical Flip")
        layout.addRow(self.flip_vertical)

        # Color balance
        self.brightness = QSlider(Qt.Horizontal)
        self.brightness.setRange(-100, 100)
        self.brightness.setValue(0)
        self.brightness_label = QLabel("0")
        brightness_layout = QHBoxLayout()
        brightness_layout.addWidget(self.brightness)
        brightness_layout.addWidget(self.brightness_label)
        self.brightness.valueChanged.connect(lambda v: self.brightness_label.setText(str(v)))
        layout.addRow("Brightness:", brightness_layout)

        self.contrast = QSlider(Qt.Horizontal)
        self.contrast.setRange(-100, 100)
        self.contrast.setValue(0)
        self.contrast_label = QLabel("0")
        contrast_layout = QHBoxLayout()
        contrast_layout.addWidget(self.contrast)
        contrast_layout.addWidget(self.contrast_label)
        self.contrast.valueChanged.connect(lambda v: self.contrast_label.setText(str(v)))
        layout.addRow("Contrast:", contrast_layout)

        self.saturation = QSlider(Qt.Horizontal)
        self.saturation.setRange(-100, 100)
        self.saturation.setValue(0)
        self.saturation_label = QLabel("0")
        saturation_layout = QHBoxLayout()
        saturation_layout.addWidget(self.saturation)
        saturation_layout.addWidget(self.saturation_label)
        self.saturation.valueChanged.connect(lambda v: self.saturation_label.setText(str(v)))
        layout.addRow("Saturation:", saturation_layout)

        # Scaling
        self.scale_method = QComboBox()
        self.scale_method.addItems(["nearest", "bilinear", "bicubic", "lanczos"])
        layout.addRow("Scale Method:", self.scale_method)

        # Deinterlace
        self.deinterlace = QCheckBox("Enable Deinterlacing")
        layout.addRow(self.deinterlace)

        video_widget.setLayout(layout)
        self.tabs.addTab(video_widget, "Video Processing")

    def create_encoding_tab(self):
        """Create encoding configuration tab"""
        encoding_widget = QWidget()
        layout = QFormLayout()

        # Video encoder
        self.video_encoder = QComboBox()
        if platform.system() == "Windows":
            self.video_encoder.addItems(["x264enc", "openh264enc", "vp8enc", "vp9enc", "theoraenc"])
        else:
            self.video_encoder.addItems(["x264enc", "x265enc", "openh264enc", "vp8enc", "vp9enc", "theoraenc", "omxh264enc"])
        layout.addRow("Video Encoder:", self.video_encoder)

        # Bitrate
        self.bitrate = QSpinBox()
        self.bitrate.setRange(100, 50000)
        self.bitrate.setValue(2000)
        self.bitrate.setSuffix(" kbps")
        layout.addRow("Bitrate:", self.bitrate)

        # Quality
        self.quality = QSpinBox()
        self.quality.setRange(1, 100)
        self.quality.setValue(50)
        layout.addRow("Quality:", self.quality)

        # Keyframe interval
        self.keyframe_interval = QSpinBox()
        self.keyframe_interval.setRange(1, 300)
        self.keyframe_interval.setValue(30)
        layout.addRow("Keyframe Interval:", self.keyframe_interval)

        # Profile
        self.profile = QComboBox()
        self.profile.addItems(["baseline", "main", "high"])
        layout.addRow("H264 Profile:", self.profile)

        # Preset
        self.preset = QComboBox()
        self.preset.addItems(["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"])
        self.preset.setCurrentText("medium")
        layout.addRow("Encoding Preset:", self.preset)

        # Tune
        self.tune = QComboBox()
        self.tune.addItems(["none", "film", "animation", "grain", "stillimage", "psnr", "ssim", "fastdecode", "zerolatency"])
        layout.addRow("Encoding Tune:", self.tune)

        # Container format
        self.container = QComboBox()
        self.container.addItems(["mp4", "avi", "mkv", "flv", "webm", "ts", "raw"])
        layout.addRow("Container Format:", self.container)

        encoding_widget.setLayout(layout)
        self.tabs.addTab(encoding_widget, "Encoding")

    def create_network_tab(self):
        """Create network configuration tab"""
        network_widget = QWidget()
        layout = QFormLayout()

        # Network sink
        self.network_sink = QComboBox()
        self.network_sink.addItems(["udpsink", "tcpserversink", "tcpclientsink", "rtmpsink", "rtspclientsink"])
        layout.addRow("Network Sink:", self.network_sink)

        # Host
        self.host = QLineEdit("127.0.0.1")
        layout.addRow("Host:", self.host)

        # Port
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(5000)
        layout.addRow("Port:", self.port)

        # Multicast
        self.multicast = QCheckBox("Enable Multicast")
        layout.addRow(self.multicast)

        self.multicast_group = QLineEdit("224.1.1.1")
        layout.addRow("Multicast Group:", self.multicast_group)

        # TTL
        self.ttl = QSpinBox()
        self.ttl.setRange(1, 255)
        self.ttl.setValue(64)
        layout.addRow("TTL:", self.ttl)

        # QoS
        self.qos = QCheckBox("Enable QoS")
        layout.addRow(self.qos)

        # Sync
        self.sync = QCheckBox("Enable Sync")
        self.sync.setChecked(True)
        layout.addRow(self.sync)

        # Buffer settings
        self.max_lateness = QSpinBox()
        self.max_lateness.setRange(-1, 10000)
        self.max_lateness.setValue(-1)
        self.max_lateness.setSuffix(" ms")
        layout.addRow("Max Lateness:", self.max_lateness)

        network_widget.setLayout(layout)
        self.tabs.addTab(network_widget, "Network")

    def create_sink_tab(self):
        """Create sink configuration tab"""
        sink_widget = QWidget()
        layout = QFormLayout()

        # Sink type
        self.sink_type = QComboBox()
        if platform.system() == "Windows":
            self.sink_type.addItems(["autovideosink", "d3dvideosink", "filesink", "fakesink"])
        elif platform.system() == "Darwin":
            self.sink_type.addItems(["autovideosink", "osxvideosink", "filesink", "fakesink"])
        else:
            self.sink_type.addItems(["autovideosink", "xvimagesink", "ximagesink", "waylandsink", "filesink", "fakesink"])
        layout.addRow("Sink Type:", self.sink_type)

        # Output file
        self.output_file = QLineEdit("output.mp4")
        layout.addRow("Output File:", self.output_file)

        # Display settings
        self.fullscreen = QCheckBox("Fullscreen")
        layout.addRow(self.fullscreen)

        self.force_aspect_ratio = QCheckBox("Force Aspect Ratio")
        self.force_aspect_ratio.setChecked(True)
        layout.addRow(self.force_aspect_ratio)

        # Overlay
        self.enable_overlay = QCheckBox("Enable Overlay")
        layout.addRow(self.enable_overlay)

        # Text overlay
        self.overlay_text = QLineEdit("GStreamer Test")
        layout.addRow("Overlay Text:", self.overlay_text)

        # Timestamp overlay
        self.show_timestamp = QCheckBox("Show Timestamp")
        layout.addRow(self.show_timestamp)

        sink_widget.setLayout(layout)
        self.tabs.addTab(sink_widget, "Sink")

    def create_pipeline_tab(self):
        """Create custom pipeline tab"""
        pipeline_widget = QWidget()
        layout = QVBoxLayout()

        # Pipeline mode
        mode_layout = QHBoxLayout()
        self.pipeline_mode = QComboBox()
        self.pipeline_mode.addItems(["Auto Generate", "Custom"])
        self.pipeline_mode.currentTextChanged.connect(self.on_pipeline_mode_changed)
        mode_layout.addWidget(QLabel("Pipeline Mode:"))
        mode_layout.addWidget(self.pipeline_mode)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)

        # Custom pipeline input
        self.custom_pipeline = QTextEdit()
        self.custom_pipeline.setPlaceholderText("Enter custom GStreamer pipeline here...")
        self.custom_pipeline.setEnabled(False)
        layout.addWidget(self.custom_pipeline)

        # Generated pipeline display
        layout.addWidget(QLabel("Generated Pipeline:"))
        self.generated_pipeline = QTextEdit()
        self.generated_pipeline.setReadOnly(True)
        layout.addWidget(self.generated_pipeline)

        # Generate button
        self.btn_generate = QPushButton("Generate Pipeline")
        self.btn_generate.clicked.connect(self.generate_pipeline)
        layout.addWidget(self.btn_generate)

        pipeline_widget.setLayout(layout)
        self.tabs.addTab(pipeline_widget, "Pipeline")

    def load_default_values(self):
        """Load default values"""
        self.on_source_changed(self.source_type.currentText())

    def on_source_changed(self, source_type):
        """Handle source type change"""
        # Enable/disable relevant fields based on source type
        is_rtsp = source_type == "rtspsrc"
        is_file = source_type == "filesrc"
        is_test = source_type == "videotestsrc"
        is_device = source_type in ["v4l2src", "ksvideosrc", "avfvideosrc"]

        self.rtsp_url.setEnabled(is_rtsp)
        self.file_path.setEnabled(is_file)
        self.test_pattern.setEnabled(is_test)
        self.device.setEnabled(is_device)
        self.protocols.setEnabled(is_rtsp)

    def on_pipeline_mode_changed(self, mode):
        """Handle pipeline mode change"""
        is_custom = mode == "Custom"
        self.custom_pipeline.setEnabled(is_custom)
        self.btn_generate.setEnabled(not is_custom)

    def generate_pipeline(self):
        """Generate GStreamer pipeline based on settings"""
        pipeline_parts = []

        # Source
        source_type = self.source_type.currentText()
        if source_type == "videotestsrc":
            pipeline_parts.append(f"videotestsrc pattern={self.test_pattern.currentText()}")
        elif source_type == "rtspsrc":
            pipeline_parts.append(f"rtspsrc location={self.rtsp_url.text()} latency={self.latency.value()} protocols={self.protocols.currentText()}")
        elif source_type == "filesrc":
            pipeline_parts.append(f"filesrc location={self.file_path.text()}")
            pipeline_parts.append("decodebin")
        elif source_type == "v4l2src":
            pipeline_parts.append(f"v4l2src device={self.device.text()}")
        elif source_type == "ksvideosrc":
            pipeline_parts.append("ksvideosrc")
        elif source_type == "avfvideosrc":
            pipeline_parts.append("avfvideosrc")

        # Video caps
        if source_type != "filesrc" and source_type != "rtspsrc":
            caps = f"video/x-raw,width={self.width.value()},height={self.height.value()},framerate={self.framerate.value()}/1"
            if self.video_format.currentText():
                caps += f",format={self.video_format.currentText()}"
            pipeline_parts.append(caps)

        # Video processing
        if self.flip_horizontal.isChecked() or self.flip_vertical.isChecked():
            flip_method = 0
            if self.flip_horizontal.isChecked() and self.flip_vertical.isChecked():
                flip_method = 2  # Both
            elif self.flip_horizontal.isChecked():
                flip_method = 4  # Horizontal
            elif self.flip_vertical.isChecked():
                flip_method = 5  # Vertical
            pipeline_parts.append(f"videoflip method={flip_method}")

        # Color balance
        if self.brightness.value() != 0 or self.contrast.value() != 0 or self.saturation.value() != 0:
            b = 1.0 + (self.brightness.value() / 100.0)
            c = 1.0 + (self.contrast.value() / 100.0)
            s = 1.0 + (self.saturation.value() / 100.0)
            pipeline_parts.append(f"videobalance brightness={b} contrast={c} saturation={s}")

        # Deinterlace
        if self.deinterlace.isChecked():
            pipeline_parts.append("deinterlace")

        # Text overlay
        if self.enable_overlay.isChecked() and self.overlay_text.text():
            text = self.overlay_text.text()
            pipeline_parts.append(f'textoverlay text="{text}" valignment=top halignment=left')

        # Timestamp overlay
        if self.show_timestamp.isChecked():
            pipeline_parts.append("timeoverlay")

        # Encoding (if network sink or file sink)
        if self.sink_type.currentText() == "filesink" or self.network_sink.currentText() != "":
            encoder = self.video_encoder.currentText()
            if encoder == "x264enc":
                pipeline_parts.append(f"x264enc bitrate={self.bitrate.value()} key-int-max={self.keyframe_interval.value()} speed-preset={self.preset.currentText()} tune={self.tune.currentText()}")
            elif encoder == "openh264enc":
                pipeline_parts.append(f"openh264enc bitrate={self.bitrate.value() * 1000}")
            else:
                pipeline_parts.append(encoder)

            # Muxer for file output
            if self.sink_type.currentText() == "filesink":
                container = self.container.currentText()
                if container == "mp4":
                    pipeline_parts.append("mp4mux")
                elif container == "avi":
                    pipeline_parts.append("avimux")
                elif container == "mkv":
                    pipeline_parts.append("matroskamux")
                elif container == "flv":
                    pipeline_parts.append("flvmux")
                elif container == "webm":
                    pipeline_parts.append("webmmux")
                elif container == "ts":
                    pipeline_parts.append("mpegtsmux")

        # Sink
        sink_type = self.sink_type.currentText()
        if sink_type == "filesink":
            pipeline_parts.append(f"filesink location={self.output_file.text()}")
        elif sink_type == "fakesink":
            pipeline_parts.append("fakesink")
        else:
            sink_props = []
            if self.sync.isChecked():
                sink_props.append("sync=true")
            if self.force_aspect_ratio.isChecked():
                sink_props.append("force-aspect-ratio=true")
            props = " ".join(sink_props)
            pipeline_parts.append(f"{sink_type} {props}")

        # Join pipeline
        pipeline = " ! ".join(pipeline_parts)
        self.generated_pipeline.setPlainText(pipeline)
        return pipeline

    def get_pipeline_string(self):
        """Get the current pipeline string"""
        if self.pipeline_mode.currentText() == "Custom":
            return self.custom_pipeline.toPlainText()
        else:
            return self.generate_pipeline()

    def start_stream(self):
        """Start the video stream"""
        try:
            pipeline_string = self.get_pipeline_string()
            if not pipeline_string:
                QMessageBox.warning(self, "Warning", "Pipeline string is empty")
                return

            # Create and start GStreamer thread
            self.gst_thread = GStreamerThread()
            self.gst_thread.set_pipeline(pipeline_string)
            self.gst_thread.error_occurred.connect(self.on_error)
            self.gst_thread.state_changed.connect(self.on_state_changed)
            self.gst_thread.start()

            # Update UI
            self.btn_start.setEnabled(False)
            self.btn_stop.setEnabled(True)
            self.status_label.setText("Starting stream...")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to start stream: {str(e)}")

    def stop_stream(self):
        """Stop the video stream"""
        if self.gst_thread and self.gst_thread.isRunning():
            self.gst_thread.stop_pipeline()
            self.gst_thread.wait()

        # Update UI
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.status_label.setText("Stream stopped")
        self.video_widget.setText("No Video Stream")

    def on_error(self, error_msg):
        """Handle GStreamer errors"""
        QMessageBox.critical(self, "GStreamer Error", error_msg)
        self.stop_stream()

    def on_state_changed(self, state):
        """Handle GStreamer state changes"""
        self.status_label.setText(f"Pipeline state: {state}")

    def closeEvent(self, event):
        """Handle window close event"""
        self.stop_stream()
        event.accept()

def main():
    """Main function"""
    app = QApplication(sys.argv)

    # Set application style
    app.setStyle("Fusion")

    # Create and show main window
    window = GStreamerTestApp()
    window.show()

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()