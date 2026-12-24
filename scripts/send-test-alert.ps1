param(
    [ValidateSet("info", "warning", "critical")]
    [string]$Severity = "warning",
    [string]$Alertname = "LisGatewayManualTest",
    [string]$Component = "lis-gateway",
    [string]$Transport = "manual"
)

$alert = @{
    labels = @{
        alertname = $Alertname
        severity = $Severity
        component = $Component
        transport = $Transport
    }
    annotations = @{
        summary = "Prueba manual de alerta"
        description = "Alerta enviada manualmente para validar pipeline Prometheus -> Alertmanager -> webhook"
    }
    startsAt = (Get-Date).ToUniversalTime().ToString("o")
}

$json = @($alert) | ConvertTo-Json -Depth 8 -Compress
if (-not $json.TrimStart().StartsWith("[")) {
    $json = "[$json]"
}

$requestParams = @{
    Method = "Post"
    Uri = "http://127.0.0.1:9093/api/v2/alerts"
    ContentType = "application/json"
    Body = $json
}

try {
    Invoke-RestMethod @requestParams | Out-Null
}
catch {
    Write-Error "No se pudo enviar alerta de prueba a Alertmanager: $($_.Exception.Message)"
    throw
}

Write-Host "Alerta enviada a Alertmanager con severity=$Severity" -ForegroundColor Green
Write-Host "Revisa logs del webhook: docker logs solid-python-alert-webhook --tail 100" -ForegroundColor Cyan
