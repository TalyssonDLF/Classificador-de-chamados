"""Confere estrutura e hashes do pacote macOS. Não substitui Gatekeeper."""
import hashlib
import plistlib
import struct
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
archive = root.parent/"web/downloads/Nexo-1.0.0-macOS-arm64.zip"
with zipfile.ZipFile(archive) as package:
    assert package.testzip() is None
    def read(name):
        return package.read("Nexo.app/Contents/"+name)
    code = read("MacOS/Nexo")
    assert package.getinfo("Nexo.app/Contents/MacOS/Nexo").external_attr >> 16 & 0o111
    assert struct.unpack_from("<II",code)==(0xfeedfacf,0x100000c)
    offset=32
    for n in range(struct.unpack_from("<I",code,16)[0]):
        command,size=struct.unpack_from("<II",code,offset)
        if command==0x1d:
            sig=struct.unpack_from("<I",code,offset+8)[0]
            break
        offset+=size
    else:
        raise ValueError("Sem assinatura")
    assert struct.unpack_from(">I",code,sig)[0]==0xfade0cc0
    cd = sig + struct.unpack_from(">I",code,sig+16)[0]
    magic,length,version,flags,start,ident,special,count,limit = struct.unpack_from(">9I",code,cd)
    assert magic==0xfade0c02 and flags&2 and limit==sig
    assert code[cd+36:cd+38]==bytes([32,2])
    stride=1 << code[cd+39]
    assert count==(limit+stride-1)//stride
    def check(index, content):
        position=cd+start+index*32
        assert hashlib.sha256(content).digest()==code[position:position+32],index
    for i in range(count):
        check(i,code[stride*i:min(limit,stride*(i+1))])
    check(-1,read("Info.plist"))
    resources=read("_CodeSignature/CodeResources")
    check(-3,resources)
    for path,meta in plistlib.loads(resources)["files2"].items():
        assert hashlib.sha256(read(path)).digest()==meta["hash2"]
    print(f"Apple Silicon · {count} páginas validadas e recursos íntegros")
