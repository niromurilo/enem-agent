"""Testes para o schema de questoes do enem-agent."""

from src.schema import (
    Questao,
    dicionario_para_questao,
    questao_para_dicionario,
    validar_questao,
)


def test_questao_valida_nao_retorna_erros():
    """Uma questao completa nao deve gerar erros de validacao."""
    questao = Questao(
        id_questao="QUEST-001",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="gerada",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="B",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=False,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    erros = validar_questao(questao)
    assert erros == []


def test_questao_sem_id_retorna_erro():
    """Questao sem id_questao deve retornar erro."""
    questao = Questao(
        id_questao="",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="gerada",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="B",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=False,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    erros = validar_questao(questao)
    assert any("id_questao" in erro for erro in erros)


def test_questao_sem_gabarito_valido_retorna_erro():
    """Questao com gabarito invalido deve retornar erro."""
    questao = Questao(
        id_questao="QUEST-001",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="gerada",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="Z",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=False,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    erros = validar_questao(questao)
    assert any("gabarito" in erro for erro in erros)


def test_questao_com_fonte_invalida_retorna_erro():
    """Questao com fonte invalida deve retornar erro."""
    questao = Questao(
        id_questao="QUEST-001",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="desconhecida",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="B",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=False,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    erros = validar_questao(questao)
    assert any("fonte" in erro for erro in erros)


def test_questao_com_tem_imagem_true_sem_imagens_retorna_erro():
    """Questao com tem_imagem=True mas imagens vazia deve retornar erro."""
    questao = Questao(
        id_questao="QUEST-001",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="gerada",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="B",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=True,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    erros = validar_questao(questao)
    assert any("imagens" in erro for erro in erros)


def test_conversao_questao_para_dicionario_e_volta():
    """Uma questao deve poder ser convertida para dicionario e volta sem perda."""
    questao_original = Questao(
        id_questao="QUEST-001",
        ano=2023,
        caderno="azul",
        numero=5,
        area="Matematica",
        assunto="Porcentagem",
        dificuldade="facil",
        habilidade="HU02MA01",
        nivel="facil",
        parametro_b=0.5,
        fonte="gerada",
        enunciado="Qual e 2 + 2?",
        alternativa_a="3",
        alternativa_b="4",
        alternativa_c="5",
        alternativa_d="6",
        alternativa_e="7",
        gabarito="B",
        explicacao="2 + 2 e igual a 4.",
        tem_imagem=False,
        imagens=[],
        origem="gerada",
        verificada="sim",
    )
    dicionario = questao_para_dicionario(questao_original)
    questao_reconstruida = dicionario_para_questao(dicionario)

    assert questao_reconstruida.id_questao == questao_original.id_questao
    assert questao_reconstruida.ano == questao_original.ano
    assert questao_reconstruida.caderno == questao_original.caderno
    assert questao_reconstruida.numero == questao_original.numero
    assert questao_reconstruida.area == questao_original.area
    assert questao_reconstruida.assunto == questao_original.assunto
    assert questao_reconstruida.dificuldade == questao_original.dificuldade
    assert questao_reconstruida.habilidade == questao_original.habilidade
    assert questao_reconstruida.nivel == questao_original.nivel
    assert questao_reconstruida.parametro_b == questao_original.parametro_b
    assert questao_reconstruida.fonte == questao_original.fonte
    assert questao_reconstruida.gabarito == questao_original.gabarito
    assert questao_reconstruida.verificada == questao_original.verificada
    assert questao_reconstruida.origem == questao_original.origem
    assert questao_reconstruida.explicacao == questao_original.explicacao
    assert questao_reconstruida.tem_imagem == questao_original.tem_imagem
    assert questao_reconstruida.imagens == questao_original.imagens
