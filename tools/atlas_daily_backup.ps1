[CmdletBinding()]
param(
    [string]$BackupRoot = 'C:\ATLAS-Backups',
    [int]$MinimumFreeGB = 15
)

$ErrorActionPreference = 'Stop'
$python = 'C:\Users\Angus\AppData\Local\Python\pythoncore-3.14-64\python.exe'
$backupTool = 'C:\ATLAS\org\tools\atlas_backup.py'
$started = [DateTime]::UtcNow
$stamp = $started.ToString('yyyyMMdd-HHmmss')
$date = $started.ToString('yyyy-MM-dd')
$output = Join-Path (Join-Path $BackupRoot $date) "daily-$stamp"
$logDirectory = Join-Path $BackupRoot 'scheduler-logs'
$logPath = Join-Path $logDirectory "daily-$stamp.json"
$createLogPath = Join-Path $logDirectory "daily-$stamp.create.log"
$result = [ordered]@{
    startedAt = $started.ToString('o')
    output = $output
    externalCopyAttempted = $false
    retentionDeletionPerformed = $false
    createLog = $null
    passed = $false
}

try {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Python runtime is missing' }
    if (-not (Test-Path -LiteralPath $backupTool -PathType Leaf)) { throw 'Backup tool is missing' }
    $systemDrive = Get-PSDrive -Name C
    $freeGB = [Math]::Floor($systemDrive.Free / 1GB)
    if ($systemDrive.Free -lt ($MinimumFreeGB * 1GB)) {
        throw "Insufficient C: free space; $freeGB GB remains and $MinimumFreeGB GB is required"
    }
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $createText = (& $python -B $backupTool create --output $output 2>&1 | Out-String)
    $createExitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorActionPreference
    [IO.File]::WriteAllText($createLogPath, $createText, (New-Object Text.UTF8Encoding($false)))
    $result.createLog = $createLogPath
    if ($createExitCode -ne 0) { throw "Backup create failed with exit code $createExitCode; see $createLogPath" }
    $manifestPath = Join-Path $output 'backup-manifest.json'
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $required = @('openclaw', 'hermes', 'codex', 'opencode', 'bifrost', 'ecc', 'org', 'applications')
    $actual = @($manifest.components.PSObject.Properties.Name)
    $missing = @($required | Where-Object { $_ -notin $actual })
    if ($missing.Count -ne 0 -or $actual.Count -ne $required.Count) {
        throw "Backup manifest component mismatch: $($missing -join ', ')"
    }
    foreach ($name in $required) {
        $metadata = $manifest.components.$name
        $archive = Join-Path $output $metadata.encryptedFile
        if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw "Missing encrypted archive: $name" }
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $metadata.encryptedSha256) {
            throw "Encrypted hash mismatch: $name"
        }
    }
    $result.finishedAt = [DateTime]::UtcNow.ToString('o')
    $result.freeGBBefore = $freeGB
    $result.components = $actual
    $result.manifest = $manifestPath
    $result.passed = $true
    $exitCode = 0
}
catch {
    $result.finishedAt = [DateTime]::UtcNow.ToString('o')
    $result.errorType = $_.Exception.GetType().Name
    $result.error = $_.Exception.Message
    $exitCode = 1
}

New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
[IO.File]::WriteAllText($logPath, ($result | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
$result | ConvertTo-Json -Depth 5
exit $exitCode
