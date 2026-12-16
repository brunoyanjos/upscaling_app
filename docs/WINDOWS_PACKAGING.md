# Windows executable packaging

The Windows desktop build uses PyInstaller in `onedir` mode. Build it on a
64-bit Windows installation; PyInstaller does not cross-compile a Windows
executable from Linux.

## Prerequisites

- Python 3.12 x64 available through the Windows `py` launcher;
- internet access, or a local Python package cache, for the first build;
- the project's normalized data and persisted model results;
- PowerShell with permission to run the local build script.

The build creates an isolated `.venv-build` environment and installs the
project's `build` dependency group. The GUI itself is a normal project runtime
dependency.

When the script is called from WSL through a `\\wsl.localhost\...` path, it
automatically stages `src`, `data` and the packaging configuration under
`%LOCALAPPDATA%\UpscalingAppBuild`. This avoids the Windows Python limitation
with virtual environments on UNC paths. The completed `dist/UpscalingApp`
directory is copied back to the WSL project and the temporary staging directory
is removed.

## Build

From the repository root in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File packaging/windows/build.ps1
```

By default the script rebuilds `data/app/upscaling_app.sqlite`, then packages
that read-only application database with the executable. To diagnose startup
errors, produce a build with a console:

```powershell
powershell -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -Console
```

If the database was already built and its source spreadsheets are not present
on the build machine:

```powershell
powershell -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -SkipDatabaseBuild
```

The output is:

```text
dist/UpscalingApp/UpscalingApp.exe
```

Distribute the complete `dist/UpscalingApp` directory. The executable depends
on the Qt, JAX, NumPy and scientific-library files beside it; copying only the
`.exe` is not supported.

## Polished installer and desktop shortcut

The executable, application window and taskbar use the multiresolution icon in
`assets/app_icon.ico`. To create a normal Windows installer, first install Inno
Setup 6 once:

```powershell
winget install --id JRSoftware.InnoSetup -e
```

Then call the build from WSL with the installer switch:

```bash
WIN_PROJECT="$(wslpath -w "$PWD")"
powershell.exe -NoProfile -ExecutionPolicy Bypass \
  -Command "& '${WIN_PROJECT}\packaging\windows\build.ps1' -Installer"
```

The additional output is:

```text
dist/installer/UpscalingApp-Setup.exe
```

The installer uses Brazilian Portuguese, installs per user without requesting
administrator privileges, adds the application to the Start menu, registers an
uninstaller and offers a desktop shortcut selected by default. Distribute the
single setup executable instead of the raw `onedir` directory.

## Release smoke test

Test the complete directory on a clean Windows x64 machine without Python:

1. launch the application while offline;
2. run the documented SSDI reference scenario;
3. exercise registered and custom oils and each eligible calibration;
4. open the SSDI and SSMD views and test batch export;
5. close the application normally and during a calculation;
6. confirm that no source spreadsheets are required at runtime.

The packaged GUI keeps JAX on CPU, matching the existing desktop execution
contract. A successful executable build does not change the prototype's
scientific validation status.
