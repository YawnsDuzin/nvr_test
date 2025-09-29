
====================================
2025.09.22(월)
====================================

[Opus]
gstreamer 라이브러리를 사용한 테스트 프로그램을 작성해줘.
화면구성은 상단에 rtsp 카메라 데이터 표시 부분 하단에 gstreamer 설정옵션 화면 으로 구성해주고,
gstreamer에서 설정가능한 구성요소를 모두 테스트 가능하도록 옵션으로 설정가능하도록 설정옵션 부분을 구성해줘.
참고로 이 프로그램은 최종적으로 라즈베리파이에서 실행을 하려고 하지만, 
개발은 윈도우에서 하려고해. 모두 실행 및 개발가능하도록 코드 작성 및 개발환경 구성 부분도 추가해줘.

개발은 Python 으로 gui는 pyqt5를 사용해서 gstreamer_test.py 로 생성해줘.

코드 작성 완료 후, 옵션에 대한 최대한 자세한 설명을 gstreamer_doc.md 파일로 생성해줘

====================================

[Opus]

실행시 아래와 같은 오류과 표시되고 있어.

Exception has occurred: SystemExit
1
  File "D:\Project\NVR_PYTHON\Source\nvr_test\gstreamer_test\gstreamer_test.py", line 17, in <module>
    import gi
ModuleNotFoundError: No module named 'gi'

During handling of the above exception, another exception occurred:

  File "D:\Project\NVR_PYTHON\Source\nvr_test\gstreamer_test\gstreamer_test.py", line 24, in <module>
    sys.exit(1)
    ~~~~~~~~^^^
SystemExit: 1

====================================

[Opus]


====================================

[Opus]


====================================

[Opus]


====================================
====================================
====================================
====================================
====================================