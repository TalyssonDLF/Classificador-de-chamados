fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").unwrap() == "windows" {
        println!("cargo:rerun-if-changed=Nexo.ico");
        println!("cargo:rerun-if-changed=nexo.rc");
        let out = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap()).join("icon.o");
        let status = std::process::Command::new("x86_64-w64-mingw32-windres")
            .args(["nexo.rc", "-O", "coff", "-o"]).arg(&out)
            .status().expect("Instale o windres do MinGW");
        assert!(status.success());
        println!("cargo:rustc-link-arg={}", out.display());
    }
}
