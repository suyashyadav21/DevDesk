# Optional user-controlled Desktop & Start Menu shortcut creator for DevDesk.
# Requires NO administrator privileges and makes NO registry modifications.
param(
    [switch]$StartMenu
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Launcher = Join-Path $RepoRoot "run.bat"
$WshShell = New-Object -ComObject WScript.Shell

$TargetDir = if ($StartMenu) {
    [Environment]::GetFolderPath("Programs")
} else {
    [Environment]::GetFolderPath("Desktop")
}

$ShortcutPath = Join-Path $TargetDir "DevDesk.lnk"
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $Launcher
$Shortcut.WorkingDirectory = $RepoRoot
$Shortcut.Description = "DevDesk — Local Developer Operating Center"
$Shortcut.Save()

Write-Output "Created shortcut: $ShortcutPath"
