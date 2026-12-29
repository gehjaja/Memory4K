param([string[]] $Abis=@('arm64-v8a','x86_64'))
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$ndk=(Resolve-Path tools/android/android-ndk-r27c).Path
$cm=(Resolve-Path tools/cmake/bin).Path
foreach($abi in $Abis){
  $dest="build/native-$abi"
  & "$cm/cmake.exe" -S . -B $dest -G Ninja "-DCMAKE_MAKE_PROGRAM=$cm/ninja.exe" "-DCMAKE_TOOLCHAIN_FILE=$ndk/build/cmake/android.toolchain.cmake" "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON
  if($LASTEXITCODE){throw 'CMake configure failed'}
  & "$cm/cmake.exe" --build $dest --target memory4k --parallel 8
  if($LASTEXITCODE){throw 'Native compilation failed'}
  New-Item -ItemType Directory -Force -Path "lib/$abi" | Out-Null
  & "$ndk/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip.exe" -o "lib/$abi/libmemory4k.so" "$dest/libmemory4k.so"
  if($LASTEXITCODE){throw 'Native strip failed'}
}
