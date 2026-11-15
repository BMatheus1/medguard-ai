param([Parameter(Mandatory)][string]$Output)

$ErrorActionPreference = 'Stop'
$text = 'Estou com falta de ar. Hoje participei de uma consulta demonstrativa. Sinto muito cansaço.'
$path = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
$voice = New-Object -ComObject SAPI.SpVoice
$voices = $voice.GetVoices('Language=416')
if ($voices.Count -eq 0) {
    throw 'Instale uma voz SAPI para português brasileiro ou grave o texto do roteiro em WAV.'
}
$voice.Voice = $voices.Item(0)
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
$stream = New-Object -ComObject SAPI.SpFileStream
$stream.Open($path, 3)
try {
    $voice.AudioOutputStream = $stream
    [void]$voice.Speak($text)
}
finally {
    $stream.Close()
}
Get-Item -LiteralPath $path | Select-Object Name,Length
