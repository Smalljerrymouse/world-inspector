# Contributing · 参与开发

Chinese and English feedback are welcome. Use Issues for public, redacted repros. Include the public release link, Minecraft, loader, side, Java and FML versions, expected result and actual result. For privacy or security problems see [SECURITY.md](SECURITY.md).

Run `python -m unittest discover -s tests -v` and `python docs/demo.py` on Python 3.13. No third-party runtime packages are required. On Windows x64, activate a fresh virtual environment, install `python -m pip install pyinstaller==6.22.3` and run `.\build.ps1`. The executable is created under dist. Include Python, Tcl/Tk and PyInstaller notices with any binary distribution.

Keep scans offline and read-only. First add a small failing synthetic fixture. Preserve unknown results and distinguish nested inventory from its carrier. Include evidence for loader-specific exceptions. Never attach a real world or a third-party JAR.

请提交最小化的虚构样例，说明预期与实际结果。移除路径、用户名、坐标及完整报告。运行上述测试，注明尚未验证的环境。
