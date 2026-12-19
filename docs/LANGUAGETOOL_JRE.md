# Revisión gramatical local con LanguageTool (Requisitos técnicos)

La revisión gramatical avanzada con **LanguageTool** está desactivada de forma intencional en la versión actual de Tinta Studio (decisión `R2-42`) porque LanguageTool depende de **Java (JVM)** y no es viable ejecutarlo en Python puro sin uno de los dos enfoques siguientes:

## Opción 1 · JRE embebido en el instalador (~40 MB adicionales)
- Generar un runtime mínimo con `jlink` (solo los módulos necesarios para LanguageTool: `java.base`, `java.logging`, `java.xml`, `java.sql`, `java.desktop`, `jdk.httpserver`).
- Incluir el paquete `language_tool_python` apuntando al `java` embebido y al diccionario/reglas offline de español (~180 MB comprimidos).
- Ventaja: funciona 100 % offline sin que la usuaria instale Java aparte.
- Desventaja: aumenta el tamaño del instalador en ~220 MB.

## Opción 2 · Servidor LanguageTool como proceso externo opcional
- La usuaria inicia su propio servidor local (`languagetool-server` en `http://localhost:8081`) o instala Java en su sistema.
- Tinta Studio consulta el endpoint local `/v2/check` vía HTTP sin enviar datos a internet.
- Ventaja: instalador ligero (~0 MB extra).
- Desventaja: requiere instalación manual previa por parte de la usuaria.

## Estado actual de análisis nativo (sin Java)
Mientras no se elija una de las dos opciones anteriores, Tinta Studio cubre de forma 100 % nativa y offline:
- Ortografía Hunspell (`spylls`).
- Legibilidad Fernández-Huerta y detección de párrafos sobrecargados.
- Repeticiones cercanas, muletillas por n-gramas (1–3 palabras) y diccionario de sinónimos en español.
