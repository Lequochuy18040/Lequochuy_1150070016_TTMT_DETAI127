$script = Join-Path $PSScriptRoot 'xem_thong_ke.ps1'
do {
    Write-Host "`nNhap 1, 2 hoac 3 de xem thong ke; nhap q de thoat."
    $choice = (Read-Host 'Lua chon').Trim().ToLowerInvariant()
    switch ($choice) {
        '1' { & $script -Dataset dataset_01 }
        '2' { & $script -Dataset dataset_02 }
        '3' { & $script -Dataset dataset_03 }
        'q' { }
        default { Write-Host 'Lua chon khong hop le.' }
    }
} while ($choice -ne 'q')
