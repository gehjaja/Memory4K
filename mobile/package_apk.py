from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import sys
directory=Path(sys.argv[1])
with ZipFile(directory/'raw.apk','a',compression=ZIP_DEFLATED) as apk:
    apk.write(directory/'dex/classes.dex','classes.dex')
    for arch in ('arm64-v8a','x86_64'):
        apk.write(f'lib/{arch}/libmemory4k.so')

