param([string]$SdkRoot="$PSScriptRoot\..\..\..\android-build-tools",[string]$JdkRoot="$PSScriptRoot\..\tools\jdk")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot\.."
. .\build-env.ps1
$android=Set-MemoryBuildEnvironment $SdkRoot $JdkRoot
$bt=$android.Tools
$lib=$android.Platform
$prod=(Get-ChildItem build/apk-*/classes.jar | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$build="build/test-"+[guid]::NewGuid().ToString('N').Substring(0,8)
New-Item -Type Directory -Force "$build/classes","$build/dex" | Out-Null
& "$bt/aapt2.exe" link -o "$build/raw.apk" -I $lib --manifest tests/AndroidManifest.xml
if($LASTEXITCODE){throw 'manifest'}
javac.exe --release 8 -encoding UTF-8 -cp "$lib;$prod;lib/zxing.jar" -d "$build/classes" tests/Checks.java tests/LanChecks.java tests/ApiChecks.java
if($LASTEXITCODE){throw 'javac'}
jar.exe cf "$build/tests.jar" -C "$build/classes" .
java.exe -cp "$bt/lib/d8.jar" com.android.tools.r8.D8 --release --min-api 28 --lib $lib --classpath $prod --output "$build/dex" "$build/tests.jar"
if($LASTEXITCODE){throw 'dex'}
jar.exe uf "$build/raw.apk" -C "$build/dex" classes.dex
& "$bt/zipalign.exe" -f 4 "$build/raw.apk" "$build/aligned.apk"
$env:MEMORY4K_SIGN=ConvertFrom-SecureString (Get-Content private/key.dpapi | ConvertTo-SecureString) -AsPlainText
try {
 java.exe -jar "$bt/lib/apksigner.jar" sign --ks private/memory4k.p12 --ks-pass env:MEMORY4K_SIGN --ks-key-alias memory4k --out build/checks.apk "$build/aligned.apk"
 if ($LASTEXITCODE){throw 'sign'}
} finally {Remove-Item Env:MEMORY4K_SIGN -ErrorAction SilentlyContinue}
