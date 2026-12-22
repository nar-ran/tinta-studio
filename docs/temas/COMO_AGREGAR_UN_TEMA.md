# Cómo agregar un tema a la galería

1. Pon las capturas (JPG, ~1280×800) en `docs/temas/img/`, por ejemplo `otono-1.jpg` (Manuscrito) y `otono-2.jpg` (Personajes).
2. Pon el `.zip` del tema en `docs/temas/descargas/`, por ejemplo `otono.zip`.
3. Agrega una entrada al final de la lista en `docs/temas/temas.json`:

```json
{
  "id": "otono",
  "nombre": "Otoño",
  "autora": "Seudónimo de quien lo hizo",
  "descripcion": "Una o dos frases.",
  "tipo": "Colores",
  "con_qss": false,
  "con_imagenes": false,
  "colores": ["#bg", "#panel", "#gold", "#green", "#red", "#blue", "#paper"],
  "oscuro": false,
  "vistas": ["img/otono-1.jpg", "img/otono-2.jpg"],
  "descarga": "descargas/otono.zip"
}
```

4. Haz commit y push. GitHub Pages se actualiza solo en uno o dos minutos.

Recuerda la coma entre entradas y que `tipo` es solo el texto gris junto al botón.
