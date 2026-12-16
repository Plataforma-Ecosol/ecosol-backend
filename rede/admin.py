"""Área administrativa (Django Admin) — o back-office da equipe do Centro Público.

Esta é a Interface 2 do MVP (PRD Técnico 5.2): substitui a planilha de cadastro
por um formulário estruturado. É também o cofre do projeto — reúne todos os
dados pessoais e sensíveis —, então o desenho segue dois cuidados constantes:

* **Ergonomia**: campos organizados em blocos legíveis (`fieldsets`), na mesma
  ordem dos blocos comentados nos models.
* **Privacidade**: cada contato aparece colado à sua flag de consentimento, e
  nenhum atributo sensível de Pessoa entra em listagem ou filtro.

Tudo em português (requisito de Tecnologia Social). O Admin não altera o
esquema: registrar um model aqui nunca gera migration.
"""
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, URLField
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from rede.models import (
    Categoria,
    Coletivo,
    ColetivoSlugAnterior,
    Evento,
    ImagemEvento,
    Pessoa,
    PontoDeInteresse,
    SecaoSaibaMais,
    Usuario,
)

# --- Identidade da área administrativa -------------------------------------
# Título da aba, nome e logo no topo do menu vêm de `UNFOLD` no settings.py. Só
# o título da página inicial fica aqui: o Unfold não tem chave própria para ele.
admin.site.index_title = "Administração"


# --- Campos de URL -----------------------------------------------------------
class UrlComHttpsMixin:
    """Endereço digitado sem esquema vira https, como no Django 6.0.

    No Django 5.2, o campo de URL de um formulário sem `assume_scheme` assume
    http e avisa (RemovedInDjango60Warning) a cada formulário aberto: o
    "coletivo.org.br" digitado no Admin era salvo como "http://coletivo.org.br".
    A configuração de transição (FORMS_URLFIELD_ASSUME_HTTPS) também está
    depreciada, então o esquema vai direto no campo. Os widgets do Unfold não
    mudam: este método só acrescenta o argumento antes do resto da cadeia.
    """

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, URLField):
            kwargs.setdefault("assume_scheme", "https")
        return super().formfield_for_dbfield(db_field, request, **kwargs)


# --- Usuários (equipe do Centro Público) -----------------------------------
@admin.register(Usuario)
class UsuarioAdmin(UserAdmin, ModelAdmin):
    """Contas com acesso ao back-office.

    Herda de `UserAdmin` — e não só de `ModelAdmin` — de propósito: é o que
    preserva o formulário de senha com hash, os fieldsets de permissão e o
    "adicionar usuário" em duas etapas. Registrar um usuário customizado com um
    ModelAdmin comum gravaria a senha como texto puro. O `UserAdmin` vem
    primeiro; o `ModelAdmin` do Unfold entra como segunda base só pelo visual,
    junto com os formulários estilizados abaixo.

    Não há autocadastro: as contas são criadas aqui, pela própria equipe
    (PRD Técnico 3 — papel único de Administrador no MVP).
    """

    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm


# O Django registra o Group sozinho, com a classe dele. Registrar de novo com
# o Unfold é o que dá a esta tela o mesmo visual das outras.
admin.site.unregister(Group)


@admin.register(Group)
class GrupoAdmin(BaseGroupAdmin, ModelAdmin):
    """Grupos de permissão. Sem uso no MVP (papel único), mas a tela existe."""


# --- Categorias / segmentos -------------------------------------------------
@admin.register(Categoria)
class CategoriaAdmin(ModelAdmin):
    """Segmentos que classificam os coletivos (artesanato, alimentação…)."""

    list_display = ("nome", "slug", "num_coletivos")
    search_fields = ("nome",)
    prepopulated_fields = {"slug": ("nome",)}

    def get_queryset(self, request):
        """Conta os coletivos de cada categoria em uma única consulta.

        Sem o `annotate`, a coluna `num_coletivos` dispararia um `COUNT` por
        linha da listagem (N+1) e a tela ficaria lenta conforme o cadastro
        cresce.
        """
        return super().get_queryset(request).annotate(_num_coletivos=Count("coletivos"))

    @admin.display(description="coletivos", ordering="_num_coletivos")
    def num_coletivos(self, obj):
        """Quantos coletivos estão classificados nesta categoria."""
        return obj._num_coletivos


# --- Inlines do Coletivo (somente leitura) ----------------------------------
class PessoaInline(TabularInline):
    """Quem compõe o coletivo — apenas para consulta.

    Pessoa tem ~25 campos, vários sensíveis. Editá-la aqui dentro geraria um
    formulário gigante e espalharia dado sensível pela tela institucional do
    coletivo. Este inline só responde "quem faz parte?" e leva ao registro
    completo, que é editado em PessoaAdmin.
    """

    model = Pessoa
    extra = 0
    can_delete = False
    fields = ("nome", "nome_social", "municipio", "abrir")
    readonly_fields = fields
    verbose_name_plural = "pessoas do coletivo (somente leitura — edite na tela de Pessoa)"

    def has_add_permission(self, request, obj=None):
        """Pessoa se cadastra na tela própria, nunca por dentro do Coletivo."""
        return False

    @admin.display(description="registro completo")
    def abrir(self, obj):
        """Link para a tela de edição da pessoa."""
        if not obj.pk:
            return "—"
        url = reverse("admin:rede_pessoa_change", args=[obj.pk])
        return format_html('<a href="{}">abrir ficha</a>', url)


class ColetivoSlugAnteriorInline(TabularInline):
    """Endereços antigos que ainda redirecionam para este coletivo.

    O histórico é gerado pelo `save()` do model quando alguém edita o slug; o
    Admin apenas o exibe, para o administrador entender por que um endereço
    antigo continua funcionando. Não se cria nem se apaga slug antigo à mão —
    isso quebraria links já publicados.
    """

    model = ColetivoSlugAnterior
    extra = 0
    can_delete = False
    fields = ("slug", "criado_em")
    readonly_fields = fields
    verbose_name_plural = "endereços anteriores (gerados automaticamente ao trocar o slug)"

    def has_add_permission(self, request, obj=None):
        return False


# --- Coletivos --------------------------------------------------------------
@admin.register(Coletivo)
class ColetivoAdmin(UrlComHttpsMixin, ModelAdmin):
    """Cadastro dos coletivos — o nó central da rede.

    É aqui que se operam as chaves de visibilidade pública. O serializer
    público apenas obedece: `ativo` decide se o coletivo existe para o público,
    e cada `exibir_*_publicamente` decide se aquele contato sai. Por isso cada
    contato aparece imediatamente acima da sua flag de consentimento, no mesmo
    bloco — nunca um longe do outro.
    """

    list_display = ("nome", "bairro", "situacao", "ativo", "num_pessoas")
    # `ativo` editável direto na listagem: tirar ou pôr um coletivo no ar é a
    # operação mais frequente da equipe e não deve exigir abrir o registro.
    list_editable = ("ativo",)
    list_filter = ("ativo", "situacao", "categorias")
    # Também é o que habilita o autocomplete de coletivo em Pessoa e Ponto.
    search_fields = ("nome", "descricao", "bairro", "cnpj")
    prepopulated_fields = {"slug": ("nome",)}
    filter_horizontal = ("categorias",)
    readonly_fields = ("previa_da_foto", "criado_em", "atualizado_em")
    inlines = [PessoaInline, ColetivoSlugAnteriorInline]

    fieldsets = (
        (
            "Identificação pública",
            {
                "fields": ("nome", "slug", "descricao", "bairro", "site"),
                "description": (
                    "Editar o slug troca o endereço público do coletivo. O endereço "
                    "antigo continua funcionando: ele é registrado automaticamente e "
                    "passa a redirecionar para o novo."
                ),
            },
        ),
        (
            "Foto",
            {
                "fields": ("foto", "previa_da_foto", "foto_descricao"),
                "description": (
                    "Aparece no cartão do coletivo, no site. Só envie com autorização "
                    "de uso de imagem das pessoas que aparecem na foto. Prefira foto "
                    "na horizontal: o cartão corta as bordas para caber. Na descrição, "
                    "diga o que a foto mostra (por exemplo, \"Integrantes do coletivo "
                    "na barraca da feira\"). Ela é lida por quem usa leitor de tela."
                ),
            },
        ),
        (
            "Contatos (visibilidade por consentimento)",
            {
                "fields": (
                    "telefone",
                    "exibir_telefone_publicamente",
                    "email",
                    "exibir_email_publicamente",
                    "instagram",
                    "exibir_instagram_publicamente",
                ),
                "description": (
                    "Cada contato só aparece na interface pública se a caixa logo "
                    "abaixo dele estiver marcada. Sem consentimento registrado, "
                    "deixe desmarcada."
                ),
            },
        ),
        (
            "Dados cadastrais (uso administrativo — nunca públicos)",
            {
                "fields": (
                    "cnpj",
                    "data_inicio",
                    "responsavel_grupo",
                    "motivo_criacao",
                    "renda_obtida",
                    "historico_editais",
                ),
            },
        ),
        (
            "Endereço completo (nunca público)",
            {
                "fields": ("logradouro", "numero", "complemento", "cep"),
                "description": (
                    "Nenhum destes campos sai na interface pública — lá o único dado "
                    "geográfico é o bairro."
                ),
            },
        ),
        (
            "Controle e classificação",
            {
                "fields": ("ativo", "situacao", "categorias"),
                "description": (
                    "`ativo` e `situação` são independentes: um coletivo pode estar "
                    "'em transição' e continuar visível, ou 'regular' e fora do ar."
                ),
            },
        ),
        (
            "Metadados",
            {
                "fields": (
                    "nome_entrevistador",
                    "observacoes",
                    "criado_em",
                    "atualizado_em",
                ),
            },
        ),
    )

    def get_queryset(self, request):
        """Conta as pessoas de cada coletivo em uma única consulta.

        `distinct=True` é obrigatório aqui: filtrar a listagem por categoria
        (M2M) faz o SQL duplicar linhas, e sem ele a contagem de pessoas sairia
        multiplicada pelo número de categorias do coletivo.
        """
        return (
            super()
            .get_queryset(request)
            .annotate(_num_pessoas=Count("pessoas", distinct=True))
        )

    @admin.display(description="prévia")
    def previa_da_foto(self, obj):
        """Miniatura da foto já salva — mesma ideia do `previa` da galeria."""
        if not obj.pk or not obj.foto:
            return "—"
        return format_html('<img src="{}" style="height: 120px;" />', obj.foto.url)

    @admin.display(description="pessoas", ordering="_num_pessoas")
    def num_pessoas(self, obj):
        """Quantas pessoas compõem este coletivo."""
        return obj._num_pessoas


# --- Pessoas ----------------------------------------------------------------
@admin.register(Pessoa)
class PessoaAdmin(UrlComHttpsMixin, ModelAdmin):
    """Cadastro das pessoas que compõem os coletivos.

    Nenhum dado de Pessoa é exposto na interface pública, em nenhuma hipótese.
    Ainda assim a minimização vale aqui dentro: os atributos do bloco
    socioeconômico e de identidade NÃO entram em `list_display` nem em
    `list_filter`. Filtrar a lista de pessoas por cor/raça ou orientação sexual
    transformaria o back-office numa ferramenta de segmentação por atributo
    protegido — exatamente o que a LGPD e o propósito do projeto rejeitam.
    """

    list_display = ("__str__", "coletivo", "municipio")
    list_filter = ("coletivo", "estado")
    # Localizam o registro; nenhum atributo sensível é pesquisável.
    search_fields = ("nome", "nome_social", "cpf")
    # Não materializa todos os coletivos num <select> ao abrir o formulário.
    autocomplete_fields = ("coletivo",)
    # A coluna `coletivo` atravessa FK — sem isto seria uma consulta por linha.
    list_select_related = ("coletivo",)
    readonly_fields = ("criado_em", "atualizado_em")

    fieldsets = (
        ("Vínculo", {"fields": ("coletivo",)}),
        (
            "Identificação",
            {
                "fields": (
                    "nome",
                    "nome_social",
                    "data_nascimento",
                    "cpf",
                    "rg",
                    "rne_crnm",
                    "naturalidade",
                    "estado_civil",
                ),
            },
        ),
        (
            "Contato",
            {"fields": ("email", "instagram", "facebook", "site", "telefone")},
        ),
        (
            "Endereço",
            {"fields": ("cep", "logradouro", "bairro", "municipio", "estado")},
        ),
        ("Escolaridade", {"fields": ("escolaridade",)}),
        ("Empreendimento individual", {"fields": ("empreendimento_individual",)}),
        (
            "Bloco socioeconômico e de identidade — DADOS SENSÍVEIS (LGPD)",
            {
                "classes": ("collapse",),
                "description": (
                    "DADOS SENSÍVEIS. Preencha somente com informação declarada pela "
                    "própria pessoa e com finalidade definida. Estes campos existem "
                    "apenas no back-office: nunca aparecem na interface pública, nem "
                    "nas colunas ou filtros desta listagem."
                ),
                "fields": (
                    "cor_raca",
                    "sexo",
                    "identidade_genero",
                    "orientacao_sexual",
                    "pessoa_com_deficiencia",
                    "qual_deficiencia",
                    "renda_familiar",
                    "rede_protecao_social",
                    "participacao_programas_sociais",
                ),
            },
        ),
        ("Metadados", {"fields": ("criado_em", "atualizado_em")}),
    )


# --- Eventos ----------------------------------------------------------------
class ImagemEventoInline(TabularInline):
    """Galeria de divulgação do evento.

    São imagens públicas (cartaz, foto de divulgação) — não dado pessoal. A
    miniatura evita o erro clássico de subir a imagem errada e só descobrir
    depois de publicada.
    """

    model = ImagemEvento
    extra = 1
    fields = ("imagem", "previa", "legenda", "ordem")
    readonly_fields = ("previa",)

    @admin.display(description="prévia")
    def previa(self, obj):
        """Miniatura da imagem já salva (vazio enquanto não há upload)."""
        if not obj.pk or not obj.imagem:
            return "—"
        return format_html('<img src="{}" style="height: 60px;" />', obj.imagem.url)


@admin.register(Evento)
class EventoAdmin(UrlComHttpsMixin, ModelAdmin):
    """Agenda pública da Economia Solidária (feiras, encontros, formações)."""

    list_display = ("titulo", "data_inicio", "data_fim", "ativo")
    list_filter = ("ativo",)
    date_hierarchy = "data_inicio"
    search_fields = ("titulo", "descricao", "local", "bairro")
    prepopulated_fields = {"slug": ("titulo",)}
    readonly_fields = ("criado_em", "atualizado_em")
    inlines = [ImagemEventoInline]

    fieldsets = (
        ("Identificação", {"fields": ("titulo", "slug", "descricao")}),
        ("Quando", {"fields": ("data_inicio", "data_fim")}),
        ("Onde", {"fields": ("local", "bairro")}),
        ("Divulgação", {"fields": ("link",)}),
        ("Controle", {"fields": ("ativo",)}),
        ("Metadados", {"fields": ("criado_em", "atualizado_em")}),
    )


# --- Pontos de interesse ----------------------------------------------------
@admin.register(PontoDeInteresse)
class PontoDeInteresseAdmin(ModelAdmin):
    """O que aparece no mapa público.

    Única entidade georreferenciada publicamente — latitude/longitude vivem só
    aqui, nunca no Coletivo. Aqui o endereço PODE ser público, porque é ponto de
    referência da Economia Solidária, não a sede de um coletivo.
    """

    list_display = ("nome", "tipo", "coletivo", "ativo")
    list_filter = ("tipo", "ativo")
    search_fields = ("nome", "endereco")
    autocomplete_fields = ("coletivo",)
    list_select_related = ("coletivo",)
    readonly_fields = ("criado_em", "atualizado_em")

    fieldsets = (
        ("Identificação", {"fields": ("nome", "tipo", "descricao")}),
        (
            "Localização",
            {
                "fields": ("latitude", "longitude", "endereco"),
                "description": (
                    "Coordenadas em graus decimais (ex.: -22.883000, -43.103000). "
                    "Podem ser copiadas do OpenStreetMap ou de outro mapa."
                ),
            },
        ),
        ("Imagem", {"fields": ("imagem_capa",)}),
        (
            "Vínculo",
            {
                "fields": ("coletivo",),
                "description": (
                    "Opcional — preencha apenas quando o ponto for a sede física de "
                    "um coletivo já cadastrado."
                ),
            },
        ),
        ("Controle", {"fields": ("ativo",)}),
        ("Metadados", {"fields": ("criado_em", "atualizado_em")}),
    )


# --- Saiba mais -------------------------------------------------------------
@admin.register(SecaoSaibaMais)
class SecaoSaibaMaisAdmin(ModelAdmin):
    """Conteúdo da página "Saiba mais", por subgrupo.

    A equipe reordena arrastando as linhas (`ordering_field` do Unfold). Ao
    soltar, o Unfold renumera a `ordem` de todas as linhas visíveis, na ordem em
    que estão. A lista sai por subgrupo e depois por `ordem`, então a sequência
    dentro de cada subgrupo se mantém. Por isso a lista não pode ser reordenada
    pelo cabeçalho (`sortable_by`) nem paginada (`list_per_page`): nos dois
    casos a renumeração embaralharia as seções, sem erro nenhum.
    """

    list_display = ("titulo", "subgrupo", "publicado", "atualizado_em")
    # Publicar e despublicar sem abrir a seção, como o `ativo` do coletivo.
    list_editable = ("publicado",)
    list_filter = ("subgrupo", "publicado")
    search_fields = ("titulo", "texto")
    prepopulated_fields = {"slug": ("titulo",)}
    readonly_fields = ("previa_da_imagem", "criado_em", "atualizado_em")
    ordering_field = "ordem"
    hide_ordering_field = True
    sortable_by = ()
    list_per_page = 100

    fieldsets = (
        (
            "Conteúdo",
            {
                "fields": ("subgrupo", "titulo", "slug", "texto"),
                "description": (
                    "Texto simples: deixe uma linha em branco entre os parágrafos. "
                    "Use só canais institucionais da Casa: nada de celular, e-mail "
                    "pessoal ou nome de alguém da equipe. Evite trocar o slug de uma "
                    "seção já publicada."
                ),
            },
        ),
        (
            "Imagem",
            {
                "fields": ("imagem", "previa_da_imagem", "imagem_descricao"),
                "description": (
                    "Opcional. Só envie com autorização de uso de imagem das pessoas "
                    "que aparecem nela. Na descrição, diga o que a imagem mostra: ela "
                    "é lida por quem usa leitor de tela."
                ),
            },
        ),
        (
            "Publicação",
            {
                "fields": ("publicado", "ordem"),
                "description": (
                    "Seção nova começa despublicada. Marque \"publicado\" quando o "
                    "texto estiver revisado. A ordem também pode ser ajustada "
                    "arrastando as linhas na lista."
                ),
            },
        ),
        ("Registro", {"fields": ("criado_em", "atualizado_em")}),
    )

    @admin.display(description="prévia")
    def previa_da_imagem(self, obj):
        """Miniatura da imagem já salva — a mesma do `previa_da_foto` do coletivo."""
        if not obj.pk or not obj.imagem:
            return "—"
        return format_html('<img src="{}" style="height: 120px;" />', obj.imagem.url)
