import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv

from src.plano_acao import gerar_e_validar_plano
from src.regras import aplicar_atualizacoes_csv, avaliar_aluno, carregar_prazos


def rodar_monitoramento(
    pasta_dados: Path,
    data_ref_str: str,
    arquivo_atualizacoes: Path | None = None,
    incluir_atencao_llm: bool = False,
) -> None:
    load_dotenv()
    data_ref = dt.date.fromisoformat(data_ref_str)

    regras = carregar_prazos(pasta_dados / "prazos_preparacao.json")
    caminho_alunos = pasta_dados / "alunos_viagem.json"
    with open(caminho_alunos, "r", encoding="utf-8") as arquivo:
        alunos: List[Dict[str, Any]] = json.load(arquivo)

    observacoes_originais = {
        str(a.get("aluno_id") or a.get("id")): str(a.get("observacoes") or "")
        for a in alunos
    }

    alteracoes: List[Dict[str, Any]] = []
    if arquivo_atualizacoes is not None:
        alunos, alteracoes = aplicar_atualizacoes_csv(alunos, arquivo_atualizacoes)

    relatorio_diario: List[Dict[str, Any]] = []
    fila_aprovacao: List[Dict[str, Any]] = []

    for aluno in alunos:
        avaliacao = avaliar_aluno(aluno, regras, data_ref)
        chama_llm = avaliacao["status"] == "critico" or (
            incluir_atencao_llm and avaliacao["status"] == "atencao"
        )

        resultado_plano = None
        if chama_llm:
            obs_contexto = str(
                aluno.get("observacoes")
                or observacoes_originais.get(avaliacao["aluno_id"], "")
            )
            resultado_plano = gerar_e_validar_plano(avaliacao, obs_contexto, data_ref)
            fila_aprovacao.append(
                {
                    "aluno_id": avaliacao["aluno_id"],
                    "nome": avaliacao["nome"],
                    "status": avaliacao["status"],
                    "data_referencia": data_ref.isoformat(),
                    **resultado_plano,
                }
            )

        relatorio_diario.append(
            {
                **avaliacao,
                "data_referencia": data_ref.isoformat(),
                "plano_gerado": bool(resultado_plano and resultado_plano["valido"]),
                "link_plano": (
                    f"saida/fila_aprovacao_{data_ref.isoformat()}.json#{avaliacao['aluno_id']}"
                    if resultado_plano
                    else None
                ),
            }
        )

    pasta_saida = Path("saida")
    pasta_saida.mkdir(exist_ok=True)

    sufixo = data_ref.isoformat()
    caminho_relatorio = pasta_saida / f"relatorio_diario_{sufixo}.json"
    caminho_fila = pasta_saida / f"fila_aprovacao_{sufixo}.json"

    with open(caminho_relatorio, "w", encoding="utf-8") as arquivo:
        json.dump(relatorio_diario, arquivo, ensure_ascii=False, indent=2)

    with open(caminho_fila, "w", encoding="utf-8") as arquivo:
        json.dump(fila_aprovacao, arquivo, ensure_ascii=False, indent=2)

    contagem = {
        "critico": sum(1 for r in relatorio_diario if r["status"] == "critico"),
        "atencao": sum(1 for r in relatorio_diario if r["status"] == "atencao"),
        "pronto": sum(1 for r in relatorio_diario if r["status"] == "pronto"),
    }

    print(f"Data de referência: {sufixo} | Alterações aplicadas: {len(alteracoes)}")
    print(f"Resumo de status: {contagem}")
    for registro in relatorio_diario:
        motivos_texto = "; ".join(registro["motivos"])
        print(f"- {registro['aluno_id']} ({registro['nome']}): {registro['status'].upper()} | {motivos_texto}")
    print(f"\nRelatório salvo em: {caminho_relatorio}")
    print(f"Fila de aprovação humana salva em: {caminho_fila} (nenhuma mensagem enviada automaticamente)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Monitor de prontidão para viagem — Projeto 07 (New Tech Intercâmbio)"
    )
    parser.add_argument("--pasta-dados", default="dados", help="Pasta com os arquivos de dados")
    parser.add_argument(
        "--data-ref",
        default="2026-12-14",
        help="Data de referência no formato AAAA-MM-DD (padrão: 2026-12-14)",
    )
    parser.add_argument(
        "--atualizacoes",
        default=None,
        help="Caminho opcional para CSV de atualizações (ex.: dados/atualizacoes_2026-12-15.csv)",
    )
    parser.add_argument(
        "--incluir-atencao",
        action="store_true",
        help="Também gera rascunho de plano para alunos com status 'atencao'",
    )
    args = parser.parse_args()

    rodar_monitoramento(
        pasta_dados=Path(args.pasta_dados),
        data_ref_str=args.data_ref,
        arquivo_atualizacoes=Path(args.atualizacoes) if args.atualizacoes else None,
        incluir_atencao_llm=args.incluir_atencao,
    )


if __name__ == "__main__":
    main()