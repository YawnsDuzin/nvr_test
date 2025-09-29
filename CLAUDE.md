# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Python-based NVR (Network Video Recorder) system optimized for Raspberry Pi, supporting 1-4 RTSP cameras with two implementation options:
- **OpenCV + PyQt5** (`nvr_opencv.py`): Universal solution with software decoding, easier setup
- **GStreamer + PyQt5** (`nvr_gstreamer.py`): Recommended for Raspberry Pi with hardware acceleration support

## Key Commands

### Running the Application

```bash
# OpenCV version
python3 nvr_opencv.py

# GStreamer version (recommended for Raspberry Pi)
python3 nvr_gstreamer.py

# Test RTSP connection
python3 test_rtsp_simple.py [rtsp_url]
python3 test_rtsp_gstreamer.py [rtsp_url]

# Check platform capabilities
python3 platform_utils.py
```

### Installation

```bash
# Raspberry Pi - auto-detects OS version and installs appropriate packages
bash install_raspberrypi_unix.sh

# Windows - OpenCV version only
pip install -r requirements_windows.txt

# For GStreamer on Windows (advanced)
# See install_gstreamer_windows.md for MSYS2 setup
```

### Configuration

Edit `nvr_config.json` to configure cameras:
```json
{
  "cameras": [
    {
      "enabled": true,
      "rtsp_url": "rtsp://username:password@ip:port/stream",
      "name": "Camera 1",
      "recording": true
    }
  ],
  "video_save_path": "./recordings",
  "video_segment_minutes": 10
}
```

## Architecture Overview

### Core Components

1. **Main Applications**
   - `nvr_opencv.py`: OpenCV-based implementation with software decoding
   - `nvr_gstreamer.py`: GStreamer-based with hardware acceleration support

2. **Support Modules**
   - `config_manager.py`: JSON configuration with dataclasses (CameraConfig, NVRConfig)
   - `system_monitor.py`: Real-time system metrics (CPU, memory, temperature, disk, network)
   - `platform_utils.py`: Platform detection and optimal codec selection

3. **Testing & Utilities**
   - `test_rtsp_simple.py`: Basic RTSP connectivity test with decodebin
   - `test_rtsp_gstreamer.py`: Comprehensive pipeline testing with multiple configurations
   - `test_opencv_recording.py`: OpenCV recording functionality test
   - `image_recorder.py`: Standalone image capture utility

### Critical Implementation Details

**GStreamer Pipeline Architecture (Current):**
```
RTSP → H264 Parse → Tee → Display Branch (decode → convert → sink)
                      └→ Recording Branch (direct copy → mp4mux → file)
```
- Recording uses direct stream copy (no re-encoding) to minimize CPU load
- v4l2h264enc avoided due to resource conflicts with multiple cameras
- Fallback to x264enc with ultrafast preset if re-encoding needed

**Recording Behavior:**
- Files are created immediately when recording starts (not on-demand)
- Segment rotation requires pipeline restart (filesink location cannot be changed while running)
- Recording toggle recreates pipeline with/without recording branch

**Window Handle Management:**
- Uses sync-message handler for prepare-window-handle
- Fallback to iterate_sinks for autovideosink
- Window handle set after pipeline reaches PLAYING state

### Known Issues and Workarounds

1. **v4l2h264enc Resource Error**
   - Issue: "Failed to process frame" with multiple cameras
   - Solution: Use direct stream copy or x264enc instead

2. **GstAutoVideoSink Properties**
   - Issue: No direct window-handle or video-sink property
   - Solution: Iterate through sinks or let it create separate window

3. **filesink Location Change**
   - Issue: Cannot change location while pipeline is running
   - Solution: Initialize with actual filename, restart pipeline for segments

4. **v4l2h264dec Negotiation**
   - Issue: "not-negotiated" error with some RTSP streams
   - Solution: Use decodebin for automatic decoder selection

### Platform-Specific Notes

**Raspberry Pi:**
- GPU memory should be set to 128MB in /boot/config.txt
- Bullseye/Bookworm: V4L2 codecs available but problematic
- Currently using software decoding (avdec_h264) for stability
- Direct stream copy for recording to minimize CPU usage

**Windows:**
- OpenCV version recommended for development
- GStreamer requires MSYS2 environment setup
- DLL paths must be added for GStreamer (see nvr_gstreamer.py:6-11)

### Performance Guidelines

**Raspberry Pi 4 (4GB):**
- Up to 4 cameras at 1080p with direct stream copy recording
- CPU usage: ~20-30% per camera with software decode
- Memory: ~200MB per camera

**Raspberry Pi 3B+:**
- Up to 2 cameras at 720p
- Reduce resolution or FPS if CPU exceeds 80%

### Debug Commands

```bash
# Enable GStreamer debugging
GST_DEBUG=3 python3 nvr_gstreamer.py

# Debug specific elements
GST_DEBUG=rtspsrc:5,rtph264depay:5 python3 nvr_gstreamer.py

# Monitor system resources
watch -n 1 'vcgencmd measure_temp && free -h && df -h'
```

## Testing and Development

### Test Scripts
- `test_rtsp_simple.py`: Basic RTSP connectivity test with decodebin
- `test_rtsp_gstreamer.py`: Comprehensive pipeline testing with multiple configurations
- `platform_utils.py`: Check platform capabilities and available GStreamer elements

### Common Development Tasks

```bash
# Test single camera
python3 test_rtsp_simple.py rtsp://user:pass@ip:port/stream

# Check available codecs
python3 platform_utils.py

# Run with debug output
GST_DEBUG=3 python3 nvr_gstreamer.py

# Monitor resource usage
htop  # or top
```

## Configuration Management

### Key Configuration Classes
- `NVRConfig`: Main configuration container with all settings
- `CameraConfig`: Individual camera settings (enabled, rtsp_url, name, recording)
- `ConfigManager`: Handles loading/saving JSON configuration

### Important Settings
- `video_segment_minutes`: Recording file rotation interval
- `buffer_size`: Network buffer size (affects latency vs stability)
- `gstreamer_pipeline_type`: "hardware" or "software"
- `codec`: Video codec selection (h264 recommended)

## Troubleshooting Guide

### RTSP Connection Issues
1. Verify URL format: `rtsp://username:password@ip:port/stream`
2. Check network connectivity: `ping camera_ip`
3. Test with VLC: `vlc rtsp://...`
4. Try TCP protocol: Already configured in pipeline with `protocols=tcp`

### High CPU Usage
1. Check if hardware acceleration is active: `python3 platform_utils.py`
2. Reduce camera count or resolution
3. Use GStreamer version instead of OpenCV
4. Enable GPU memory split on Raspberry Pi (128MB recommended)

### Recording Issues
1. Check disk space: `df -h`
2. Verify write permissions: `ls -la recordings/`
3. Monitor disk I/O: Check system monitor for write speeds
4. Segment rotation: Files rotate every `video_segment_minutes`

### GStreamer Pipeline Failures
1. Use decodebin for automatic decoder selection (current implementation)
2. Check element availability: `gst-inspect-1.0 element_name`
3. Enable debug output: `GST_DEBUG=3`
4. Fallback to software decoding if hardware fails

## Important Implementation Notes

1. **Pipeline Restart Required**: Recording toggle and segment rotation require full pipeline restart due to filesink limitations
2. **Sequential Camera Start**: Cameras start with 500ms delay to avoid resource conflicts
3. **Direct Stream Copy**: Recording uses stream copy (no re-encoding) to minimize CPU usage
4. **Auto-Recovery**: 5-second reconnection on stream failure
5. **Window Handle**: Set via sync-message handler for proper widget embedding

## User Instructions

답변은 무조건 한글로 해줘.