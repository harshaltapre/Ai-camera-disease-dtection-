$vol = Get-CimInstance Win32_Volume | Where-Object { $_.Label -eq 'ESP' }
if ($vol) {
    Write-Output "Found ESP volume: $($vol.DeviceID)"
    $vol | Select-Object DeviceID, Label, Capacity, DriveLetter
} else {
    Write-Output "ESP volume not found"
}
