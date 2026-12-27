## Beta: versión en Rust (alternativa)

Esta es una **alternativa en beta** de Remote Mouse, reescrita en Rust. La versión estable 1.1.0 en Python sigue siendo la recomendada y se mantiene en Releases.

- Descarga `RemoteMouse-beta.exe` (unos 1 MB, sin Python).
- Usa el mismo protocolo y los mismos archivos: el celular vinculado debería reconectar sin escanear el QR.
- Antes de abrirla, cierra la versión 1.1.0 desde la bandeja (**Salir**).
- Si Windows SmartScreen avisa: **Más información → Ejecutar de todas formas**.

**Conocido y pendiente de probar en Windows:**
- Si sales y vuelves a abrir enseguida, puede aparecer "puerto ocupado". Espera unos segundos.
- El volumen y el cambio de dispositivo de audio no están probados en Windows real.
- Los emojis no se escriben bien.
- El movimiento del mouse no está comprobado en Windows.
- Todavía no guarda `log.txt`.

Si algo falla, vuelve a la versión 1.1.0 y cuéntalo en un issue.
