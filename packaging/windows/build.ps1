param(
    [switch]$Console,
    [switch]$Installer,
    [switch]$SkipDatabaseBuild
)

$ErrorActionPreference = "Stop"
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw "This script must run on Windows to produce a Windows executable."
}

$SourceProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).ProviderPath
$ProjectRoot = $SourceProjectRoot
$BuildCacheRoot = Join-Path $env:LOCALAPPDATA "UpscalingAppBuild"
$StagingRoot = $null
$LocationPushed = $false
$FinalExecutable = Join-Path $SourceProjectRoot "dist/UpscalingApp/UpscalingApp.exe"

try {
    # Windows Python cannot reliably create a venv inside a WSL UNC path.
    # Stage only the files needed for packaging on the local Windows drive.
    if ($SourceProjectRoot.StartsWith("\\")) {
        $StagingRoot = Join-Path $BuildCacheRoot ("staging/" + [guid]::NewGuid().ToString("N"))
        $ProjectRoot = Join-Path $StagingRoot "project"
        New-Item -ItemType Directory -Path $ProjectRoot -Force | Out-Null

        foreach ($File in @("pyproject.toml", "README.md")) {
            Copy-Item -LiteralPath (Join-Path $SourceProjectRoot $File) -Destination $ProjectRoot
        }
        foreach ($Directory in @("src", "data", "assets", "packaging")) {
            Copy-Item -LiteralPath (Join-Path $SourceProjectRoot $Directory) `
                -Destination $ProjectRoot -Recurse
        }
    }

    $EnvironmentRoot = if ($StagingRoot) { $BuildCacheRoot } else { $ProjectRoot }
    $BuildEnvironment = Join-Path $EnvironmentRoot ".venv-build"
    $BuildPython = Join-Path $BuildEnvironment "Scripts/python.exe"
    $SpecFile = Join-Path $ProjectRoot "packaging/windows/UpscalingApp.spec"
    $Database = Join-Path $ProjectRoot "data/app/upscaling_app.sqlite"

    Push-Location $ProjectRoot
    $LocationPushed = $true

    if (-not (Test-Path $BuildPython)) {
        py -3.12 -m venv $BuildEnvironment
        if ($LASTEXITCODE -ne 0) {
            throw "Could not create the Python 3.12 build environment."
        }
    }

    & $BuildPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Could not update pip in the build environment."
    }

    & $BuildPython -m pip install -e "$($ProjectRoot)[build]"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install the project build dependencies."
    }

    & $BuildPython (Join-Path $ProjectRoot "packaging/windows/create_icon.py")
    if ($LASTEXITCODE -ne 0) {
        throw "Could not generate the Windows icon."
    }

    if (-not $SkipDatabaseBuild) {
        $UpscalingCli = Join-Path $BuildEnvironment "Scripts/upscaling.exe"
        & $UpscalingCli database bundle
        if ($LASTEXITCODE -ne 0) {
            throw "Could not rebuild the application database."
        }
    }

    if (-not (Test-Path $Database)) {
        throw "Application database not found: $Database"
    }

    if ($Console) {
        $env:UPSCALING_BUILD_CONSOLE = "1"
    } else {
        Remove-Item Env:UPSCALING_BUILD_CONSOLE -ErrorAction SilentlyContinue
    }

    & $BuildPython -m PyInstaller --noconfirm --clean $SpecFile
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to build the application."
    }

    if ($Installer) {
        $Iscc = Get-Command "iscc.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
        if (-not $Iscc) {
            $IsccCandidates = @(
                (Join-Path $env:LOCALAPPDATA "Programs/Inno Setup 6/ISCC.exe"),
                (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6/ISCC.exe"),
                (Join-Path $env:ProgramFiles "Inno Setup 6/ISCC.exe")
            )
            $Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
        }
        if (-not $Iscc) {
            throw "Inno Setup 6 not found. Install it with: winget install --id JRSoftware.InnoSetup -e"
        }

        & $Iscc (Join-Path $ProjectRoot "packaging/windows/UpscalingApp.iss")
        if ($LASTEXITCODE -ne 0) {
            throw "Inno Setup failed to build the installer."
        }
    }

    if ($StagingRoot) {
        $StagedOutput = Join-Path $ProjectRoot "dist/UpscalingApp"
        $SourceDist = Join-Path $SourceProjectRoot "dist"
        $IncomingOutput = Join-Path $SourceDist "UpscalingApp.incoming"
        $FinalOutput = Join-Path $SourceDist "UpscalingApp"

        New-Item -ItemType Directory -Path $SourceDist -Force | Out-Null
        if (Test-Path $IncomingOutput) {
            Remove-Item -LiteralPath $IncomingOutput -Recurse -Force
        }
        Copy-Item -LiteralPath $StagedOutput -Destination $IncomingOutput -Recurse
        if (Test-Path $FinalOutput) {
            Remove-Item -LiteralPath $FinalOutput -Recurse -Force
        }
        Move-Item -LiteralPath $IncomingOutput -Destination $FinalOutput

        if ($Installer) {
            $StagedInstaller = Join-Path $ProjectRoot "dist/installer"
            $SourceInstaller = Join-Path $SourceDist "installer"
            if (Test-Path $SourceInstaller) {
                Remove-Item -LiteralPath $SourceInstaller -Recurse -Force
            }
            Copy-Item -LiteralPath $StagedInstaller -Destination $SourceInstaller -Recurse
        }
    }
} finally {
    Remove-Item Env:UPSCALING_BUILD_CONSOLE -ErrorAction SilentlyContinue
    if ($LocationPushed) {
        Pop-Location
    }
    if ($StagingRoot -and (Test-Path $StagingRoot)) {
        Remove-Item -LiteralPath $StagingRoot -Recurse -Force
    }
}

Write-Host "Build completed: $FinalExecutable"
if ($Installer) {
    Write-Host "Installer completed: $(Join-Path $SourceProjectRoot 'dist/installer/UpscalingApp-Setup.exe')"
}
