param([ValidateSet('dataset_01','dataset_02','dataset_03')][string]$Dataset = 'dataset_01')
$root = Split-Path -Parent $PSScriptRoot
$file = Join-Path $root 'results\datasets\official\raw.csv'
if (-not (Test-Path -LiteralPath $file)) { Write-Host 'Chua co ket qua chinh thuc.'; exit 0 }
$rows = @(Import-Csv -LiteralPath $file | Where-Object { $_.dataset -eq $Dataset })
Write-Host "`nDATASET: $Dataset  |  Da ghi: $($rows.Count)/45 luot"
Write-Host 'RPO la khoang lui logic; Restore va Verify la thoi gian do thuc te.'
Write-Host 'Su co duoc mo phong bang metadata; Restore va SHA-256 duoc thuc hien that.'
function MeanText($items, $field, $divisor = 1) {
    $values = @($items | Where-Object { $_.$field -ne '' -and $null -ne $_.$field } | ForEach-Object { [double]::Parse($_.$field, [Globalization.CultureInfo]::InvariantCulture) / $divisor })
    if ($values.Count -eq 0) { return '-- (n=0)' }
    return ('{0:N2} (n={1})' -f (($values | Measure-Object -Average).Average), $values.Count)
}
foreach ($scenario in @('S0','S1','S2','S3','S4')) {
    Write-Host "`nKICH BAN: $scenario"
    $table = foreach ($strategy in @('full','incremental','immutable')) {
        $g = @($rows | Where-Object { $_.scenario -eq $scenario -and $_.strategy -eq $strategy })
        $ok = @($g | Where-Object { $_.recovery_success -eq 'True' }).Count
        $state = if ($g.Count -eq 0) { 'Chua co ket qua' } elseif ($ok -eq $g.Count) { 'Phuc hoi dung snapshot' } elseif ($scenario -eq 'S4' -and $strategy -ne 'immutable' -and $ok -eq 0 -and @($g | Where-Object { $_.failure -ne 'No eligible snapshot under simulated scenario' }).Count -eq 0) { 'Khong co snapshot theo su co mo phong' } else { 'Co luot that bai; xem raw.csv' }
        [PSCustomObject]@{ PhuongAn=$strategy; SoLuot="$($g.Count)/3"; 'RPO_phut_TB'=(MeanText $g 'rpo_minutes'); 'Restore_giay_TB'=(MeanText $g 'restore_seconds'); 'Verify_giay_TB'=(MeanText $g 'verification_seconds'); 'LuuTru_MiB_TB'=(MeanText $g 'storage_bytes' 1MB); PhucHoi="$ok/$($g.Count)"; TrangThai=$state }
    }
    $table | Format-Table -AutoSize -Wrap
}
