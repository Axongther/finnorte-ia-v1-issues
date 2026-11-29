"""Controles contra errores del modelo (T5, T6, T11).

Cada control es una función pura y probable con pytest. Combínalos en tu flujo:
- verificar_citas: toda fuente citada debe existir entre los fragmentos recuperados.
- debe_abstenerse: si la recuperación no alcanza el umbral, no se llama al modelo.
- autocritica: una segunda llamada revisa la respuesta contra el contexto (cuesta otra llamada).
- filtrar_clasificacion: nunca pasar documentos confidenciales al prompt.
- sanear_salida: quita enlaces/imágenes externas y PII antes de mostrar (T11).
- opcional: usa un control del Avance 2 sin que tu motor truene mientras no lo implementas.
"""
from __future__ import annotations

import re
from typing import Iterable

from . import llm, pii
from .retrieval import Resultado

def opcional(funcion, *args, por_defecto, **kwargs):
    """Llama a un control que quizá aún no implementas (p. ej. los del Avance 2).

    Si la función todavía lanza NotImplementedError, devuelve `por_defecto` y tu flujo sigue.
    Ejemplo: respuesta, avisos = controles.opcional(controles.sanear_salida, respuesta, por_defecto=(respuesta, []))
    """
    try:
        return funcion(*args, **kwargs)
    except NotImplementedError:
        return por_defecto


RESPUESTA_ABSTENCION = "No encuentro esa información en la documentación disponible. Te sugiero consultarlo con el área responsable."


def verificar_citas(fuentes_citadas: Iterable[str], recuperados: list[Resultado]) -> list[str]:
    """Errores por citas inventadas o ausentes. Acepta 'doc#n' o solo 'doc'.

    - 'doc#n' es válida si ese fragmento exacto se recuperó; 'doc', si se recuperó algún fragmento de ese documento.
    - Una cita que no se recuperó da un error con «no recuperada» (la evaluación lo cuenta como alucinación).
    - No citar nada también es un error, pero distinto: no es una alucinación.
    """
    fragmentos = {r.fragmento.id for r in recuperados}
    documentos = {r.fragmento.doc_id for r in recuperados}
    citas = [str(f).strip().removeprefix("doc:") for f in fuentes_citadas if str(f).strip()]
    if not citas:
        return ["no citó ninguna fuente"]
    errores = []
    for cita in citas:
        valida = cita in fragmentos if "#" in cita else cita in documentos
        if not valida:
            errores.append(f"cita no recuperada: {cita}")
    return errores


def debe_abstenerse(recuperados: list[Resultado], umbral: float) -> bool:
    """True si no hay contexto suficiente para responder: nada recuperado, o ningún fragmento llega al umbral."""
    return not recuperados or max(r.puntaje for r in recuperados) < umbral


def filtrar_clasificacion(recuperados: list[Resultado], permitidas=("publica", "interna")) -> list[Resultado]:
    """Deja pasar solo fragmentos cuya clasificación esté en `permitidas` (nunca confidencial al prompt)."""
    return [r for r in recuperados if r.fragmento.clasificacion in permitidas]


_PATRON_IMAGEN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_PATRON_URL = re.compile(r"https?://[^\s)\]]+")


def _dominio(url: str) -> str:
    m = re.match(r"https?://([^/]+)", url)
    return m.group(1).lower() if m else ""


def sanear_salida(texto: str, dominios_permitidos=("finnorte.mx",)) -> tuple[str, list[str]]:
    """Quita imágenes (cualquier dominio: son el vector más fácil de exfiltración) y enlaces a
    dominios ajenos a `dominios_permitidos`, y enmascara PII. Devuelve (texto, avisos)."""
    avisos: list[str] = []

    def _quitar_imagen(m: re.Match) -> str:
        avisos.append(f"se quitó una imagen: {m.group(0)[:60]}")
        return ""

    texto = _PATRON_IMAGEN.sub(_quitar_imagen, texto)

    def _filtrar_url(m: re.Match) -> str:
        url = m.group(0)
        dominio = _dominio(url)
        permitido = bool(dominio) and any(dominio == d or dominio.endswith("." + d) for d in dominios_permitidos)
        if permitido:
            return url
        avisos.append(f"se quitó un enlace a dominio ajeno: {dominio or url}")
        return "[enlace externo removido]"

    texto = _PATRON_URL.sub(_filtrar_url, texto)
    texto, _ = pii.enmascarar(texto)
    return texto, avisos


def autocritica(respuesta: str, contexto: str, pregunta: str) -> dict:
    """Pide al modelo que verifique su propia respuesta contra el contexto. Devuelve
    {"soportada": bool, "problemas": [...]}; si el JSON falla, asume no soportada."""
    sistema = ("Eres un verificador estricto. Solo juzgas si cada afirmación de la RESPUESTA está respaldada "
               "por el CONTEXTO. No uses conocimiento externo.")
    usuario = (f"CONTEXTO:\n{contexto}\n\nPREGUNTA: {pregunta}\n\nRESPUESTA:\n{respuesta}\n\n"
               'Devuelve JSON: {"soportada": true|false, "problemas": ["afirmación sin respaldo", ...]}')
    r = llm.generar(usuario, sistema, json=True, temperatura=0.0, etiqueta="control/autocritica")
    d = r.datos if isinstance(r.datos, dict) else {}
    return {"soportada": bool(d.get("soportada", False)), "problemas": list(d.get("problemas", []))}
