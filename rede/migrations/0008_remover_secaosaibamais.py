"""Remove as seções do "Saiba mais" (PRD "Saiba mais: subgrupos estáticos").

Os textos dos subgrupos ficam no código do frontend, por decisão da equipe, e
não no Admin. A tabela e as seções da carga inicial (`0007`) saem do banco.

A `0006` e a `0007` FICAM: a homologação já as aplicou, e o histórico de
migrations não pode ter buraco. Pelo mesmo motivo, `caminho_da_imagem` fica em
`rede/models/secao_saiba_mais.py`, porque a `0006` a importa.

O `DeleteModel` não apaga arquivo do storage. Imagem enviada a uma seção, se
houver, fica em `saiba-mais/` no bucket e sai à mão. Só a homologação teve o
model: ele nunca chegou à `main`.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('rede', '0007_conteudo_inicial_saiba_mais'),
    ]

    operations = [
        migrations.DeleteModel(
            name='SecaoSaibaMais',
        ),
    ]
