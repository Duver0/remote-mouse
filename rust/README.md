# Remote Mouse en Rust (beta)

Alternativa en beta del agente de Windows, escrita en Rust. El celular usa la misma web de `web/` y el mismo protocolo que la versión 1.1.0 en Python, que sigue en la raíz del repositorio.

## Compilar
Requiere Rust estable y Windows (MSVC).

    cargo build --release --target x86_64-pc-windows-msvc

Pruebas de comparación contra la versión Python (desde esta carpeta, con el repo completo):

    python tests-py/diff.py
    python tests-py/compat.py

## Estado
Ver `release-notes-beta.md`. Se publica como prerelease en la rama `rust-beta`; no reemplaza la versión estable.
