# Resolve both the small workspace SDK and the usual Android SDK layout.
function Set-MemoryBuildEnvironment([string]$SdkRoot,[string]$JdkRoot) {
    $env:JAVA_HOME=(Resolve-Path -LiteralPath $JdkRoot).Path
    if(!(Test-Path -LiteralPath "$env:JAVA_HOME\bin\javac.exe")){throw 'Specify a JDK 17 or newer with -JdkRoot'}
    $env:PATH="$env:JAVA_HOME\bin;$env:PATH"
    $sdk=(Resolve-Path -LiteralPath $SdkRoot).Path
    $platform="$sdk\platform\android-34\android.jar"
    if(!(Test-Path -LiteralPath $platform)){$platform="$sdk\platforms\android-34\android.jar"}
    $tools="$sdk\build-tools\android-14"
    if(!(Test-Path -LiteralPath "$tools\aapt2.exe")){
        $tools=Get-ChildItem -Directory -LiteralPath "$sdk\build-tools" |
          Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' -and (Test-Path -LiteralPath "$($_.FullName)\lib\apksigner.jar") } |
          Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1 -ExpandProperty FullName
    }
    if(!$tools){throw 'No suitable Android build tools found.'}
    foreach($file in 'lib\apksigner.jar','lib\d8.jar','aapt2.exe','zipalign.exe'){
        if(!(Test-Path -LiteralPath "$tools\$file")){throw "Missing $file under $tools"}
    }
    return [pscustomobject]@{ Tools=$tools; Platform=(Resolve-Path -LiteralPath $platform).Path }
}
