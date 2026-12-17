"""Reúne licenças das dependências locais do cliente compilado."""
from pathlib import Path
import tomllib

source = Path.home()/".cargo"/"registry"/"src"
with open("target/Avisos.txt","w", encoding="utf-8") as out:
    print("Nexo Desktop · Bibliotecas de terceiros\nWebView2 Loader © Microsoft Corporation\n",file=out)
    for package in tomllib.loads(Path("Cargo.lock").read_text())["package"]:
        name = package["name"]+"-"+package["version"]
        for folder in source.glob("*/"+name):
            meta = tomllib.loads((folder/"Cargo.toml").read_text())["package"]
            print("\n"+name,meta.get("license",""),meta.get("repository",""),file=out)
            for f in sorted(folder.glob("LICEN*"))+sorted(folder.glob("COPYING*")):
                if f.is_file() and f.suffix!=".spdx":
                    print(f.read_text(errors="replace"),file=out)
