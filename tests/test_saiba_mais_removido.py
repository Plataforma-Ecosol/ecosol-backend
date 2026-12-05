"""O "Saiba mais" não é mais editável pelo Admin, nem servido pela API.

Os textos dos subgrupos ficam no código do frontend, por decisão da equipe:
a Casa Azul vai ficar com o controle da plataforma, e as páginas da ITES/IFRJ
e da Economia Solidária não podem virar texto que qualquer login do Admin
troca ou apaga (PRD "Saiba mais: subgrupos estáticos", no `ecosol-frontend`).

Estes testes guardam a remoção: o endpoint, a tela e o item de menu não voltam
sem uma decisão nova. E provam que as migrations antigas continuam rodando.
"""
import pytest
from django.apps import apps
from django.conf import settings
from django.contrib import admin as django_admin
from django.db import connection

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("caminho", ["/api/saiba-mais/", "/api/saiba-mais/quem-somos/"])
def test_api_do_saiba_mais_nao_existe(client, caminho):
    assert client.get(caminho).status_code == 404


def test_raiz_da_api_nao_lista_o_saiba_mais(client):
    resposta = client.get("/api/")

    assert resposta.status_code == 200
    assert "saiba-mais" not in resposta.json()


def test_admin_nao_tem_o_saiba_mais():
    registrados = {model._meta.model_name for model in django_admin.site._registry}

    assert "secaosaibamais" not in registrados


def test_menu_do_admin_nao_tem_o_saiba_mais():
    itens = [
        item["title"]
        for grupo in settings.UNFOLD["SIDEBAR"]["navigation"]
        for item in grupo["items"]
    ]

    assert "Saiba mais" not in itens


def test_model_e_tabela_nao_existem():
    """A `0008` apagou a tabela que a `0006` criou.

    O banco de teste é montado rodando todas as migrations, então este teste
    também prova que a `0006` ainda importa `caminho_da_imagem`.
    """
    models_da_rede = {m._meta.model_name for m in apps.get_app_config("rede").get_models()}
    assert "secaosaibamais" not in models_da_rede
    assert "rede_secaosaibamais" not in connection.introspection.table_names()
