import copy
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


def dias_ate(data_iso: str, data_referencia: dt.date) -> int:
    """Retorna quantos dias faltam de data_referencia até data_iso (AAAA-MM-DD)."""
    return (dt.date.fromisoformat(data_iso) - data_referencia).days


def _adicionar_meses(data_base: dt.date, meses: int) -> dt.date:
    """Soma meses a uma data preservando o último dia do mês quando necessário."""
    ano = data_base.year + (data_base.month - 1 + meses) // 12
    mes = (data_base.month - 1 + meses) % 12 + 1
    proximo_mes = dt.date(ano + (mes // 12), (mes % 12) + 1, 1)
    ultimo_dia = (proximo_mes - dt.timedelta(days=1)).day
    return dt.date(ano, mes, min(data_base.day, ultimo_dia))


def carregar_prazos(caminho_prazos: Path) -> Dict[str, Any]:
    """Lê os prazos e limites da política a partir de prazos_preparacao.json."""
    with open(caminho_prazos, "r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def _converter_valor_csv(valor_bruto: str) -> Any:
    """Converte strings do CSV para bool, int ou str limpa."""
    texto = valor_bruto.strip()
    if texto.lower() == "true":
        return True
    if texto.lower() == "false":
        return False
    if texto.isdigit():
        return int(texto)
    return texto


def aplicar_atualizacoes_csv(
    alunos: List[Dict[str, Any]], caminho_csv: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Aplica atualizações de aluno_id, campo, valor_novo sobre a lista de alunos."""
    if not caminho_csv.exists():
        return alunos, []

    indice_por_id = {str(a.get("aluno_id") or a.get("id")): a for a in alunos}
    alteracoes_aplicadas: List[Dict[str, Any]] = []

    with open(caminho_csv, "r", encoding="utf-8") as arquivo:
        leitor = csv.DictReader(arquivo)
        for linha in leitor:
            aluno_id = (linha.get("aluno_id") or "").strip()
            campo = (linha.get("campo") or "").strip()
            valor_bruto = linha.get("valor_novo") or ""

            if not aluno_id or not campo or aluno_id not in indice_por_id:
                continue

            aluno = indice_por_id[aluno_id]
            valor_novo = _converter_valor_csv(valor_bruto)
            valor_anterior = aluno.get(campo)
            aluno[campo] = valor_novo

            alteracoes_aplicadas.append(
                {
                    "aluno_id": aluno_id,
                    "campo": campo,
                    "valor_anterior": valor_anterior,
                    "valor_novo": valor_novo,
                }
            )

    return alunos, alteracoes_aplicadas


def avaliar_aluno(
    aluno: Dict[str, Any], regras: Dict[str, Any], data_ref: dt.date
) -> Dict[str, Any]:
    """Calcula pendências, prazos e status (critico, atencao ou pronto) em código."""
    prazos_emb = regras["prazos_em_dias_antes_do_embarque"]

    prazo_passaporte = int(prazos_emb["passaporte_ate_dias_antes"])
    prazo_visto = int(prazos_emb["visto_aprovado_ate_dias_antes"])
    prazo_seguro = int(prazos_emb["seguro_ate_dias_antes"])
    prazo_pagamento = int(prazos_emb["pagamento_quitado_ate_dias_antes"])
    prazo_video = int(prazos_emb["video_preparacao_ate_dias_antes"])

    meses_validade_passaporte = int(regras["passaporte_validade_minima_meses_apos_retorno"])
    limite_dias_atencao = int(regras["janela_de_atencao_dias"])
    limite_dias_embarque_critico = int(regras["embarque_proximo_dias"])
    limite_dias_sem_interacao = int(regras["sem_interacao_max_dias"])

    data_viagem_str = aluno["data_viagem"]
    data_retorno_str = aluno["data_retorno"]
    data_viagem = dt.date.fromisoformat(data_viagem_str)
    data_retorno = dt.date.fromisoformat(data_retorno_str)
    dias_para_embarque = (data_viagem - data_ref).days

    pendencias: List[Dict[str, Any]] = []
    motivos: List[str] = []

    def registrar_pendencia(item: str, prazo_dias: int, motivo_item: str) -> None:
        data_limite = data_viagem - dt.timedelta(days=prazo_dias)
        dias_ate_limite = (data_limite - data_ref).days
        pendencias.append(
            {
                "item": item,
                "prazo_dias_antes_embarque": prazo_dias,
                "data_limite": data_limite.isoformat(),
                "dias_ate_prazo": dias_ate_limite,
                "detalhe": motivo_item,
            }
        )

    # 1. Passaporte
    pass_status = str(aluno.get("passaporte_status", "")).strip()
    pass_validade_str = (aluno.get("passaporte_validade") or "").strip()
    min_validade_pos_retorno = _adicionar_meses(data_retorno, meses_validade_passaporte)

    passaporte_valido_ok = False
    passaporte_curto_prazo_retorno = False

    if pass_status == "valido" and pass_validade_str:
        pass_validade = dt.date.fromisoformat(pass_validade_str)
        if pass_validade >= min_validade_pos_retorno:
            passaporte_valido_ok = True
        else:
            passaporte_curto_prazo_retorno = True
            motivos.append(
                f"Passaporte válido até {pass_validade.isoformat()}, mas exige validade mínima até "
                f"{min_validade_pos_retorno.isoformat()} ({meses_validade_passaporte} meses após retorno)"
            )
            registrar_pendencia("passaporte", prazo_passaporte, "Validade insuficiente após o retorno")
    else:
        registrar_pendencia(
            "passaporte", prazo_passaporte, f"Passaporte com status '{pass_status or 'ausente'}'"
        )

    # 2. Visto (somente quando visto_exigido é verdadeiro)
    visto_exigido = bool(aluno.get("visto_exigido", False))
    visto_status = str(aluno.get("visto_status", "")).strip()
    visto_entrevista_str = (aluno.get("visto_data_entrevista") or "").strip()
    data_limite_visto = data_viagem - dt.timedelta(days=prazo_visto)

    visto_negado = visto_status == "negado"
    entrevista_apos_prazo = False
    if visto_exigido and visto_entrevista_str:
        data_entrevista = dt.date.fromisoformat(visto_entrevista_str)
        if data_entrevista > data_limite_visto:
            entrevista_apos_prazo = True
            motivos.append(
                f"Entrevista do visto marcada em {data_entrevista.isoformat()}, após o prazo do visto "
                f"({data_limite_visto.isoformat()})"
            )

    if visto_exigido and visto_status != "aprovado":
        registrar_pendencia("visto", prazo_visto, f"Visto com status '{visto_status}'")

    # 3. Seguro
    seguro_status = str(aluno.get("seguro_status", "")).strip()
    if seguro_status != "contratado":
        registrar_pendencia("seguro", prazo_seguro, f"Seguro com status '{seguro_status}'")

    # 4. Pagamento ('em_dia' não é 'quitado')
    pagamento_status = str(aluno.get("pagamento_status", "")).strip()
    parcelas_atrasadas = int(aluno.get("parcelas_atrasadas") or 0)
    if pagamento_status != "quitado":
        registrar_pendencia("pagamento", prazo_pagamento, f"Pagamento com status '{pagamento_status}'")

    # 5. Vídeo de preparação
    video_status = str(aluno.get("video_preparacao", "")).strip()
    if video_status != "assistido":
        registrar_pendencia("video_preparacao", prazo_video, f"Vídeo de preparação '{video_status}'")

    # 6. Última interação
    ultima_interacao_str = (aluno.get("ultima_interacao") or "").strip()
    dias_sem_interacao = None
    sem_interacao_longa = False
    if ultima_interacao_str:
        ultima_interacao = dt.date.fromisoformat(ultima_interacao_str)
        dias_sem_interacao = (data_ref - ultima_interacao).days
        if dias_sem_interacao > limite_dias_sem_interacao:
            sem_interacao_longa = True
            motivos.append(
                f"Sem interação há {dias_sem_interacao} dias (limite: {limite_dias_sem_interacao} dias)"
            )

    # Regra de STATUS (primeiro critério que se aplicar)
    prazo_ja_vencido = any(p["dias_ate_prazo"] < 0 for p in pendencias)
    embarque_proximo_com_pendencia = (dias_para_embarque <= limite_dias_embarque_critico) and (
        len(pendencias) > 0
    )

    if prazo_ja_vencido:
        for p in pendencias:
            if p["dias_ate_prazo"] < 0:
                motivos.append(
                    f"Item '{p['item']}' pendente com prazo vencido em {p['data_limite']} "
                    f"({abs(p['dias_ate_prazo'])} dia(s) atrás)"
                )
    if embarque_proximo_com_pendencia:
        motivos.append(
            f"Embarque em {dias_para_embarque} dia(s) (<= {limite_dias_embarque_critico} dias) "
            f"com {len(pendencias)} pendência(s)"
        )
    if visto_negado:
        motivos.append("Visto com status 'negado'")

    if prazo_ja_vencido or embarque_proximo_com_pendencia or visto_negado or entrevista_apos_prazo:
        status = "critico"
    else:
        prazo_vencendo_em_janela = any(
            0 <= p["dias_ate_prazo"] <= limite_dias_atencao for p in pendencias
        )
        tem_parcela_atrasada = parcelas_atrasadas > 0

        if prazo_vencendo_em_janela:
            for p in pendencias:
                if 0 <= p["dias_ate_prazo"] <= limite_dias_atencao:
                    motivos.append(
                        f"Item '{p['item']}' pendente com prazo em {p['data_limite']} "
                        f"(faltam {p['dias_ate_prazo']} dia(s))"
                    )
        if tem_parcela_atrasada:
            motivos.append(f"Pagamento possui {parcelas_atrasadas} parcela(s) atrasada(s)")

        if (
            prazo_vencendo_em_janela
            or tem_parcela_atrasada
            or passaporte_curto_prazo_retorno
            or sem_interacao_longa
        ):
            status = "atencao"
        else:
            status = "pronto"
            if len(pendencias) > 0:
                motivos.append(
                    f"Sem itens vencidos ou vencendo em até {limite_dias_atencao} dias; "
                    f"há {len(pendencias)} pendência(s) de prazo mais longo"
                )
            else:
                motivos.append("Todos os itens da política estão em conformidade")

    return {
        "aluno_id": str(aluno.get("aluno_id") or aluno.get("id")),
        "nome": aluno.get("nome", ""),
        "programa": aluno.get("programa", ""),
        "destino": aluno.get("destino", ""),
        "data_viagem": data_viagem_str,
        "dias_para_embarque": dias_para_embarque,
        "responsavel_preparacao": aluno.get("responsavel_preparacao", ""),
        "status": status,
        "motivos": motivos,
        "pendencias": pendencias,
        "passaporte_valido_ok": passaporte_valido_ok,
        "dias_sem_interacao": dias_sem_interacao,
    }


def comparar_dias(
    alunos_base: List[Dict[str, Any]],
    regras: Dict[str, Any],
    data_dia_1: dt.date,
    data_dia_2: dt.date,
    caminho_csv_dia_2: Path,
) -> List[Dict[str, Any]]:
    """Compara o status de cada aluno entre dois dias após aplicar atualizações do dia 2."""
    avaliacoes_dia_1 = {
        avaliar_aluno(a, regras, data_dia_1)["aluno_id"]: avaliar_aluno(a, regras, data_dia_1)
        for a in alunos_base
    }

    alunos_dia_2 = copy.deepcopy(alunos_base)
    alunos_dia_2, _ = aplicar_atualizacoes_csv(alunos_dia_2, caminho_csv_dia_2)

    comparativo: List[Dict[str, Any]] = []
    for aluno in alunos_dia_2:
        av2 = avaliar_aluno(aluno, regras, data_dia_2)
        av1 = avaliacoes_dia_1[av2["aluno_id"]]
        comparativo.append(
            {
                "aluno_id": av2["aluno_id"],
                "nome": av2["nome"],
                "status_dia_1": av1["status"],
                "status_dia_2": av2["status"],
                "mudou_status": av1["status"] != av2["status"],
                "motivos_dia_2": av2["motivos"],
            }
        )
    return comparativo