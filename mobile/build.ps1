param([string]$SdkRoot="$PSScriptRoot\..\..\android-build-tools",[string]$JdkRoot="$PSScriptRoot\tools\jdk")
$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
. .\build-env.ps1
$android=Set-MemoryBuildEnvironment $SdkRoot $JdkRoot
$bt=$android.Tools
$lib=$android.Platform
function Confirm-BuildStep([string]$name){if($LASTEXITCODE -ne 0){throw "Failed: $name"}}
New-Item -ItemType Directory -Force out,build,private | Out-Null
$build="build/apk-"+[guid]::NewGuid().ToString('N').Substring(0,8)
New-Item -Type Directory -Force "$build/classes","$build/dex" | Out-Null
$env:MEMORY4K_ASSETS=(Join-Path $build 'assets')
python -X utf8 prepare.py
Confirm-BuildStep prepare
foreach($f in 'ui','study','review','phone','transfer'){node --check "$env:MEMORY4K_ASSETS/$f.js";Confirm-BuildStep $f}
& "$bt/aapt2.exe" compile --dir res -o "$build/res.zip"
Confirm-BuildStep compile
& "$bt/aapt2.exe" link -o "$build/raw.apk" -I $lib --manifest AndroidManifest.xml -A $env:MEMORY4K_ASSETS --min-sdk-version 28 --target-sdk-version 34 "$build/res.zip"
Confirm-BuildStep link
$sourceFiles=(Get-ChildItem src/*.java).FullName
javac.exe --release 8 -encoding UTF-8 -cp "$lib;lib/zxing.jar" -d "$build/classes" $sourceFiles
Confirm-BuildStep javac
jar.exe cf "$build/classes.jar" -C "$build/classes" .
Confirm-BuildStep jar
java.exe -cp "$bt/lib/d8.jar" com.android.tools.r8.D8 --release --min-api 28 --lib $lib --output "$build/dex" "$build/classes.jar" lib/zxing.jar
Confirm-BuildStep dex
python -X utf8 package_apk.py "$build"
Confirm-BuildStep package
& "$bt/zipalign.exe" -f 4 "$build/raw.apk" "$build/aligned.apk"
Confirm-BuildStep alignment
$keystore='private/memory4k.p12'
$passFile='private/key.dpapi'
if(!(Test-Path $keystore)){
    if(Test-Path $passFile){throw "Incomplete signing material"}
    $bytes=[System.Security.Cryptography.RandomNumberGenerator]::GetBytes(36)
    $secret=ConvertTo-SecureString ([Convert]::ToBase64String($bytes)) -AsPlainText -Force
    ConvertFrom-SecureString $secret | Set-Content $passFile
}
$env:MEMORY4K_SIGN=ConvertFrom-SecureString (Get-Content $passFile | ConvertTo-SecureString) -AsPlainText
try{
  if(!(Test-Path $keystore)){
    keytool.exe -genkeypair -keystore $keystore -storetype PKCS12 -storepass:env MEMORY4K_SIGN -keyalg RSA -keysize 3072 -validity 12000 -alias memory4k -dname "CN=Memory4K Android, O=Memory Lab"
    Confirm-BuildStep keytool
  }
  $apk="out/Memory4K-2.0.0.apk"
  java.exe -jar "$bt/lib/apksigner.jar" sign --ks $keystore --ks-pass env:MEMORY4K_SIGN --ks-key-alias memory4k --v1-signing-enabled false --out $apk "$build/aligned.apk"
  Confirm-BuildStep sign
} finally {Remove-Item Env:MEMORY4K_SIGN -ErrorAction SilentlyContinue}
java.exe -jar "$bt/lib/apksigner.jar" verify --verbose --print-certs $apk
Confirm-BuildStep verify
& "$bt/zipalign.exe" -c 4 $apk
Confirm-BuildStep zipalign
(Get-FileHash $apk).Hash.ToLowerInvariant() | Set-Content -Encoding ascii -LiteralPath "$apk.sha256"
Get-FileHash $apk | Format-List
Get-Item $apk | Select-Object Length
