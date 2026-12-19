# Remove DevDesk Desktop and/or Start Menu shortcuts created by create_shortcut.ps1.
$DesktopLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "DevDesk.lnk"
$StartMenuLink = Join-Path ([Environment]::GetFolderPath("Programs")) "DevDesk.lnk"

foreach ($p in @($DesktopLink, $StartMenuLink)) {
    if (Test-Path $p) {
        Remove-Item $p -Force
        Write-Output "Removed shortcut: $p"
    }
}
