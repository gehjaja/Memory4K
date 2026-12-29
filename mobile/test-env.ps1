$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$env:ANDROID_SDK_ROOT=(Resolve-Path tools).Path
$env:ANDROID_HOME=$env:ANDROID_SDK_ROOT
$env:ANDROID_USER_HOME="$env:ANDROID_HOME\user"
$env:ANDROID_EMULATOR_HOME=$env:ANDROID_USER_HOME
$env:ANDROID_AVD_HOME="$env:ANDROID_HOME\avd"
$env:ANDROID_ADB_SERVER_PORT='5049'
$env:ADB_SERVER_SOCKET='tcp:127.0.0.1:5049'
$adb="$env:ANDROID_HOME\platform-tools\adb.exe"
$serial="emulator-5574"
$env:PATH="$env:ANDROID_HOME\platform-tools;$env:PATH"
function Invoke-TestDevice { & $adb -P 5049 -s $serial @args }

