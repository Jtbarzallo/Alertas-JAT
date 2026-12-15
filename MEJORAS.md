# MEJORAS: Alertas JAT
Lista interna: revisarla antes de cada cambio y agregar aquí cada mejora nueva.
Regla fija: todo tiene respaldo. Ninguna mejora debe dañar lo que ya funciona.

## Hecho en v1.0.0 (15 dic 2026)
Fallas de whatsapp_alerta.py (JAT Express) corregidas:
- [x] 1. No veía los mensajes recién llegados (no leía el archivo -wal de Windows)
- [x] 2. Al abrir repetía todas las notas viejas
- [x] 3. Con mensajes largos desaparecían los botones
- [x] 4. Dos mensajes en el mismo segundo: se perdía uno
- [x] 5. Notas vacías por el numerito de no leídos
- [x] 6. Categorías equivocadas (ahora son palabras completas)
- [x] 7. Sin respaldo automático
Nuevo:
- [x] Ventana con lista, buscador, filtros por tipo, letra grande y nombre en negritas
- [x] 📎 Pegar en factura (PDF) con vista previa y sugerencia de factura por número o nombre
- [x] Un solo aviso con ◀ ▶ en vez de una ventana por mensaje
- [x] Historial en Excel, WhatsApp Web, abrir con Windows (opcional), una sola copia, actualizaciones

Lo que hacía lento al anterior: copiaba y consultaba la base cada 3 segundos aunque nada cambiara. Ahora solo trabaja si hubo cambios.

## Hecho en v1.1.0 (15 dic 2026)
Jorge: "¿y si necesito pegar mensajes de días anteriores y de otro chat?"
Lluvia de ideas: leer los chats guardados de WhatsApp (descartado: están cifrados y sería saltarse su protección); automatizar WhatsApp Web (descartado: frágil y WhatsApp puede bloquear la cuenta); copiar en WhatsApp y que el programa ordene solo nombre, fecha y texto (elegido: sirve para cualquier día y chat).
- [x] ➕ Traer mensaje viejo o de otro chat (botón bajo la lista y en el menú junto al reloj)
- [x] Si no se sabe la fecha, no se inventa

## Pendientes / ideas
- [ ] Elegir qué chats avisan y silenciar los demás
- [ ] Aviso distinto para palabras urgentes
- [ ] Pendiente / Hecho y "Recordarme luego"
- [ ] Vincular a un cliente (Excel de facturación), sin congelar el programa
- [ ] Abrir la nota en Word e imprimirla sola en 4x4 (lo tenía el programa anterior)
- [ ] Importar lo guardado antes en WhatsApp_Guardado
- [ ] Antes de vender: PyMuPDF tiene licencia AGPL; comprar licencia o cambiarla por pypdf + pypdfium2
