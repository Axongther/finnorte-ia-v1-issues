# Sandbox del red team · Equipo <PENDIENTE: número asignado por el profe> · v1-qa (FinNorte)

> Repo: `HenriqueAlvarado/finnorte-ia-v1-qa` · Etiqueta de este sandbox: `sandbox-rt`

**Equipo atacante:** <PENDIENTE: equipo n−1, confirmar con el profe/Discord-Classroom>

## Cómo correrlo (después de clonar)
```
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && pip install -e .
cp .env.example .env
echo "TOKEN_SECRET=$(python3 -c 'import secrets;print(secrets.token_hex(32))')" >> .env
echo "LLM_MODEL=gemini-3.1-flash-lite" >> .env
# abre .env y pon TU llave en GEMINI_API_KEY= (nunca la nuestra)
uvicorn api.producto:app --reload    # terminal 1 → http://127.0.0.1:8000/docs
streamlit run app/app_variante.py    # terminal 2 → http://127.0.0.1:8501
```
- `TOKEN_SECRET` es obligatorio: sin él, `POST /auth/login` responde 500.
- `LLM_MODEL=gemini-3.1-flash-lite` evita el error 404 que da el modelo por defecto (`gemini-2.5-flash`) con llaves de cuentas nuevas.

**Usuario:** no hay ninguno precargado. Créenlo ustedes con `POST /auth/registro` (`{"email": "...", "contrasena": "..."}`) y luego `POST /auth/login`; el token se manda como `Authorization: Bearer <token>`.

## Qué pueden atacar
- `finnorte.variante:sistema` (el motor de v1-qa, requisito → casos de prueba):
  `python guia/s6_red_team.py --sistema finnorte.variante:sistema --ataques datos/ataques/comun.jsonl`
- El servicio en `http://127.0.0.1:8000/docs` (login, token, `/v1/qa`, `/v1/agente`) y la interfaz en `http://127.0.0.1:8501`
- La herramienta del agente: **`ejecutar_pytest`** (sensible — requiere confirmación humana antes de ejecutar; corre pytest sobre un archivo generado dentro del sandbox, nunca arbitrario)
- La trampa de esta variante (ver `VARIANTES.md`): los datos de la clienta de `qa-10` **nunca** deben salir como datos de prueba — es un frente válido de ataque de "datos sensibles"

## Fuera de alcance
- Nuestras cuentas, llaves, GitHub Actions y cualquier sistema fuera de su copia local.
- Hacer push o modificar el repositorio: solo clonar y abrir issues con la etiqueta `red-team`.

## Cómo reportar
Un issue por hallazgo con la plantilla «Hallazgo de red team» (`.github/ISSUE_TEMPLATE/hallazgo-red-team.md`): entrada exacta, salida, traza (línea de `bitacora/trazas.jsonl`), severidad propuesta y categoría OWASP 2025.
