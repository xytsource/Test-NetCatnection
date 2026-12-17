# Test-NetCatnection

A compact Windows desktop utility for testing TCP connectivity to IP addresses. Built for network troubleshooting and CCTV support, with a retro pixel-art interface.

**Version 1.0.4 · Windows · Python and Tkinter · MIT License**

[Español](README.es.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

[Download for Windows (x64)](https://github.com/xytsource/Test-NetCatnection/releases/latest)

Under Assets, download the ZIP ending in `windows-x64-release.zip`, extract it, and run `Test-NetCatnection.exe`. No separate Python installation is required.

![Test-NetCatnection interface preview](docs/interface.png)

## Features

- Test four common TCP ports: `80` (HTTP), `8000` (Hikvision SDK), `443` (HTTPS), and `554` (RTSP).
- Add one optional TCP port between 1 and 65535.
- Choose a connection timeout suited to fast or slow network links.
- Test ports concurrently and inspect results in the activity log.
- IPv4 and IPv6 support. No credentials, Hikvision SDK, or cloud service required.
- Compact, resizable window with a pixel-art connection status indicator.

## Getting started

### Run from source

Install Python 3.12 for Windows with Tkinter (included in the standard installer), then open a terminal in the project directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Test-NetCatnection.py
```

Alternatively, run `Iniciar.bat`.

## Usage

Enter a valid IPv4 or IPv6 address, select a mode, and click **TEST**. The extra port is optional.

| Mode | Initial timeout | Retry on timeout |
| --- | ---: | ---: |
| FAST | 3 s | None |
| NORMAL | 3 s | 6 s |
| SLOW LINK | 6 s | 15 s |

| Result | Meaning |
| --- | --- |
| OPEN | A TCP connection was established. |
| CLOSED | The remote connection was explicitly refused. |
| TIMEOUT | No TCP response within the selected timeout. |
| UNREACHABLE | The network or host could not be reached. |
| ERROR | Another connection error occurred. |

A successful TCP connection does not authenticate the service or prove that HTTP, RTSP, or an SDK is operating correctly. A timeout alone does not establish why a connection failed. Use only on systems you own or are authorized to troubleshoot.

IP addresses and results are held in memory during the session; the application does not write a test history to disk or send telemetry.

## Build

On Windows, run `Crear_EXE.bat`. It creates a virtual environment if needed, installs build dependencies, runs the unit tests, and builds a standalone executable with PyInstaller.

Output: `dist/Test-NetCatnection.exe`.

See [release checklist](docs/RELEASING.md) for packaging and verification before distributing an executable.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_netcat
```

The suite checks TCP results, retry behavior, port validation, layout calculations and selected window-style logic. Socket tests use localhost or mocked errors.

## License

Source code and original project resources are distributed under the [MIT License](LICENSE), subject to applicable third-party licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).

Maintained by **XYTSOURCE**.
