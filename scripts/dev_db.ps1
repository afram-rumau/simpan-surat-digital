# Skrip bantu database MySQL/MariaDB portabel untuk pengembangan & pengujian lokal.
# Pemakaian: powershell -ExecutionPolicy Bypass -File scripts\dev_db.ps1 start|stop|status|init
param(
    [ValidateSet('start', 'stop', 'status', 'init')]
    [string]$Aksi = 'start',
    [int]$Port = 3307
)

$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
$ExtractDir = Join-Path $Root '.tools\mariadb'
$DataDir = Join-Path $Root '.tools\mariadb-data'

$BaseDir = Get-ChildItem -Path $ExtractDir -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName 'bin\mariadbd.exe') } |
    Select-Object -First 1
if (-not $BaseDir) {
    throw "MariaDB portabel belum diekstrak di $ExtractDir (cari folder berisi bin\mariadbd.exe)."
}
$Bin = Join-Path $BaseDir.FullName 'bin'
$Mysqld = Join-Path $Bin 'mariadbd.exe'
$Mysql = Join-Path $Bin 'mariadb.exe'
$Admin = Join-Path $Bin 'mariadb-admin.exe'
$InstallDb = Join-Path $Bin 'mariadb-install-db.exe'

function Test-DbUp {
    $null = & $Admin -u root -h 127.0.0.1 -P $Port --skip-ssl --connect-timeout=5 ping --silent 2>&1
    return ($LASTEXITCODE -eq 0)
}

switch ($Aksi) {
    'init' {
        if (-not (Test-Path $DataDir)) {
            $log = Join-Path $Root '.tools\mariadb-init.log'
            $p = Start-Process -FilePath $InstallDb -ArgumentList @("--datadir=`"$DataDir`"") -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
            $p.WaitForExit(120000) | Out-Null
        }
        Write-Output "Inisialisasi selesai: $DataDir"
    }
    'start' {
        if (-not (Test-Path $DataDir)) { throw "Data dir belum ada. Jalankan: scripts\dev_db.ps1 init" }
        if (Test-DbUp) {
            Write-Output "Database sudah berjalan di 127.0.0.1:$Port"
            exit 0
        }
        $log = Join-Path $DataDir 'server.err'
        Start-Process -FilePath $Mysqld -ArgumentList @(
            "--datadir=`"$DataDir`"", "--port=$Port", "--bind-address=127.0.0.1",
            "--log-error=`"$log`"",
            '--character-set-server=utf8mb4', '--collation-server=utf8mb4_unicode_ci',
            '--innodb-buffer-pool-size=256M', '--skip-log-bin',
            '--innodb-flush-log-at-trx-commit=2', '--innodb-doublewrite=0'
        ) -WindowStyle Hidden
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if (Test-DbUp) { break }
        }
        if (-not (Test-DbUp)) { throw "Database gagal start. Lihat $log.err" }
        $null = & $Mysql -u root -h 127.0.0.1 -P $Port --skip-ssl --connect-timeout=5 -e "CREATE DATABASE IF NOT EXISTS simpan_surat CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>&1
        Write-Output "Database berjalan di 127.0.0.1:$Port"
    }
    'stop' {
        if (Test-DbUp) {
            $null = & $Admin -u root -h 127.0.0.1 -P $Port --skip-ssl --connect-timeout=5 shutdown 2>&1
            Start-Sleep -Seconds 2
        }
        Write-Output "Database dihentikan."
    }
    'status' {
        if (Test-DbUp) {
            $ver = (& $Mysql -u root -h 127.0.0.1 -P $Port --skip-ssl --connect-timeout=5 -N -e "SELECT VERSION();" 2>$null)
            Write-Output "Database BERJALAN di 127.0.0.1:$Port - versi $ver"
        } else {
            Write-Output "Database TIDAK berjalan di 127.0.0.1:$Port"
            exit 1
        }
    }
}

