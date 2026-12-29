. "$PSScriptRoot\test-env.ps1"
$avd="$env:ANDROID_AVD_HOME\fourkb.avd"
New-Item -Type Directory -Path $avd,$env:ANDROID_USER_HOME -Force | Out-Null
@"
avd.ini.encoding=UTF-8
path=$avd
target=android-34
"@ | Set-Content "$env:ANDROID_AVD_HOME\fourkb.ini" -Encoding ascii
@"
AvdId=fourkb
avd.ini.displayname=Memory4k
abi.type=x86_64
hw.cpu.arch=x86_64
hw.cpu.ncore=4
hw.ramSize=6144
hw.lcd.width=1080
hw.lcd.height=2340
hw.lcd.density=420
hw.gpu.enabled=yes
hw.keyboard=yes
hw.audioInput=no
hw.camera.back=none
hw.camera.front=none
hw.gps=no
hw.sensors.proximity=no
hw.mainKeys=no
disk.dataPartition.size=10G
image.sysdir.1=$env:ANDROID_HOME\image\x86_64\
tag.id=default
tag.display=Default
vm.heapSize=512
"@ | Set-Content "$avd\config.ini" -Encoding ascii
& $adb -P 5049 start-server
$proc=Start-Process -FilePath "$env:ANDROID_HOME\emulator\emulator.exe" -WindowStyle Hidden -ArgumentList @('-avd','fourkb','-port','5574','-no-snapshot','-no-window','-no-audio','-no-boot-anim','-no-metrics','-gpu','swiftshader_indirect','-no-skin') -RedirectStandardOutput 'tools/emu.log' -RedirectStandardError 'tools/emu.err' -PassThru
$proc.Id
Start-Sleep -Seconds 3
Get-Content tools/emu.err -Tail 6;Get-Content tools/emu.log -Tail 12
& $adb -P 5049 devices

