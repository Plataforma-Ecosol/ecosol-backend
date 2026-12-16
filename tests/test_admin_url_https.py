"""Campos de URL do Admin assumem https (dívida técnica do Django 6.0).

No Django 5.2, o campo de URL de um formulário sem `assume_scheme` assume http
e avisa com RemovedInDjango60Warning. O `pyproject.toml` faz esse aviso virar
erro na suíte inteira; aqui fica a prova do comportamento: o endereço digitado
sem esquema é salvo com https, e o que já vem com esquema fica como veio.

A varredura passa por todo model registrado no Admin. Um campo de URL novo, num
Admin sem o `UrlComHttpsMixin`, faz o teste falhar.
"""
import pytest
from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory

from rede.models import Coletivo, Evento, Pessoa

pytestmark = pytest.mark.django_db

#: Os campos de URL que hoje aparecem nos formulários do Admin.
CAMPOS_DE_URL = {(Coletivo, "site"), (Pessoa, "site"), (Evento, "link")}


@pytest.fixture
def requisicao():
    pedido = RequestFactory().get("/admin/")
    pedido.user = get_user_model().objects.create_superuser(
        username="coordenacao",
        email="coordenacao@exemplo.org",
        password="senha-de-teste-123",
    )
    return pedido


def _campos_de_url_do_admin(requisicao):
    """Todo campo de URL de formulário de todo model registrado no Admin."""
    for model, model_admin in admin.site._registry.items():
        formulario = model_admin.get_form(requisicao)
        for nome, campo in formulario.base_fields.items():
            if isinstance(campo, forms.URLField):
                yield model, nome, campo


def test_todo_campo_de_url_do_admin_assume_https(requisicao):
    encontrados = {
        (model, nome): campo.assume_scheme
        for model, nome, campo in _campos_de_url_do_admin(requisicao)
    }

    assert set(encontrados) == CAMPOS_DE_URL
    assert set(encontrados.values()) == {"https"}


@pytest.mark.parametrize(
    ("model", "campo"),
    sorted(CAMPOS_DE_URL, key=lambda par: (par[0].__name__, par[1])),
    ids=lambda valor: getattr(valor, "__name__", valor),
)
def test_endereco_sem_esquema_e_salvo_com_https(requisicao, model, campo):
    formulario = admin.site._registry[model].get_form(requisicao)

    assert formulario.base_fields[campo].clean("coletivo.org.br") == "https://coletivo.org.br"


def test_endereco_com_esquema_fica_como_veio(requisicao):
    formulario = admin.site._registry[Coletivo].get_form(requisicao)

    assert formulario.base_fields["site"].clean("http://coletivo.org.br") == "http://coletivo.org.br"
