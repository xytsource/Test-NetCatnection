# Windows release checklist

1. Build from a clean checkout on Windows using `Crear_EXE.bat` (Python 3.12 recommended).
2. Run the generated executable. Confirm the icon, minimize/restore, resizing, and test modes. Use an authorized device or localhost and verify the result against a known TCP connection.
3. Test the executable on a separate Windows computer without Python.
4. Review the PyInstaller build manifest and the actual bundled components. Collect required third-party license and notice texts from the installed Python distribution, Tcl/Tk, Pillow (including bundled native libraries), PyInstaller and any additional redistributables actually included. Keep the notices with the binary. See [third-party software](../THIRD_PARTY_NOTICES.md).
5. Create a ZIP containing `Test-NetCatnection.exe`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, and the required third-party license texts. Name the archive `Test-NetCatnection-v1.0.4-windows-x64.zip` only if the tested build is x64.
6. Calculate its SHA-256 digest in PowerShell with `Get-FileHash .\Test-NetCatnection-v1.0.4-windows-x64.zip -Algorithm SHA256`.
7. Create a GitHub release for the appropriate source commit and tag (`v1.0.4` for this version). Attach the ZIP and add the digest to the release notes. Do not commit the executable or the generated build folders to the source repository.

If a build is not verified on Windows, do not present it as a tested release.
