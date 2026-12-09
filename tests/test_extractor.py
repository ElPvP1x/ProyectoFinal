"""Pruebas del extractor de Bronce con respuestas simuladas: no se hace ninguna petición real."""
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import extractor  # noqa: E402


class Respuesta:
    def __init__(self, cuerpo, estado=200):
        self.content = json.dumps(cuerpo).encode()
        self.status_code = estado

    def json(self):
        return json.loads(self.content)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


FUENTE = {"id": "banxico_sie", "token_env": "TOKEN_PRUEBA", "url_base": "https://ejemplo.invalid", "desde": "2020-01-01",
          "series": [{"id": "SF1", "nombre": "serie_a"}, {"id": "SF2", "nombre": "serie_b"}]}


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(extractor, "RAIZ", tmp_path)
    monkeypatch.setattr(extractor, "PAUSA", 0)
    (tmp_path / "datos" / "bronce").mkdir(parents=True)
    return tmp_path


def test_guarda_crudo_con_hash_en_manifiesto(entorno):
    ruta = extractor.guardar("banxico_sie", "serie_a", b'{"x": 1}')
    assert ruta.read_bytes() == b'{"x": 1}'
    linea = (entorno / "datos" / "bronce" / "manifiesto.csv").read_text().strip().split(",")
    assert linea[1:4] == ["banxico_sie", "serie_a", ruta.name] and len(linea[-1]) == 64


def test_banxico_cuenta_fallos_y_sigue(entorno, monkeypatch):
    monkeypatch.setenv("TOKEN_PRUEBA", "secreto")
    respuestas = iter([Respuesta({"bmx": {"series": [{"datos": [{"fecha": "02/01/2020", "dato": "18.9"}]}]}}),
                       Respuesta({"bmx": {"series": [{"datos": []}]}})])     # la segunda serie viene vacía
    monkeypatch.setattr(extractor.requests, "get", lambda *a, **k: next(respuestas))
    assert extractor.banxico(FUENTE) == 1
    assert len(list((entorno / "datos" / "bronce" / "banxico_sie").rglob("*.json"))) == 1


def test_banxico_sin_token_se_detiene(entorno, monkeypatch):
    monkeypatch.delenv("TOKEN_PRUEBA", raising=False)
    with pytest.raises(SystemExit):
        extractor.banxico(FUENTE)


def test_inegi_sin_token_se_omite(entorno, monkeypatch):
    monkeypatch.delenv("TOKEN_PRUEBA", raising=False)
    assert extractor.inegi({**FUENTE, "id": "inegi_bie", "area": "0700"}) == 0


def test_inegi_no_imprime_el_token(entorno, monkeypatch, capsys):
    monkeypatch.setenv("TOKEN_PRUEBA", "secreto-que-no-debe-salir")
    monkeypatch.setattr(extractor.requests, "get", lambda *a, **k: Respuesta({}, estado=500))
    assert extractor.inegi({**FUENTE, "id": "inegi_bie", "area": "0700"}) == 2
    salida = capsys.readouterr()
    assert "secreto-que-no-debe-salir" not in salida.out + salida.err
