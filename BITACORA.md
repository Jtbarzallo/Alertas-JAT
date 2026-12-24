# BITÁCORA: Alertas JAT

> 📌 **Regla fija de Jorge (24 dic 2026), para todas las aplicaciones:** estar siempre a la vanguardia.
> En cada cambio: hacer lluvia de ideas, buscar mejoras en cualquier aspecto (no solo las que pide Jorge), avisarle y proponerle innovaciones. Lo propuesto se anota en la lista de mejoras y lo hecho, aquí.

## 15 dic 2026: v1.0.0
- Pedido de Jorge: revisar "Alertas WhatsApp" (whatsapp_alerta.py de JAT Express), checklist y mejoras; luego "pegar la nota en un PDF, factura". Aprobó hacerlo como programa propio. El programa anterior no se tocó.
- Python 3.12 + PySide6 + PyMuPDF. `motor.py` (avisos e historial), `pegar_nota.py` (PDF), `ventana.py`, `sistema.py`.
- Respaldo: %LOCALAPPDATA%\AlertasJAT + Documentos\Alertas JAT (respaldo_historial_<PC>.jsonl, Historial WhatsApp <PC>.csv, respaldo_ajustes.json). El nombre de la PC evita choques en OneDrive entre las dos computadoras.
- 78 pruebas duras. GitHub Actions: pruebas, .exe, prueba de arranque, imágenes y publicación.
- Publicado v1.0.0 en GitHub. En Windows: 78 pruebas bien, el .exe arranca, sigue abierto y solo queda una copia.
- Falta confirmar con el WhatsApp real de Jorge.

## 15 dic 2026: v1.1.0
- Nuevo botón "➕ Traer mensaje viejo o de otro chat": lee lo copiado de WhatsApp (uno o varios mensajes), separa nombre, fecha y texto, lo guarda en el historial y lo puede pegar en una factura.
- WhatsApp no da nombre ni fecha al copiar un solo mensaje: se piden, y la fecha puede quedar vacía.

## 15 dic 2026: v1.2.0
- Primera factura real con nota: salió en una hoja nueva porque no cabía por poco. Ahora va en la primera hoja, debajo de "NO SE ADMITE DEVOLUCIÓN", y la letra se achica lo necesario.
- La nota se mueve y se estira con el ratón; se guarda exactamente donde quedó. Avisa si tapa texto de la factura.
- El aviso de WhatsApp real funcionó.

## 15 dic 2026: v1.3.0
- La nota sale del tamaño de un post-it (7,6 x 7,6 cm), debajo de "NO SE ADMITE DEVOLUCIÓN". Si el mensaje es largo se ensancha para que la letra no baje de 8.

## 16 dic 2026: v1.4.0
- Jorge no encontraba el programa. Causas: el navegador lo abría desde una carpeta temporal y la X lo ocultaba junto al reloj. Ahora se copia a %LOCALAPPDATA%\Programs\AlertasJAT, crea los iconos y la X solo minimiza. Los mensajes guardados no cambian de lugar.

## 20 dic 2026 — 🔴 Ícono nuevo: sello de cera
- Ícono cambiado al sello de cera de JAT (dibujado por código, liviano): cera gruesa con relieve, brillo y burbujas; símbolo de la app en metal cromado. Colores por tipo: rojo = música, verde oscuro = estudio, azul = trabajo, negro = herramientas.
- Archivos: res/drawable/jat_sello_bg.xml, jat_sello_fg.xml, mipmap-anydpi-v26/jat_sello.xml y PNG por densidad (si es Android); .ico / favicon / sello.png según el programa. Los íconos viejos quedan sin usar.
