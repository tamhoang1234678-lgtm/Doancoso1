$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$dist = Join-Path $root "deployment\main.dist"
$release = Join-Path $root "release"
$archive = Join-Path $release "LopHocNho-windows-x64.zip"

Push-Location $root
try {
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw "Unit tests failed." }

    python main.py --smoke-test
    if ($LASTEXITCODE -ne 0) { throw "Source smoke test failed." }

    python tools/build_database_template.py
    if ($LASTEXITCODE -ne 0) { throw "Could not create the blank database template." }

    $PythonExe = (Get-Command python).Source
    pyside6-deploy -c pysidedeploy.spec --python-path $PythonExe -f
    if ($LASTEXITCODE -ne 0) { throw "pyside6-deploy failed. Install Visual Studio C++ 2022 or allow Nuitka to download Zig, then retry." }

    $exe = Join-Path $dist "LopHocNho.exe"
    $template = Join-Path $dist "assets\lop_hoc_nho_mau.sqlite3"
    if (!(Test-Path $exe)) { throw "Standalone executable was not found: $exe" }
    if (!(Test-Path $template)) { throw "Database template was not included: $template" }

    $oldDbOverride = $env:LOPHOCNHO_DB_PATH
    $env:LOPHOCNHO_DB_PATH = Join-Path $release "smoke-test-user.sqlite3"
    try {
        $smoke = Start-Process -FilePath $exe -ArgumentList "--smoke-test" -Wait -PassThru
    }
    finally {
        if ($null -eq $oldDbOverride) { Remove-Item Env:LOPHOCNHO_DB_PATH -ErrorAction SilentlyContinue }
        else { $env:LOPHOCNHO_DB_PATH = $oldDbOverride }
    }
    if ($smoke.ExitCode -ne 0) { throw "Standalone smoke test failed with exit code $($smoke.ExitCode)." }
    if (Test-Path (Join-Path $release "smoke-test-user.sqlite3")) { throw "Standalone smoke test left a test database behind." }

    New-Item -ItemType Directory -Force -Path $release | Out-Null
    if (Test-Path $archive) { Remove-Item -LiteralPath $archive -Force }
    Compress-Archive -Path (Join-Path $dist "*") -DestinationPath $archive -CompressionLevel Optimal
    Write-Host "Release package created and smoke-tested: $archive"
}
finally {
    Pop-Location
}
