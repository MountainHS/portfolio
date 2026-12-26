# 미리보기 서버 — Python이 없는 Windows용 (/portfolio-build · 사람이 직접 실행)
#   실행: 레포 폴더에서
#     powershell -NoProfile -ExecutionPolicy Bypass -File .claude/skills/portfolio-build/serve.ps1
#   끄기: 그 창에서 Ctrl+C
#   Windows에 처음부터 들어 있는 PowerShell 5.1로 돕니다. 설치·관리자 권한이 필요 없고, 이 PC에서만 열립니다(localhost).
#   이 레포 폴더 안의 파일만 읽어서 보내고, 파일을 쓰거나 바꾸지 않습니다.
#   이 파일은 UTF-8(BOM 있음)로 저장해야 합니다 — BOM이 없으면 PowerShell 5.1에서 한글이 깨집니다.
param([ValidateRange(1, 65535)][int]$Port = 4600)

$ErrorActionPreference = 'Stop'
$sep = [IO.Path]::DirectorySeparatorChar
$root = [IO.Path]::GetFullPath([IO.Path]::Combine($PSScriptRoot, '..', '..', '..')).TrimEnd($sep)
$url = "http://localhost:$Port/"

$types = @{
  '.html' = 'text/html; charset=utf-8'; '.css' = 'text/css; charset=utf-8'
  '.js' = 'text/javascript; charset=utf-8'; '.mjs' = 'text/javascript; charset=utf-8'
  '.json' = 'application/json; charset=utf-8'; '.md' = 'text/markdown; charset=utf-8'
  '.txt' = 'text/plain; charset=utf-8'; '.cs' = 'text/plain; charset=utf-8'; '.tsv' = 'text/tab-separated-values'
  '.png' = 'image/png'; '.jpg' = 'image/jpeg'; '.jpeg' = 'image/jpeg'; '.gif' = 'image/gif'; '.webp' = 'image/webp'
  '.svg' = 'image/svg+xml'; '.ico' = 'image/x-icon'; '.mp4' = 'video/mp4'; '.webm' = 'video/webm'
  '.woff' = 'font/woff'; '.woff2' = 'font/woff2'; '.pdf' = 'application/pdf'
}

function Send-Bytes($res, [int]$status, [string]$type, [byte[]]$bytes, [bool]$headOnly) {
  $res.StatusCode = $status
  $res.ContentType = $type
  $res.Headers['Cache-Control'] = 'no-cache'          # 고친 파일이 새로 고침에 바로 보이게
  $res.ContentLength64 = $bytes.Length
  if ($headOnly) { return }
  # 받다가 멈춘 쪽(예: 일시정지한 영상)이 있으면 5초 뒤 그 연결만 끊음 — 한 번에 하나씩 보내므로 나머지가 기다리지 않게
  $write = $res.OutputStream.WriteAsync($bytes, 0, $bytes.Length)
  if (-not $write.Wait(5000)) { $res.Abort() }
}
function Send-Text($res, [int]$status, [string]$text, [bool]$headOnly) {
  Send-Bytes $res $status 'text/plain; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes($text)) $headOnly
}

function Send-File($ctx) {
  $req = $ctx.Request; $res = $ctx.Response
  $head = $req.HttpMethod -eq 'HEAD'
  if (-not $head -and $req.HttpMethod -ne 'GET') { return Send-Text $res 405 'GET만 됩니다' $false }

  $raw = ($req.RawUrl -split '[?#]', 2)[0]
  $path = $null
  try {
    $rel = [Uri]::UnescapeDataString($raw).TrimStart('/', '\')
    $path = [IO.Path]::GetFullPath([IO.Path]::Combine($root, $rel))
  } catch { }                                          # 파일 이름이 될 수 없는 글자 → 아래에서 404
  # 레포 폴더 밖(../ 등)은 보내지 않음
  if (-not $path -or -not ($path.TrimEnd($sep) -eq $root -or $path.StartsWith("$root$sep", [StringComparison]::Ordinal))) {
    return Send-Text $res 404 '없는 파일입니다' $head
  }
  if ([IO.Directory]::Exists($path)) {
    if (-not $raw.EndsWith('/')) {                     # 폴더 주소는 /로 끝나야 그 안의 상대 주소가 맞음
      $res.StatusCode = 301
      $res.RedirectLocation = '/' + $raw.Trim('/', '\') + '/'
      return
    }
    $path = [IO.Path]::Combine($path, 'index.html')
  }
  if (-not [IO.File]::Exists($path)) { return Send-Text $res 404 '없는 파일입니다' $head }

  $type = $types[[IO.Path]::GetExtension($path).ToLowerInvariant()]
  if (-not $type) { $type = 'application/octet-stream' }
  # 편집기가 열어 둔 파일도 읽을 수 있게 ReadWrite 공유로 엶
  $file = New-Object IO.FileStream($path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
  try {
    $memory = New-Object IO.MemoryStream
    $file.CopyTo($memory)
  } finally { $file.Dispose() }
  Send-Bytes $res 200 $type $memory.ToArray() $head
}

function Stop-PortInUse {
  Write-Host "포트 $Port 을(를) 이미 다른 프로그램이 쓰고 있습니다. 이미 띄운 미리보기라면 $url 을 그대로 여세요."
  Write-Host "다른 프로그램이라면 번호를 바꿔 실행하세요: 명령 끝에 -Port $($Port + 1)"
  exit 1
}

$used = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
if (@($used | Where-Object { $_.Port -eq $Port }).Count) { Stop-PortInUse }

$server = New-Object Net.HttpListener
$server.Prefixes.Add($url)
try { $server.Start() } catch [Net.HttpListenerException] {
  if ($_.Exception.ErrorCode -in 32, 48, 98, 183) { Stop-PortInUse }
  throw
}

Write-Host "미리보기: $url"
Write-Host "폴더: $root"
Write-Host '끄려면 Ctrl+C'
try {
  while ($server.IsListening) {
    $wait = $server.GetContextAsync()
    while (-not $wait.Wait(200)) { }                   # 짧게 끊어 기다려야 Ctrl+C가 먹음
    $ctx = $wait.Result
    try { Send-File $ctx }
    catch {                                            # 받던 쪽이 끊거나 파일을 못 읽어도 서버는 계속
      try { Send-Text $ctx.Response 500 "읽지 못했습니다: $($_.Exception.Message)" ($ctx.Request.HttpMethod -eq 'HEAD') } catch { }
    }
    finally { try { $ctx.Response.Close() } catch { } }
  }
} finally { $server.Close() }
