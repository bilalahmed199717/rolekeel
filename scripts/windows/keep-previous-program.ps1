# Run by the installer BEFORE it replaces an older program: keeps ONE checked copy of the files about to be replaced.
#   keep-previous-program.ps1 -App <installed folder> -Dest <folder for the copy> -Version <text> -Kind <text>
# Result: <Dest>\previous-program.zip and <Dest>\previous-program.json (SHA-256 of every file and of the .zip itself).
# The copy is written under temporary names, read back and compared, and only then does it replace an older copy. Any
# problem leaves the older copy as it was and exits with a number other than 0. Nothing in -App is changed or deleted.
param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Dest, [string]$Version = '', [string]$Kind = 'program')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zip = Join-Path $Dest 'previous-program.zip'; $json = Join-Path $Dest 'previous-program.json'
$zipNew = "$zip.partial"; $jsonNew = "$json.partial"
function Hash-Stream($stream) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { ([BitConverter]::ToString($sha.ComputeHash($stream)) -replace '-', '').ToLowerInvariant() } finally { $sha.Dispose() }
}
function Hash-File($path) {
    $s = [System.IO.File]::OpenRead($path)
    try { Hash-Stream $s } finally { $s.Dispose() }
}
try {
    $root = (Resolve-Path -LiteralPath $App).Path.TrimEnd('\')
    New-Item -ItemType Directory -Force $Dest | Out-Null
    foreach ($leftover in $zipNew, $jsonNew) { if (Test-Path -LiteralPath $leftover) { Remove-Item -LiteralPath $leftover -Force } }
    $files = [ordered]@{}; $folders = New-Object System.Collections.ArrayList
    $items = Get-ChildItem -LiteralPath $root -Recurse -Force | Sort-Object FullName
    foreach ($item in $items) {
        $rel = $item.FullName.Substring($root.Length + 1).Replace('\', '/')
        if ($rel -match '^unins\d+\.(exe|dat|msg)$') { continue }   # the installer's own uninstaller is not the program
        if ($item.PSIsContainer) { [void]$folders.Add($rel) } else { $files[$rel] = Hash-File $item.FullName }
    }
    if ($files.Count -eq 0) { throw 'nothing to keep' }
    $archive = [System.IO.Compression.ZipFile]::Open($zipNew, 'Create')
    try {
        foreach ($rel in $folders) { [void]$archive.CreateEntry($rel + '/') }
        foreach ($rel in $files.Keys) {
            $entry = $archive.CreateEntry($rel, [System.IO.Compression.CompressionLevel]::Optimal)
            $in = [System.IO.File]::OpenRead((Join-Path $root ($rel.Replace('/', '\'))))
            $out = $entry.Open()
            try { $in.CopyTo($out) } finally { $out.Dispose(); $in.Dispose() }
        }
    } finally { $archive.Dispose() }
    # read it back: every file in the .zip against the hash taken from the installed file
    $archive = [System.IO.Compression.ZipFile]::OpenRead($zipNew)
    try {
        $seen = 0
        foreach ($entry in $archive.Entries) {
            if ($entry.FullName.EndsWith('/')) { continue }
            $stream = $entry.Open()
            try { $h = Hash-Stream $stream } finally { $stream.Dispose() }
            if ($files[$entry.FullName] -ne $h) { throw "$($entry.FullName) was not copied correctly" }
            $seen++
        }
        if ($seen -ne $files.Count) { throw 'the copy holds a different set of files' }
    } finally { $archive.Dispose() }
    $manifest = [ordered]@{ schema = 1; kind = $Kind; version = $Version; made_at = (Get-Date).ToString('s');
        installed_in = $root; zip_sha256 = (Hash-File $zipNew); zip_bytes = (Get-Item -LiteralPath $zipNew).Length;
        files = $files; folders = @($folders) }
    [System.IO.File]::WriteAllText($jsonNew, ($manifest | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
    # only now does it replace the earlier copy: the earlier one is set aside, the new one moved in, then the old one dropped
    foreach ($pair in @(@($zip, "$zip.old"), @($json, "$json.old"))) { if (Test-Path -LiteralPath $pair[0]) { Move-Item -LiteralPath $pair[0] -Destination $pair[1] -Force } }
    Move-Item -LiteralPath $zipNew -Destination $zip
    Move-Item -LiteralPath $jsonNew -Destination $json
    foreach ($old in "$zip.old", "$json.old") { if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Force } }
    exit 0
} catch {
    foreach ($leftover in $zipNew, $jsonNew) { if (Test-Path -LiteralPath $leftover) { Remove-Item -LiteralPath $leftover -Force -ErrorAction SilentlyContinue } }
    foreach ($pair in @(@($zip, "$zip.old"), @($json, "$json.old"))) {   # put an earlier copy back if the swap was interrupted by an error
        if ((Test-Path -LiteralPath $pair[1]) -and -not (Test-Path -LiteralPath $pair[0])) { Move-Item -LiteralPath $pair[1] -Destination $pair[0] -ErrorAction SilentlyContinue }
    }
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 3
}
