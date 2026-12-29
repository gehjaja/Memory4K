# Optional in a source-only copy. Does not install anything system-wide.
$ErrorActionPreference="Stop"
$target=Join-Path $PSScriptRoot 'lan_packages'
$verify="import sys; sys.path.insert(0,sys.argv[1]); import qrcode,cryptography; from cryptography import x509; from cryptography.hazmat.primitives.asymmetric import ec; import pathlib; assert all(pathlib.Path(m.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]).resolve()) for m in (qrcode,cryptography)); ec.generate_private_key(ec.SECP256R1()); qrcode.QRCode(border=4)"
if(Test-Path -LiteralPath $target){
    python -X utf8 -c $verify $target
    if($LASTEXITCODE){throw 'Existing lan_packages failed validation. Please preserve it separately before rebuilding the optional components.'}
} else {
    python -X utf8 -m pip install --only-binary=:all: --no-compile --target $target 'qrcode==8.3.1' 'cryptography==51.0.1'
    if($LASTEXITCODE){throw 'Unable to install local LAN components.'}
    python -X utf8 -c $verify $target
    if($LASTEXITCODE){throw 'LAN component validation failed.'}
}
Write-Host 'Memory4K LAN components ready.'
