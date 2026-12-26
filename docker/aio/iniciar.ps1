# elvigilante-aio launcher for Windows (started by Iniciar.bat). Windows PowerShell 5.1 compatible.
# 1) checks Docker  2) asks for the music folder the first time (.env)  3) gets the latest
# version and starts it  4) opens the page. Accounts are kept: never "down -v".
$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Guide = 'https://djelvigilante.com/aio'

function Write-EnvFile([string]$Dir, [string]$MusicDir) {
  # compose .env: double quotes, forward slashes (no backslash escapes) and $ doubled
  $value = ($MusicDir -replace '\\', '/') -replace '\$', '$$$$'
  $lines = @()
  $envFile = Join-Path $Dir '.env'
  if (Test-Path $envFile) {
    $lines = @(Get-Content -LiteralPath $envFile -Encoding UTF8 | Where-Object { $_ -notmatch '^\s*MUSIC_DIR\s*=' })
  }
  $lines += 'MUSIC_DIR="' + $value + '"'
  [IO.File]::WriteAllText($envFile, (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding $false))
}

function Set-EnvValue([string]$Dir, [string]$Name, [string]$Value) {
  # single quotes: compose takes the value as typed ($ included). Empty value: the line goes.
  $envFile = Join-Path $Dir '.env'
  $lines = @()
  if (Test-Path $envFile) {
    $lines = @(Get-Content -LiteralPath $envFile -Encoding UTF8 | Where-Object { $_ -notmatch ('^\s*' + $Name + '\s*=') })
  }
  if ($Value) { $lines += $Name + "='" + $Value.Replace("'", "\'") + "'" }
  [IO.File]::WriteAllText($envFile, (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding $false))
}

function Get-DriveRoot([string]$Letter) { (Get-PSDrive -Name $Letter -ErrorAction SilentlyContinue).DisplayRoot }

function ConvertTo-Share([string]$Path) {
  # \\server\share\folder, or a mapped drive letter -> @{ Host; Path }; a folder on this PC -> nothing
  if ($Path -match '^([A-Za-z]):\\?(.*)$') {
    $rest = $Matches[2]
    $root = Get-DriveRoot $Matches[1]
    if (-not $root -or -not $root.StartsWith('\\')) { return $null }
    $Path = $root.TrimEnd('\') + '\' + $rest
  }
  if ($Path -notmatch '^\\\\([^\\]+)\\(.+)$') { return $null }
  return @{ Host = $Matches[1]; Path = $Matches[2].TrimEnd('\').Replace('\', '/') }
}

function Test-SmbText([string]$Text) { -not $Text.Contains(',') }   # a comma ends a mount option

function Get-LanAddress([string]$Name) {
  # asks the home network itself, so a VPN name server (Tailscale...) does not answer first
  (Resolve-DnsName -Name $Name -LlmnrNetbiosOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -match '^\d+\.\d+\.\d+\.\d+$' -and $_.IPAddress -notmatch '^169\.254\.' } |
    Select-Object -First 1).IPAddress
}

function Get-Address([string]$Name) {
  # Docker's little Linux does not know Windows computer names: give it the number.
  if ($Name -match '^\d+\.\d+\.\d+\.\d+$') { return $Name }
  $ip = Get-LanAddress $Name
  if ($ip) { return $ip }
  try {
    $ip = [Net.Dns]::GetHostAddresses($Name) | Where-Object { $_.AddressFamily -eq 'InterNetwork' } | Select-Object -First 1
    if ($ip) { return $ip.ToString() }
  } catch { }
  return $Name
}

function Request-Folders([string]$Dir) {
  # asked the first time only; MUSIC_DIR is written last, so a half-done answer is asked again
  foreach ($n in 'MUSIC_DIR','VIDEO_DIR','LYRICS_DIR','COMPOSE_FILE','COMPOSE_PATH_SEPARATOR','SMB_HOST','SMB_ADDR','SMB_PATH','SMB_USER','SMB_PASSWORD') {
    Set-EnvValue $Dir $n $null
  }
  Write-Host 'Elige la carpeta de tu musica... / Choose your music folder...'
  $folder = Select-MusicFolder
  if (-not $folder) { Stop-WithMessage 'No elegiste carpeta. / No folder chosen.' 4 }
  $share = ConvertTo-Share $folder
  if ($share) {
    Write-Host "Esa carpeta esta en la red (\\$($share.Host)). / That folder is on the network."
    $user = Read-Host 'Usuario de esa carpeta / User name for that folder'
    $secret = Read-Host 'Contrasena (no se ve) / Password (hidden)' -AsSecureString
    $password = (New-Object Net.NetworkCredential('', $secret)).Password
    if (-not ((Test-SmbText $user) -and (Test-SmbText $password) -and (Test-SmbText $share.Path))) {
      Stop-WithMessage ("Docker no admite comas en el usuario, la contrasena ni la carpeta de red.`n" +
                        "Docker cannot take commas in the network user, password or folder.") 4
    }
  }
  if ((Read-Host 'Otra carpeta para los videos? (s/N) / A separate folder for videos? (y/N)') -match '^[sSyY]') {
    $videos = Select-MusicFolder 'Elige la carpeta de tus videos / Choose your videos folder'
    if (-not $videos -or (ConvertTo-Share $videos)) {
      Write-Host 'Los videos van con la musica (la de videos debe estar en este PC). / Videos go with the music.'
    } else { Set-EnvValue $Dir 'VIDEO_DIR' ($videos -replace '\\', '/') }
  }
  if ((Read-Host 'Guardar las letras en su propia carpeta? (s/N) / Save lyrics in their own folder? (y/N)') -match '^[sSyY]') {
    $lyrics = Select-MusicFolder 'Elige la carpeta de las letras / Choose your lyrics folder'
    if (-not $lyrics -or (ConvertTo-Share $lyrics)) {
      Write-Host 'Sin letras (su carpeta debe estar en este PC). / No lyrics (the folder has to be on this PC).'
    } else { Set-EnvValue $Dir 'LYRICS_DIR' ($lyrics -replace '\\', '/') }
  }
  if ($share) {
    Set-EnvValue $Dir 'SMB_HOST' $share.Host
    Set-EnvValue $Dir 'SMB_PATH' $share.Path
    Set-EnvValue $Dir 'SMB_USER' $user
    Set-EnvValue $Dir 'SMB_PASSWORD' $password
    Set-EnvValue $Dir 'COMPOSE_PATH_SEPARATOR' ','
    Set-EnvValue $Dir 'COMPOSE_FILE' 'compose.yaml,compose.red.yaml'
    $folder = './local-unused'
  }
  Write-EnvFile -Dir $Dir -MusicDir $folder
}

function Get-EnvValue([string]$Dir, [string]$Name) {
  $envFile = Join-Path $Dir '.env'
  if (-not (Test-Path $envFile)) { return $null }
  foreach ($l in Get-Content -LiteralPath $envFile -Encoding UTF8) {
    if ($l -match ('^\s*' + $Name + '\s*=\s*["'']?(.*?)["'']?\s*$')) { return $Matches[1] }
  }
  return $null
}

function Select-MusicFolder([string]$Title = 'Elige la carpeta donde se guarda tu musica / Choose your music folder') {
  Add-Type -AssemblyName System.Windows.Forms
  $d = New-Object System.Windows.Forms.FolderBrowserDialog
  $d.Description = $Title
  $d.ShowNewFolderButton = $true
  if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $d.SelectedPath }
  return $null
}

function Stop-WithMessage([string]$Text, [int]$Code) {
  Write-Host ''
  Write-Host $Text -ForegroundColor Yellow
  Write-Host ("Guia / Guide: " + $Guide)
  exit $Code
}

function Test-Docker {
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { return 'missing' }
  & docker info *> $null
  if ($LASTEXITCODE -eq 0) { return 'ok' }
  return 'stopped'
}

if ($env:AIO_LAUNCHER_LIB) { return }   # tests load only the functions above

Set-Location -LiteralPath $Here
Write-Host 'El Vigilante - Descargas'

$state = Test-Docker
if ($state -eq 'missing') {
  Stop-WithMessage ("No encuentro Docker. Instala Docker Desktop y vuelve a abrir Iniciar.`n" +
                    "Docker is not installed. Install Docker Desktop and open Iniciar again.") 2
}
if ($state -eq 'stopped') {
  $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
  if (Test-Path $exe) {
    Write-Host 'Abriendo Docker Desktop... / Starting Docker Desktop...'
    Start-Process -FilePath $exe
    for ($i = 0; $i -lt 60 -and $state -ne 'ok'; $i++) { Start-Sleep -Seconds 3; $state = Test-Docker }
  }
  if ($state -ne 'ok') {
    Stop-WithMessage ("Docker Desktop no esta funcionando. Abrelo y espera a que diga 'Running'. Si no arranca, " +
                      "activa la virtualizacion en la BIOS (ver la guia).`n" +
                      "Docker Desktop is not running. Open it and wait for 'Running'. If it does not start, " +
                      "turn on virtualization in the BIOS (see the guide).") 3
  }
}

if (-not (Get-EnvValue $Here 'MUSIC_DIR')) { Request-Folders $Here }
$server = Get-EnvValue $Here 'SMB_HOST'
if ($server) { Set-EnvValue $Here 'SMB_ADDR' (Get-Address $server) }

Write-Host 'Buscando la version nueva... / Checking for a new version...'
& docker compose pull
if ($LASTEXITCODE -ne 0) { Write-Host '(sin conexion: uso la version que ya tienes / offline: using the version you have)' }
# -y: if the network folder's password or address changed, connect again; if not, nothing restarts.
if ($server) { & docker compose up -d -y } else { & docker compose up -d }
if ($LASTEXITCODE -ne 0) {
  if ($server) {
    Stop-WithMessage ("No pude abrir la carpeta de red. Revisa que $server este encendido y el usuario y la contrasena " +
                      "(borra la linea MUSIC_DIR del archivo .env para que pregunte otra vez).`n" +
                      "Could not open the network folder. Check that $server is on, and the user and password " +
                      "(delete the MUSIC_DIR line in the .env file to be asked again).") 5
  }
  Stop-WithMessage 'No se pudo arrancar. / Could not start.' 5
}

$port = Get-EnvValue $Here 'AIO_PORT'
if (-not $port) { $port = '8765' }
$url = "http://localhost:$port"
for ($i = 0; $i -lt 45; $i++) {
  try {
    $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 "$url/health"
    if ($r.StatusCode -eq 200) { Start-Process $url; Write-Host "Listo: $url / Ready: $url"; exit 0 }
  } catch { }
  Start-Sleep -Seconds 2
}
& docker compose logs --tail 30
Stop-WithMessage 'La pagina no respondio. / The page did not answer.' 6
