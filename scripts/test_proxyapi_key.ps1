# Проверка ключа ProxyAPI (подставьте свой ключ в $key)
$key = "sk-2Mv8wtPEPR7xVAwD9lw30MHnCzzsuhPi"
$body = '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Hi"}]}'
$headers = @{
    "Content-Type"  = "application/json"
    "Authorization" = "Bearer $key"
}
try {
    $r = Invoke-RestMethod -Uri "https://api.proxyapi.ru/openai/v1/chat/completions" `
        -Method Post -Headers $headers -Body $body
    Write-Host "OK: ключ работает. Ответ модели:" $r.choices[0].message.content
} catch {
    Write-Host "Ошибка:" $_.Exception.Message
    if ($_.ErrorDetails.Message) { Write-Host $_.ErrorDetails.Message }
}
