import platform
import os
import sys

def get_platform_info():
    """플랫폼 정보 가져오기"""
    info = {
        'system': platform.system(),  # Windows, Linux, Darwin
        'machine': platform.machine(),  # x86_64, armv7l, aarch64
        'python_version': platform.python_version(),
        'is_raspberry_pi': False,
        'pi_model': None,
        'os_version': None,
        'gstreamer_backend': 'software'  # software, omx, v4l2
    }
    
    # 라즈베리파이 체크
    if info['system'] == 'Linux':
        # 라즈베리파이 모델 체크
        try:
            with open('/proc/device-tree/model', 'r') as f:
                model = f.read().strip()
                if 'Raspberry Pi' in model:
                    info['is_raspberry_pi'] = True
                    info['pi_model'] = model
        except:
            pass
        
        # OS 버전 체크
        try:
            with open('/etc/os-release', 'r') as f:
                for line in f:
                    if line.startswith('VERSION_CODENAME='):
                        info['os_version'] = line.split('=')[1].strip().strip('"')
                        break
        except:
            pass
        
        # GStreamer 백엔드 결정
        if info['is_raspberry_pi']:
            if info['os_version'] in ['buster', 'stretch']:
                # 구버전: OMX 사용
                info['gstreamer_backend'] = 'omx'
            else:
                # Bullseye 이상: V4L2 사용
                info['gstreamer_backend'] = 'v4l2'
    
    return info

def get_gstreamer_elements():
    """사용 가능한 GStreamer 요소 확인"""
    try:
        import gi
        gi.require_version('Gst', '1.0')
        from gi.repository import Gst
        Gst.init(None)
        
        elements = {
            # 디코더
            'omxh264dec': Gst.ElementFactory.find('omxh264dec') is not None,
            'v4l2h264dec': Gst.ElementFactory.find('v4l2h264dec') is not None,
            'avdec_h264': Gst.ElementFactory.find('avdec_h264') is not None,
            
            # 인코더
            'omxh264enc': Gst.ElementFactory.find('omxh264enc') is not None,
            'v4l2h264enc': Gst.ElementFactory.find('v4l2h264enc') is not None,
            'x264enc': Gst.ElementFactory.find('x264enc') is not None,
            
            # 비디오 싱크
            'autovideosink': Gst.ElementFactory.find('autovideosink') is not None,
            'glimagesink': Gst.ElementFactory.find('glimagesink') is not None,
            'ximagesink': Gst.ElementFactory.find('ximagesink') is not None,
            'xvimagesink': Gst.ElementFactory.find('xvimagesink') is not None,
            'd3dvideosink': Gst.ElementFactory.find('d3dvideosink') is not None,
            'd3d11videosink': Gst.ElementFactory.find('d3d11videosink') is not None,
        }
        
        return elements
    except:
        return {}

def get_optimal_pipeline_elements():
    """최적의 파이프라인 요소 선택"""
    info = get_platform_info()
    elements = get_gstreamer_elements()
    
    pipeline_config = {
        'decoder': 'avdec_h264',  # 기본값
        'encoder': 'x264enc',
        'videosink': 'autovideosink',
        'hardware_accelerated': False
    }
    
    if info['is_raspberry_pi']:
        # 라즈베리파이: 하드웨어 가속 우선 사용 (스트리밍만 할 때는 정상 동작)
        # v4l2h264dec > omxh264dec > avdec_h264 순으로 시도
        if elements.get('v4l2h264dec'):
            # V4L2 하드웨어 디코더 (Bullseye 이상 권장)
            pipeline_config['decoder'] = 'v4l2h264dec'
            pipeline_config['hardware_accelerated'] = True
        elif elements.get('omxh264dec'):
            # OMX 하드웨어 디코더 (구버전 라즈베리파이)
            pipeline_config['decoder'] = 'omxh264dec'
            pipeline_config['hardware_accelerated'] = True
        elif elements.get('avdec_h264'):
            # 소프트웨어 디코더 (fallback)
            pipeline_config['decoder'] = 'avdec_h264'
            pipeline_config['hardware_accelerated'] = False
        
        if elements.get('v4l2h264enc'):
            pipeline_config['encoder'] = 'v4l2h264enc'
        elif elements.get('omxh264enc'):
            pipeline_config['encoder'] = 'omxh264enc'
        
        # 라즈베리파이에서는 더 구체적인 video sink 사용
        # glimagesink는 다중 카메라에서 X11 문제 발생하므로 우선순위 낮춤
        if elements.get('ximagesink'):
            pipeline_config['videosink'] = 'ximagesink'
        elif elements.get('xvimagesink'):
            pipeline_config['videosink'] = 'xvimagesink'
        elif elements.get('glimagesink'):
            pipeline_config['videosink'] = 'glimagesink'
    
    elif info['system'] == 'Windows':
        # Windows: 소프트웨어 디코딩
        if elements.get('avdec_h264'):
            pipeline_config['decoder'] = 'avdec_h264'
        
        if elements.get('x264enc'):
            pipeline_config['encoder'] = 'x264enc'
        
        # Windows에서는 d3dvideosink 우선 사용
        if elements.get('d3dvideosink'):
            pipeline_config['videosink'] = 'd3dvideosink'
        elif elements.get('d3d11videosink'):
            pipeline_config['videosink'] = 'd3d11videosink'
    
    # autovideosink가 없는 경우 대체 싱크 사용
    if not elements.get('autovideosink'):
        if elements.get('ximagesink'):
            pipeline_config['videosink'] = 'ximagesink'
        elif elements.get('xvimagesink'):
            pipeline_config['videosink'] = 'xvimagesink'
        elif elements.get('fbdevsink'):
            pipeline_config['videosink'] = 'fbdevsink'
        else:
            # 최후의 수단: fakesink (화면 표시 없이 파이프라인만 실행)
            pipeline_config['videosink'] = 'fakesink'
            print("[WARNING] No video sink available, using fakesink")
    
    return pipeline_config

def print_platform_info():
    """플랫폼 정보 출력"""
    info = get_platform_info()
    elements = get_gstreamer_elements()
    config = get_optimal_pipeline_elements()
    
    print("=== 플랫폼 정보 ===")
    print(f"시스템: {info['system']}")
    print(f"아키텍처: {info['machine']}")
    print(f"Python: {info['python_version']}")
    
    if info['is_raspberry_pi']:
        print(f"라즈베리파이: {info['pi_model']}")
        print(f"OS 버전: {info['os_version']}")
        print(f"GStreamer 백엔드: {info['gstreamer_backend']}")
    
    print("\n=== GStreamer 요소 ===")
    for name, available in elements.items():
        status = "✓" if available else "✗"
        print(f"{status} {name}")
    
    print("\n=== 권장 파이프라인 설정 ===")
    print(f"디코더: {config['decoder']}")
    print(f"인코더: {config['encoder']}")
    print(f"비디오 싱크: {config['videosink']}")
    print(f"하드웨어 가속: {'활성화' if config['hardware_accelerated'] else '비활성화'}")

if __name__ == "__main__":
    print_platform_info()