@echo off
rem Claude Kullanim - tek seferlik kurulum
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"

%PY% -m pip install PySide6 || goto hata
%PY% claude_kullanim.py --kur || goto hata
%PY% claude_kullanim.py --kisayol || goto hata
for /f "delims=" %%P in ('%PY% -c "import sys,pathlib;print(pathlib.Path(sys.executable).with_name('pythonw.exe'))"') do start "" "%%P" "%~dp0claude_kullanim.py"
echo.
echo Kurulum tamam. Bundan sonra masaustundeki "Claude Kullanim" simgesine cift tikla.
pause
exit /b 0

:hata
echo.
echo Kurulum basarisiz. Yukaridaki hata mesajini kopyalayip gonder.
pause
exit /b 1
