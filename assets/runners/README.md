# Pipeline visual de corredores

El sistema visual de corredores carga automáticamente desde:

- `assets/runners/run/`
- `assets/runners/walk/`
- `assets/runners/idle/`

Formato soportado por cada carpeta:

1. Múltiples imágenes (frame-by-frame, ordenadas por nombre).
2. Una sola imagen como sprite sheet horizontal.

Notas:

- Puedes reemplazar sprites sin tocar código.
- Si faltan imágenes, se usa un fallback de corredor humano estilizado (vista trasera) generado en sprites.
