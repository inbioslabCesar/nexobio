param(
  [string]$MllpHost = "127.0.0.1",
  [int]$Port = 6661,
  [string]$SenderApplication = "B&E",
  [string]$SenderFacility = "HEMAX5",
  [string]$PatientId = "P-0001",
  [string]$PatientName = "DOE^JOHN",
  [string]$ObservationId = "WBC^White Blood Cells",
  [string]$ObservationValue = "12.4",
  [string]$Units = "10^3/uL",
  [string]$ReferenceRange = "4.0-11.0",
  [string]$AbnormalFlag = "H",
  [string]$ApiBaseUrl = "http://127.0.0.1:8000",
  [switch]$SkipApiCheck
)

$ErrorActionPreference = "Stop"

function New-ControlId {
  return "CTRL-" + [DateTime]::UtcNow.ToString("yyyyMMddHHmmssfff")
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

$controlId = New-ControlId
$timestamp = [DateTime]::UtcNow.ToString("yyyyMMddHHmmss")

$segments = @(
  "MSH|^~\&|$SenderApplication|$SenderFacility|LIS|NEXOBIO|$timestamp||ORU^R01|$controlId|P|2.3.1",
  "PID|1||$PatientId||$PatientName||19800101|M",
  "OBR|1||ORD-001|CBC^Complete Blood Count||$timestamp",
  "OBX|1|NM|$ObservationId||$ObservationValue|$Units|$ReferenceRange|$AbnormalFlag|||F"
)

$payload = [string]::Join("`r", $segments)
$frame = Convert-ToMllpFrame -Payload $payload

Write-Host "[SIM] Sending HL7 ORU message to ${MllpHost}:$Port"
Write-Host "[SIM] Control ID: $controlId"

$client = [System.Net.Sockets.TcpClient]::new()
try {
  $client.Connect($MllpHost, $Port)
  $stream = $client.GetStream()
  $stream.WriteTimeout = 10000
  $stream.ReadTimeout = 10000

  $stream.Write($frame, 0, $frame.Length)
  $stream.Flush()

  $ackBuffer = New-Object System.Collections.Generic.List[byte]
  while ($true) {
    $value = $stream.ReadByte()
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

  $ackText = Convert-FromMllpFrame -Frame $ackBuffer.ToArray()
  Write-Host "[SIM] ACK received:"
  Write-Host $ackText
}
finally {
  $client.Dispose()
}

if (-not $SkipApiCheck) {
  try {
    $url = "$ApiBaseUrl/integrations/lis/messages?limit=5"
    $messages = Invoke-RestMethod -Method Get -Uri $url -TimeoutSec 10
    Write-Host "[SIM] Last traces from API:"
    $messages | Select-Object -First 5 record_id, profile_id, control_id, message_type, trigger_event, received_at | Format-Table
  }
  catch {
    Write-Warning "Could not query API traces. Check API URL or skip with -SkipApiCheck. Error: $($_.Exception.Message)"
  }
}