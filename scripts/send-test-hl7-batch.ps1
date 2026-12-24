param(
  [string]$MllpHost = "127.0.0.1",
  [int]$Port = 6661,
  [int]$Count = 50,
  [int]$DelayMs = 20,
  [int]$HighEvery = 5,
  [string]$SenderApplication = "B&E",
  [string]$SenderFacility = "HEMAX5",
  [string]$ApiBaseUrl = "http://127.0.0.1:8000",
  [switch]$SkipApiCheck
)

$ErrorActionPreference = "Stop"

if ($Count -le 0) {
  throw "Count must be greater than 0"
}

if ($DelayMs -lt 0) {
  throw "DelayMs cannot be negative"
}

function New-ControlId {
  param([int]$Index)
  return "CTRL-BATCH-" + [DateTime]::UtcNow.ToString("yyyyMMddHHmmssfff") + "-" + $Index
}

function Convert-ToMllpFrame {
  param(
    [Parameter(Mandatory = $true)][string]$Payload,
    [string]$EncodingName = "utf-8"
  )

  $encoding = [System.Text.Encoding]::GetEncoding($EncodingName)
  $payloadBytes = $encoding.GetBytes($Payload)
  $frame = New-Object byte[] ($payloadBytes.Length + 3)
  $frame[0] = 0x0B
  [Array]::Copy($payloadBytes, 0, $frame, 1, $payloadBytes.Length)
  $frame[$payloadBytes.Length + 1] = 0x1C
  $frame[$payloadBytes.Length + 2] = 0x0D
  return $frame
}

function Convert-FromMllpFrame {
  param(
    [Parameter(Mandatory = $true)][byte[]]$Frame,
    [string]$EncodingName = "utf-8"
  )

  if ($Frame.Length -lt 3) {
    throw "ACK frame too short"
  }
  if ($Frame[0] -ne 0x0B) {
    throw "ACK without MLLP start block"
  }
  if ($Frame[$Frame.Length - 2] -ne 0x1C -or $Frame[$Frame.Length - 1] -ne 0x0D) {
    throw "ACK without MLLP end block"
  }

  $encoding = [System.Text.Encoding]::GetEncoding($EncodingName)
  return $encoding.GetString($Frame, 1, $Frame.Length - 3)
}

function Receive-Ack {
  param([System.Net.Sockets.NetworkStream]$Stream)

  $ackBuffer = New-Object System.Collections.Generic.List[byte]
  while ($true) {
    $value = $Stream.ReadByte()
    if ($value -lt 0) {
      break
    }
    $ackBuffer.Add([byte]$value)
    $count = $ackBuffer.Count
    if ($count -ge 2 -and $ackBuffer[$count - 2] -eq 0x1C -and $ackBuffer[$count - 1] -eq 0x0D) {
      break
    }
  }

  if ($ackBuffer.Count -eq 0) {
    throw "No ACK received"
  }

  return Convert-FromMllpFrame -Frame $ackBuffer.ToArray()
}

function Get-AckCode {
  param([string]$Ack)

  $msa = ($Ack -split "`r") | Where-Object { $_ -like "MSA|*" } | Select-Object -First 1
  if (-not $msa) {
    return "UNKNOWN"
  }

  $parts = $msa -split "\|"
  if ($parts.Length -lt 2 -or [string]::IsNullOrWhiteSpace($parts[1])) {
    return "UNKNOWN"
  }

  return $parts[1].Trim()
}

$ackCounters = @{
  AA = 0
  AE = 0
  AR = 0
  UNKNOWN = 0
}

$sendErrors = 0
$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

Write-Host "[BATCH] Sending $Count HL7 messages to ${MllpHost}:$Port (delay ${DelayMs}ms)"

for ($i = 1; $i -le $Count; $i++) {
  $controlId = New-ControlId -Index $i
  $timestamp = [DateTime]::UtcNow.ToString("yyyyMMddHHmmss")
  $patientId = "P-" + $i.ToString("00000")
  $patientName = "SIM^PATIENT$i"

  $isHigh = $HighEvery -gt 0 -and ($i % $HighEvery -eq 0)
  $obsValue = if ($isHigh) { "15.6" } else { "7.2" }
  $abnormalFlag = if ($isHigh) { "H" } else { "N" }

  $segments = @(
    "MSH|^~\&|$SenderApplication|$SenderFacility|LIS|NEXOBIO|$timestamp||ORU^R01|$controlId|P|2.3.1",
    "PID|1||$patientId||$patientName||19800101|M",
    "OBR|1||ORD-$i|CBC^Complete Blood Count||$timestamp",
    "OBX|1|NM|WBC^White Blood Cells||$obsValue|10^3/uL|4.0-11.0|$abnormalFlag|||F"
  )

  $payload = [string]::Join("`r", $segments)
  $frame = Convert-ToMllpFrame -Payload $payload

  try {
    $client = [System.Net.Sockets.TcpClient]::new()
    try {
      $client.Connect($MllpHost, $Port)
      $stream = $client.GetStream()
      $stream.WriteTimeout = 10000
      $stream.ReadTimeout = 10000

      $stream.Write($frame, 0, $frame.Length)
      $stream.Flush()

      $ack = Receive-Ack -Stream $stream
      $ackCode = Get-AckCode -Ack $ack

      if (-not $ackCounters.ContainsKey($ackCode)) {
        $ackCounters[$ackCode] = 0
      }
      $ackCounters[$ackCode] += 1
    }
    finally {
      $client.Dispose()
    }
  }
  catch {
    $sendErrors += 1
    $ackCounters["UNKNOWN"] += 1
    Write-Warning "[BATCH] Message $i failed: $($_.Exception.Message)"
  }

  if ($DelayMs -gt 0) {
    [System.Threading.Thread]::Sleep($DelayMs)
  }
}

$stopwatch.Stop()
$totalSeconds = [Math]::Max($stopwatch.Elapsed.TotalSeconds, 0.001)
$throughput = [Math]::Round($Count / $totalSeconds, 2)

Write-Host ""
Write-Host "[BATCH] Completed"
Write-Host "[BATCH] Elapsed: $([Math]::Round($stopwatch.Elapsed.TotalMilliseconds, 0)) ms"
Write-Host "[BATCH] Throughput: $throughput msg/s"
Write-Host "[BATCH] ACK AA: $($ackCounters['AA'])"
Write-Host "[BATCH] ACK AE: $($ackCounters['AE'])"
Write-Host "[BATCH] ACK AR: $($ackCounters['AR'])"
Write-Host "[BATCH] ACK UNKNOWN: $($ackCounters['UNKNOWN'])"
Write-Host "[BATCH] Send errors: $sendErrors"

if (-not $SkipApiCheck) {
  try {
    Write-Host ""
    Write-Host "[BATCH] API health snapshot:"
    $health = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/integrations/lis/health" -TimeoutSec 10
    $health | Select-Object mllp_running, storage_mode, profiles_count, messages_count, outbox_pending, outbox_dead_letter | Format-List

    Write-Host "[BATCH] Last traces from API:"
    $messages = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/integrations/lis/messages?limit=5" -TimeoutSec 10
    $messages | Select-Object -First 5 record_id, profile_id, control_id, message_type, trigger_event, received_at | Format-Table
  }
  catch {
    Write-Warning "[BATCH] Could not query API health/messages. Error: $($_.Exception.Message)"
  }
}