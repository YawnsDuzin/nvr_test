@echo off
echo ========================================
echo GStreamer Windows Installation Helper
echo ========================================
echo.

echo Step 1: Installing PyQt5...
pip install PyQt5

echo.
echo Step 2: Installing PyGObject for Windows...
echo.
echo PyGObject requires MSYS2 environment on Windows.
echo Please follow these steps:
echo.
echo 1. Download and install MSYS2 from: https://www.msys2.org/
echo 2. After installation, open MSYS2 terminal and run:
echo    pacman -S mingw-w64-x86_64-python3-gobject mingw-w64-x86_64-gtk3
echo    pacman -S mingw-w64-x86_64-gstreamer mingw-w64-x86_64-gst-plugins-base
echo    pacman -S mingw-w64-x86_64-gst-plugins-good mingw-w64-x86_64-gst-plugins-bad
echo    pacman -S mingw-w64-x86_64-gst-plugins-ugly mingw-w64-x86_64-gst-libav
echo.
echo Alternative method using pip (may not work on all systems):
pip install pycairo
pip install PyGObject

echo.
echo ========================================
echo If the above pip install fails, please use the alternative method below
echo ========================================
pause