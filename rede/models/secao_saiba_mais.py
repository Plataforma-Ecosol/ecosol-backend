"""Resto do antigo model `SecaoSaibaMais`. NÃO APAGUE ESTE ARQUIVO.

O "Saiba mais" deixou de ser editável pelo Admin: os textos ficam no código
do frontend, por decisão da equipe (PRD "Saiba mais: subgrupos estáticos",
no `ecosol-frontend`). O model saiu na migration `0008`.

A função abaixo fica porque a migration `0006_secaosaibamais` a importa no
`upload_to` do campo `imagem`. Sem ela, o `migrate` quebra já na `0006` em
qualquer banco novo (CI, Docker local, um ambiente recriado). A documentação
do Django manda manter a função enquanto houver migration que a cite.
"""
import uuid
from pathlib import Path


def caminho_da_imagem(instancia, nome_original):
    """Nome único no bucket: `saiba-mais/<uuid>.<ext>`.

    Só a migration `0006` usa. Não há mais model que grave nesta pasta.
    """
    extensao = Path(nome_original).suffix.lower()
    return f"saiba-mais/{uuid.uuid4().hex}{extensao}"
