# Revisión gramatical con LanguageTool (Decisión: servicio en línea opcional)

En **Tinta Studio** se eligió la opción de **servicio en línea opcional de LanguageTool** (`https://api.languagetool.org/v2/check`), **desactivada por defecto** (`R11-04`..`R11-07`).

## Por qué se descartan las opciones con Java embebido
- Embeber un JRE mínimo (`jlink`) + `language_tool_python` + reglas offline añadiría ~220 MB al instalador, en contra del requisito de mantener la aplicación ligera.
- Sin activar la revisión en línea, Tinta Studio sigue funcionando **100 % sin conexión** y sin dependencias de Java.

## Funcionamiento del modo opcional en línea
- Requiere activación explícita en **Preferencias → Herramientas literarias → Revisión gramatical en línea** tras aceptar el diálogo de consentimiento.
- Solo envía texto al pulsar **Herramientas → Revisar gramática (`F7`)**, nunca en segundo plano ni al escribir.
- Respeta los límites de la API pública (bloques ≤ 18 KB UTF-8 entre párrafos, máximo 20 peticiones y 75 KB por minuto), usa `QtNetwork` (`QNetworkAccessManager`, cero dependencias nuevas) y permite configurar un servidor propio o cuenta Premium en **Avanzado**.
