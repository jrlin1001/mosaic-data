# Optional release step on a Windows signing host. Run after build.py and before package.py.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('\A[0-9a-fA-F]{40}\z')]
    [string] $Thumbprint,

    [Parameter(Mandatory)]
    [uri] $TimestampUrl,

    [string] $Path = '.\output\MosaicData.exe'
)

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Signing requires Windows.' }
if (-not $TimestampUrl.IsAbsoluteUri -or $TimestampUrl.Scheme -notin @('http', 'https') -or
    -not $TimestampUrl.Host -or $TimestampUrl.UserInfo) {
    throw 'Supply the RFC 3161 timestamp service URL from your certificate provider.'
}
$target = Get-Item -LiteralPath $Path
if ($target -isnot [System.IO.FileInfo] -or $target.Name -ne 'MosaicData.exe' -or
    ($target.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
    throw 'Use the regular MosaicData.exe file created by launcher/build.py.'
}

$storePath = "Cert:\CurrentUser\My\$Thumbprint"
if (-not (Test-Path -LiteralPath $storePath)) {
    throw 'No matching signing certificate in CurrentUser\My.'
}
$cert = Get-Item -LiteralPath $storePath
if (-not $cert.HasPrivateKey -or $cert.Subject -eq $cert.Issuer) {
    throw 'Use an issued code signing certificate with access to its signing key.'
}
$chain = [System.Security.Cryptography.X509Certificates.X509Chain]::new()
try {
    $codeSigning = [System.Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.3')
    [void] $chain.ChainPolicy.ApplicationPolicy.Add($codeSigning)
    if (-not $chain.Build($cert)) {
        throw 'Windows could not validate this certificate for code signing.'
    }
} finally {
    $chain.Dispose()
}

$sdk = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'
$tool = Get-ChildItem -LiteralPath $sdk -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
    Sort-Object { [version] $_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName 'x64\signtool.exe' } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
    Select-Object -First 1
if (-not $tool) { throw 'Install the Windows SDK Signing Tools for x64.' }
if ((Get-AuthenticodeSignature -LiteralPath $target.FullName).Status -ne 'NotSigned') {
    throw 'Start with a fresh unsigned launcher.'
}

# /sha1 selects the certificate by its Windows thumbprint. Both digests use SHA-256.
& $tool sign /s My /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl.AbsoluteUri /td SHA256 /d 'Mosaic Data' $target.FullName
if ($LASTEXITCODE -ne 0) { throw "SignTool signing or timestamping failed ($LASTEXITCODE)." }
& $tool verify /pa /all /tw /v $target.FullName
if ($LASTEXITCODE -ne 0) { throw "SignTool verification failed ($LASTEXITCODE)." }
$signature = Get-AuthenticodeSignature -LiteralPath $target.FullName
if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode' -or
    $signature.SignerCertificate.Thumbprint -ne $Thumbprint -or
    $null -eq $signature.TimeStamperCertificate) {
    throw 'The launcher failed the Authenticode trust, publisher or timestamp check.'
}
Write-Output "Verified publisher $($signature.SignerCertificate.Subject) on $($target.FullName)"
