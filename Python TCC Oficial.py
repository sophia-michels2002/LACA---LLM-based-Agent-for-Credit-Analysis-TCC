"""
=============================================================
ARQUIVO 1 — CÁLCULOS FINANCEIROS  (base CVM)
Agente de Análise de Crédito
=============================================================

FONTE DE DADOS:
  Arquivos no padrão CVM (ITR ou DFP) com as colunas:
    CNPJ_CIA | DT_REFER | VERSAO | DENOM_CIA | CD_CVM
    MOEDA    | ORDEM_EXERC | DT_FIM_EXERC
    CD_CONTA | DS_CONTA | VL_CONTA | ST_CONTA_FIXA

  Aceita .xlsx, .xls ou .csv (separado por tab ou ;).

MULTI-EMPRESA:
  O arquivo pode conter N empresas (CNPJ_CIA distintos).
  O script processa cada empresa individualmente e gera
  um JSON por empresa na pasta de saída.

ANOS:
  Usa DT_FIM_EXERC para identificar o ano. Processa os anos
  definidos em ANOS_ALVO (padrão: 2021, 2022, 2023, 2024, 2025).
  Para cada empresa/ano usa ORDEM_EXERC = 'ÚLTIMO' e
  a versão mais alta disponível (dado mais recente).

MAPEAMENTO DE CONTAS:
  Usa CD_CONTA (hierarquia numérica) para localizar os
  valores — não depende de DS_CONTA (que varia entre empresas).
  A lógica de prefixo garante que sub-contas sejam somadas
  quando a conta-pai não existe diretamente.

USO:
  python calculos_financeiros.py                        # todas as empresas
  python calculos_financeiros.py "AMERICANAS"           # filtro por nome
  python calculos_financeiros.py --cnpj 00.776.574/0001 # filtro por CNPJ

SAÍDA:
  Pasta  : ./indicadores/
  Arquivo: <NOME_EMPRESA>.json  (um por empresa)
=============================================================
"""

import pandas as pd
import json
import os
import re
import sys
from datetime import datetime


# ─────────────────────────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────────────────────────

CAMINHO_DADOS = r"C:\Users\sophia.michels\OneDrive\Portfólio\TCC\Base de Dados\Base de Dados.xlsx"  # ← arquivo de entrada (xlsx ou csv)
ANOS_ALVO      = [2021, 2022, 2023, 2024, 2025] # ← anos a processar
PASTA_SAIDA    = "indicadores"      # ← pasta de saída dos JSONs

# Arquivo separado de configuração setor por empresa (opcional)
# Formato: CNPJ_CIA | SETOR
# Se não existir, setor será "Não informado"
ARQUIVO_CONFIG = "config_setores.xlsx"


# ─────────────────────────────────────────────────────────────
# MAPEAMENTO DE CONTAS CVM → VARIÁVEL INTERNA
#
# Estratégia hierárquica:
#   1. Busca exata pelo CD_CONTA.
#   2. Se não achar, soma todos os filhos diretos com aquele prefixo.
#   3. Contas alternativas: lista de CDs em ordem de prioridade.
#
# Estrutura:
#   chave_interna: [cd_conta_1, cd_conta_2, ...]
#   O primeiro CD encontrado com valor != 0 é usado.
#   Prefixo com "+" soma todos os filhos.
# ─────────────────────────────────────────────────────────────

MAPA_CONTAS = {
    # ── ATIVO ───────────────────────────────────────────────
    "ativo_total":           ["1"],
    "ativo_circulante":      ["1.01"],

    # Caixa + equivalentes + aplicações financeiras CP
    # (tentamos primeiro a conta consolidada, depois as sub-contas)
    "caixa_equivalentes":    ["1.01.01",
                               "1.01.01.01",   # Caixa e Bancos
                               "1.01.01.02"],  # Aplicações Financeiras

    "aplicacoes_fin_cp":     ["1.01.02",
                               "1.01.02.01",
                               "1.01.02.01.01",
                               "1.01.02.01.02",
                               "1.01.02.01.03",
                               "1.01.02.01.04",
                               "1.01.02.02",
                               "1.01.02.03"],

    "contas_receber":        ["1.01.03",
                               "1.01.03.01",
                               "1.01.03.01.01",
                               "1.01.03.01.02",
                               "1.01.03.01.03"],

    "estoques":              ["1.01.04",
                               "1.01.04.01"],

    "tributos_recuperar_cp": ["1.01.06",
                               "1.01.06.01",
                               "1.01.06.01.01",
                               "1.01.06.01.02"],

    "adiant_fornecedores_cp":["1.01.08.03.05",
                               "1.01.08.03.04"],   # variação de nome

    "ativo_nao_circulante":  ["1.02"],

    # Aplicações LP (para disponibilidades totais)
    "aplicacoes_fin_lp":     ["1.02.01.01",
                               "1.02.01.02",
                               "1.02.01.03",
                               "1.02.01.10.03"],   # variação

    # ── PASSIVO ─────────────────────────────────────────────
    "passivo_total":         ["2"],
    "passivo_circulante":    ["2.01"],
    "passivo_nao_circulante":["2.02"],
    "patrimonio_liquido":    ["2.03"],

    "fornecedores":          ["2.01.02",
                               "2.01.02.01",
                               "2.01.02.01.01",
                               "2.01.02.01.02",
                               "2.01.02.02",
                               "2.01.02.02.01"],

    # Empréstimos CP: conta 2.01.04 (empréstimos+debêntures+arrendamento CP)
    "emprestimos_cp":        ["2.01.04",
                               "2.01.04.01",
                               "2.01.04.01.01",
                               "2.01.04.01.02",
                               "2.01.04.02",
                               "2.01.04.02.01"],

    # Empréstimos LP: conta 2.02.01
    "emprestimos_lp":        ["2.02.01",
                               "2.02.01.01",
                               "2.02.01.01.01",
                               "2.02.01.01.02",
                               "2.02.01.02",
                               "2.02.01.02.01"],

    # Obrigações operacionais (salários, impostos, provisões)
    "obrig_sociais_trab":    ["2.01.01",
                               "2.01.01.01",
                               "2.01.01.02"],

    "obrig_fiscais_cp":      ["2.01.03",
                               "2.01.03.01",
                               "2.01.03.02",
                               "2.01.03.03"],

    "provisoes_cp":          ["2.01.06",
                               "2.01.06.01",
                               "2.01.06.02"],

    # ── DRE ─────────────────────────────────────────────────
    "receita_liquida":       ["3.01"],
    "cpv":                   ["3.02"],
    "lucro_bruto":           ["3.03"],

    "desp_vendas":           ["3.04.01"],
    "desp_gerais_adm":       ["3.04.02"],
    "outras_desp_op":        ["3.04.05"],

    # EBIT = linha 3.05 (Resultado antes do financeiro e tributos)
    "ebit":                  ["3.05"],

    "receitas_financeiras":  ["3.06.01"],
    "despesas_financeiras":  ["3.06.02"],

    "lucro_antes_ir":        ["3.07"],
    "ir_csll":               ["3.08"],

    # Lucro Líquido consolidado
    "lucro_liquido":         ["3.11",
                               "3.11.01",   # atribuído à controladora (fallback)
                               "3.09"],     # resultado operações continuadas
}


# ─────────────────────────────────────────────────────────────
# UTILITÁRIOS
# ─────────────────────────────────────────────────────────────

def _banner(txt, char="=", w=64):
    print(f"\n{char*w}\n  {txt}\n{char*w}")

def _div(n, d, nome=""):
    if d is None or d == 0:
        return None
    return n / d

def _limpar_valor(v):
    """Converte string monetária  'R$ 44.518.812,00'  → float."""
    if pd.isna(v):
        return 0.0
    s = str(v).strip()
    s = s.replace("R$", "").replace(" ", "")
    # Formato brasileiro: . = milhar, , = decimal
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


# ─────────────────────────────────────────────────────────────
# LEITURA DO ARQUIVO
# ─────────────────────────────────────────────────────────────

def ler_arquivo(caminho: str) -> pd.DataFrame:
    """
    Lê xlsx, xls ou csv (tab / ; / ,) e retorna DataFrame padronizado.
    """
    ext = os.path.splitext(caminho)[1].lower()
    print(f"\n  Lendo arquivo: {caminho}")

    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(caminho, dtype=str)
    elif ext == ".csv":
        # Tenta detectar o separador automaticamente
        for sep in ["\t", ";", ","]:
            try:
                df = pd.read_csv(caminho, sep=sep, dtype=str, encoding="utf-8")
                if len(df.columns) > 3:
                    break
            except Exception:
                continue
    else:
        raise ValueError(f"Formato não suportado: {ext}")

    # Normaliza nomes de colunas
    df.columns = [c.strip().upper() for c in df.columns]

    colunas_obrig = {"CNPJ_CIA", "DT_FIM_EXERC", "CD_CONTA", "VL_CONTA"}
    faltando = colunas_obrig - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas obrigatórias ausentes: {faltando}")

    # Limpa espaços
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    # Converte VL_CONTA para float
    df["VL_CONTA_NUM"] = df["VL_CONTA"].apply(_limpar_valor)

    # Extrai ano de DT_FIM_EXERC (aceita YYYY-MM-DD ou DD/MM/YYYY)
    df["ANO"] = pd.to_datetime(df["DT_FIM_EXERC"], errors="coerce").dt.year

    # VERSAO → inteiro para ordenação
    df["VERSAO_INT"] = pd.to_numeric(df.get("VERSAO", pd.Series(["1"]*len(df))),
                                      errors="coerce").fillna(1).astype(int)

    print(f"  Linhas carregadas: {len(df):,}")
    return df


def ler_config_setores(caminho: str) -> dict:
    """
    Lê arquivo de configuração de setores (opcional).
    Retorna {cnpj: setor}.
    """
    if not os.path.exists(caminho):
        return {}
    try:
        df = pd.read_excel(caminho, dtype=str)
        df.columns = [c.strip().upper() for c in df.columns]
        config = {}
        for _, row in df.iterrows():
            cnpj  = str(row.iloc[0]).strip()
            setor = str(row.iloc[1]).strip() if not pd.isna(row.iloc[1]) else "Não informado"
            config[cnpj] = setor
        print(f"  Config de setores carregada: {len(config)} empresa(s).")
        return config
    except Exception as e:
        print(f"  [AVISO] Não foi possível ler config de setores: {e}")
        return {}


# ─────────────────────────────────────────────────────────────
# EXTRAÇÃO DE VALORES POR CONTA
# ─────────────────────────────────────────────────────────────

def _get_valor(df_emp_ano: pd.DataFrame, cd_contas: list) -> float:
    """
    Busca o valor de uma lista de CD_CONTA em ordem de prioridade.

    Estratégia:
      1. Busca exata pelo primeiro CD que tenha valor != 0.
      2. Se nenhum CD exato achar valor, soma os filhos diretos
         do primeiro CD da lista (hierarquia de um nível abaixo).
      3. Retorna 0.0 se nada encontrado.
    """
    df = df_emp_ano.copy()
    cd_index = df.set_index("CD_CONTA")["VL_CONTA_NUM"]

    # ── Passo 1: busca exata ──
    for cd in cd_contas:
        if cd in cd_index.index:
            vals = cd_index[cd]
            v = float(vals) if not hasattr(vals, "__len__") else float(vals.iloc[0])
            if v != 0.0:
                return v

    # ── Passo 2: soma filhos diretos do primeiro CD da lista ──
    cd_pai = cd_contas[0]
    nivel_pai = cd_pai.count(".") + 1
    # Filhos diretos = um nível a mais
    filhos = [
        row["VL_CONTA_NUM"]
        for _, row in df.iterrows()
        if row["CD_CONTA"].startswith(cd_pai + ".")
        and row["CD_CONTA"].count(".") == nivel_pai
    ]
    if filhos:
        return sum(filhos)

    return 0.0


def extrair_dados_empresa_ano(df_base: pd.DataFrame,
                               cnpj: str,
                               ano: int) -> dict | None:
    """
    Filtra linhas da empresa/ano e extrai todos os valores mapeados.
    Usa ORDEM_EXERC = 'ÚLTIMO' e a versão mais alta disponível.
    """
    # Filtros básicos
    mask = (df_base["CNPJ_CIA"] == cnpj) & (df_base["ANO"] == ano)

    if "ORDEM_EXERC" in df_base.columns:
        mask_ord = mask & (df_base["ORDEM_EXERC"].str.upper().str.contains("LT|LTIMO|LAST|ÚLTIMO", na=False))
        if mask_ord.sum() > 0:
            mask = mask_ord

    df_filtrado = df_base[mask].copy()
    if df_filtrado.empty:
        return None

    # Seleciona versão mais alta
    versao_max = df_filtrado["VERSAO_INT"].max()
    df_filtrado = df_filtrado[df_filtrado["VERSAO_INT"] == versao_max]

    if df_filtrado.empty:
        return None

    print(f"    Ano {ano}: {len(df_filtrado):,} linhas | versão {versao_max}")

    # Extrai cada variável mapeada
    dados = {}
    for chave, cds in MAPA_CONTAS.items():
        dados[chave] = _get_valor(df_filtrado, cds)

    return dados


# ─────────────────────────────────────────────────────────────
# CÁLCULO DOS INDICADORES
# ─────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────
# D&A MANUAL (quando não disponível na base CVM)
# Valores em R$ mil
# ─────────────────────────────────────────────────────────────

DA_MANUAL = {
    # CNPJ : {ano: valor}
    "07.689.002/0001-89": {   # Embraer
        2021: 424_060,
        2022: 769_934,
        2023: 849_172,
        2024: 943_208,
        2025: 991_218,
    },
    "33.041.260/0652-90": {   # Grupo Casas Bahia
        2021: 799_000,
        2022: 895_000,
        2023: 940_000,
        2024: 864_000,
        2025: 824_000,
    },
    "06.164.253/0001-87": {   # GOL
        2021: 1_335_813,
        2022: 1_720_134,
        2023: 1_667_259,
        2024: 1_891_237,
        2025: 3_048_402,
    },
    "00.776.574/0006-60": {   # Americanas
        2021: 1_214_438,
        2022: 1_608_000,
        2023: 1_374_000,
        2024:   888_000,
        2025:   808_000,
    },
    "84.429.695/0001-11": {   # WEG
        2021:   520_178,
        2022:   565_557,
        2023:   628_042,
        2024:   812_485,
        2025: 1_001_296,
    },
}

def calcular_indicadores(dados_por_ano: dict, cnpj: str = "") -> dict:
    """
    Recebe {ano: {variaveis_brutas}} e retorna {ano: {indicadores}}.
    """
    resultados = {}

    for ano in sorted(dados_por_ano.keys()):
        v = dados_por_ano[ano]
        r = {}

        # ── Disponibilidades ──
        # Caixa + Equiv + Aplicações CP + Aplicações LP
        disponibilidades = (
            v.get("caixa_equivalentes", 0)
            + v.get("aplicacoes_fin_cp", 0)
            # LP só entra se quiser dívida líquida mais conservadora
            # + v.get("aplicacoes_fin_lp", 0)
        )
        # Se caixa+aplicações CP já somam, evita dupla contagem
        # (algumas empresas têm 1.01.01 + 1.01.02 separados, outras têm só 1.01.01)
        if disponibilidades == 0:
            disponibilidades = v.get("caixa_equivalentes", 0)

        # ── Dívida Financeira ──
        emprestimos_cp = abs(v.get("emprestimos_cp", 0))
        emprestimos_lp = abs(v.get("emprestimos_lp", 0))
        divida_total   = emprestimos_cp + emprestimos_lp
        divida_liquida = divida_total - disponibilidades

        # ── DRE derivados ──
        receita     = v.get("receita_liquida", 0)
        cpv         = abs(v.get("cpv", 0))       # CVM registra CPV negativo
        lucro_bruto = v.get("lucro_bruto", 0)
        if lucro_bruto == 0 and receita != 0:
            lucro_bruto = receita - cpv

        ebit = v.get("ebit", 0)

        # Depreciação e amortização: CVM não tem linha própria no DRE sintético.
        # D&A: tenta base CVM primeiro, depois fallback manual
        da_manual = DA_MANUAL.get(cnpj, {}).get(ano, 0)
        depreciacao = v.get("depreciacao", 0) or da_manual
        amortizacao = v.get("amortizacao", 0)  # já incluso no da_manual se depreciacao==0
        ebitda       = ebit + depreciacao + amortizacao

        lucro_liquido   = v.get("lucro_liquido", 0)
        desp_financeiras = abs(v.get("despesas_financeiras", 0))

        # ── Despesas Operacionais ──
        desp_vendas = abs(v.get("desp_vendas", 0))
        desp_adm    = abs(v.get("desp_gerais_adm", 0))
        desp_op     = desp_vendas + desp_adm

        # ── Obrigações Operacionais ──
        obrig_op = (
            abs(v.get("obrig_sociais_trab", 0))
            + abs(v.get("obrig_fiscais_cp", 0))
            + abs(v.get("provisoes_cp", 0))
        )

        # ── Outros Ativos Operacionais ──
        outros_ativos_op = (
            v.get("tributos_recuperar_cp", 0)
            + v.get("adiant_fornecedores_cp", 0)
        )

        # ── NCG ──
        contas_receber = v.get("contas_receber", 0)
        estoques       = v.get("estoques", 0)
        fornecedores   = abs(v.get("fornecedores", 0))
        ncg = (contas_receber + estoques + outros_ativos_op) - (fornecedores + obrig_op)

        # ── Salva grandezas derivadas ──
        r["disponibilidades"]           = disponibilidades
        r["divida_financeira_total"]    = divida_total
        r["divida_liquida"]             = divida_liquida
        r["lucro_bruto"]                = lucro_bruto
        r["ebitda"]                     = ebitda
        r["despesas_operacionais"]      = desp_op
        r["obrigacoes_operacionais"]    = obrig_op
        r["outros_ativos_operacionais"] = outros_ativos_op
        r["ncg"]                        = ncg

        # ── Variáveis brutas para o prompt da LLM ──
        r["variaveis_brutas"] = {
            "receita_liquida":       receita,
            "cpv":                   cpv,
            "lucro_bruto":           lucro_bruto,
            "ebit":                  ebit,
            "ebitda":                ebitda,
            "lucro_liquido":         lucro_liquido,
            "despesa_financeira":    desp_financeiras,
            "ativo_total":           v.get("ativo_total", 0),
            "ativo_circulante":      v.get("ativo_circulante", 0),
            "passivo_circulante":    abs(v.get("passivo_circulante", 0)),
            "patrimonio_liquido":    v.get("patrimonio_liquido", 0),
            "contas_receber":        contas_receber,
            "estoques":              estoques,
            "fornecedores":          fornecedores,
            "emprestimos_cp":        emprestimos_cp,
            "emprestimos_lp":        emprestimos_lp,
        }

        # ── Indicadores ──
        ativo_circ   = v.get("ativo_circulante", 0)
        passivo_circ = abs(v.get("passivo_circulante", 0))
        pl           = v.get("patrimonio_liquido", 0)

        r["margem_bruta"]            = _div(lucro_bruto,   receita,      "Marg Bruta")
        r["margem_ebitda"]           = _div(ebitda,        receita,      "Marg EBITDA")
        r["margem_liquida"]          = _div(lucro_liquido, receita,      "Marg Líquida")
        r["divida_liq_ebitda"]       = _div(divida_liquida, ebitda,      "Dív Liq/EBITDA")
        r["divida_cp_divida_total"]  = _div(emprestimos_cp, divida_total,"Dív CP/Dív Total")
        r["divida_total_pl"]         = _div(divida_total,  pl,           "Dív Total/PL")
        r["liquidez_corrente"]       = _div(ativo_circ,    passivo_circ, "Liq Corrente")
        r["caixa_divida_cp"]         = _div(disponibilidades, emprestimos_cp, "Caixa/Dív CP")
        r["cobertura_juros"]         = _div(ebitda,        desp_financeiras, "Cob Juros")

        # Variações interanuais (preenchidas abaixo)
        r["crescimento_receita"]          = None
        r["variacao_margem_ebitda"]       = None
        r["variacao_liquidez_corrente"]   = None

        resultados[ano] = r

    # ── Variações interanuais ──
    anos_ord = sorted(resultados.keys())
    for i in range(1, len(anos_ord)):
        a_cur, a_ant = anos_ord[i], anos_ord[i-1]
        cur, ant     = resultados[a_cur], resultados[a_ant]

        rec_cur = cur["variaveis_brutas"]["receita_liquida"]
        rec_ant = ant["variaveis_brutas"]["receita_liquida"]
        cur["crescimento_receita"] = _div(rec_cur - rec_ant, abs(rec_ant), "Cresc Receita")

        me_cur = cur["margem_ebitda"] or 0
        me_ant = ant["margem_ebitda"] or 0
        cur["variacao_margem_ebitda"] = _div(me_cur - me_ant, abs(me_ant), "Var Marg EBITDA") if me_ant else None

        lc_cur = cur["liquidez_corrente"] or 0
        lc_ant = ant["liquidez_corrente"] or 0
        cur["variacao_liquidez_corrente"] = _div(lc_cur - lc_ant, abs(lc_ant), "Var Liq Corrente") if lc_ant else None

    return resultados


# ─────────────────────────────────────────────────────────────
# IMPRESSÃO NO TERMINAL
# ─────────────────────────────────────────────────────────────

def imprimir_resultado(empresa: str, setor: str, resultados: dict):
    _banner(f"RESULTADO — {empresa.upper()}", "-")
    print(f"  Setor: {setor}\n")

    anos = sorted(resultados.keys())
    col  = 12

    def pv(v):  return f"{v:>{col},.0f}"  if v is not None else f"{'N/D':>{col}}"
    def pp(v):  return f"{v*100:>{col}.1f}%"[:col+1] if v is not None else f"{'N/D':>{col}}"
    def px(v):  return f"{v:>{col}.2f}x"  if v is not None else f"{'N/D':>{col}}"

    hdr = f"  {'':35}" + "".join(f" {str(a):>{col}}" for a in anos)
    print(hdr)
    print("  " + "─" * (35 + (col+1)*len(anos)))

    def ln(label, campo, modo="v"):
        row = f"  {label:<35}"
        for a in anos:
            v = resultados[a].get(campo)
            if campo.startswith("vb."):
                v = resultados[a]["variaveis_brutas"].get(campo[3:])
            row += " " + (pp(v) if modo=="p" else px(v) if modo=="x" else pv(v))
        print(row)

    # Injeta atalho para variaveis_brutas
    for a in anos:
        vb = resultados[a]["variaveis_brutas"]
        for k, v in vb.items():
            resultados[a][f"vb.{k}"] = v

    print("\n  [ DEMONSTRATIVOS (R$ mil) ]")
    ln("Receita Líquida",          "vb.receita_liquida")
    ln("CPV",                       "vb.cpv")
    ln("Lucro Bruto",               "vb.lucro_bruto")
    ln("EBIT",                      "vb.ebit")
    ln("EBITDA",                    "vb.ebitda")
    ln("Lucro Líquido",             "vb.lucro_liquido")
    ln("Despesa Financeira",        "vb.despesa_financeira")

    print("\n  [ BALANÇO (R$ mil) ]")
    ln("Ativo Total",               "vb.ativo_total")
    ln("Ativo Circulante",          "vb.ativo_circulante")
    ln("Passivo Circulante",        "vb.passivo_circulante")
    ln("Patrimônio Líquido",        "vb.patrimonio_liquido")
    ln("Contas a Receber",          "vb.contas_receber")
    ln("Estoques",                  "vb.estoques")
    ln("Fornecedores",              "vb.fornecedores")

    print("\n  [ DÍVIDA / CAPITAL DE GIRO (R$ mil) ]")
    ln("Empréstimos CP",            "vb.emprestimos_cp")
    ln("Empréstimos LP",            "vb.emprestimos_lp")
    ln("Dívida Financeira Total",   "divida_financeira_total")
    ln("Disponibilidades",          "disponibilidades")
    ln("Dívida Líquida",            "divida_liquida")
    ln("NCG",                       "ncg")

    print("\n  [ MARGENS ]")
    ln("Margem Bruta",              "margem_bruta",            "p")
    ln("Margem EBITDA",             "margem_ebitda",           "p")
    ln("Margem Líquida",            "margem_liquida",          "p")
    ln("Crescimento Receita",       "crescimento_receita",     "p")
    ln("Variação Margem EBITDA",    "variacao_margem_ebitda",  "p")

    print("\n  [ ALAVANCAGEM ]")
    ln("Dívida Líq / EBITDA",       "divida_liq_ebitda",       "x")
    ln("Dívida CP / Dívida Total",  "divida_cp_divida_total",  "p")
    ln("Dívida Total / PL",         "divida_total_pl",         "p")

    print("\n  [ LIQUIDEZ E COBERTURA ]")
    ln("Liquidez Corrente",         "liquidez_corrente",       "x")
    ln("Var. Liquidez Corrente",    "variacao_liquidez_corrente","p")
    ln("Caixa / Dívida CP",         "caixa_divida_cp",         "p")
    ln("Cobertura de Juros",        "cobertura_juros",         "x")
    print()

    # Remove atalhos temporários
    for a in anos:
        vb = resultados[a]["variaveis_brutas"]
        for k in list(vb.keys()):
            resultados[a].pop(f"vb.{k}", None)


# ─────────────────────────────────────────────────────────────
# EXPORTAÇÃO
# ─────────────────────────────────────────────────────────────

def exportar_json(empresa: str, cnpj: str, setor: str,
                  resultados: dict, pasta: str) -> str:
    os.makedirs(pasta, exist_ok=True)
    nome_arq = re.sub(r'[^\w\s-]', '', empresa).strip().replace(" ", "_") + ".json"
    caminho  = os.path.join(pasta, nome_arq)

    pacote = {
        "empresa":   empresa,
        "cnpj":      cnpj,
        "setor":     setor,
        "gerado_em": datetime.now().isoformat(),
        "anos":      {str(ano): dados for ano, dados in resultados.items()},
    }

    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(pacote, f, ensure_ascii=False, indent=2, default=str)

    print(f"  ✓ JSON salvo: {caminho}")
    return caminho


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main():
    _banner("AGENTE DE CRÉDITO — CÁLCULOS FINANCEIROS (base CVM/B3)")

    # ── Argumentos de linha de comando ──
    filtro_nome = None
    filtro_cnpj = None
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--cnpj" and i+1 < len(args):
            filtro_cnpj = args[i+1]; i += 2
        else:
            filtro_nome = args[i]; i += 1

    # ── Leitura dos dados ──
    if not os.path.exists(CAMINHO_DADOS):
        print(f"\n[ERRO] Arquivo não encontrado: {CAMINHO_DADOS}")
        print("  Ajuste a variável CAMINHO_DADOS no topo do script.")
        sys.exit(1)

    df = ler_arquivo(CAMINHO_DADOS)
    config_setores = ler_config_setores(ARQUIVO_CONFIG)

    # ── Identifica empresas ──
    empresas = (
        df.groupby("CNPJ_CIA")["DENOM_CIA"]
          .agg(lambda x: x.mode()[0])
          .reset_index()
          .rename(columns={"CNPJ_CIA": "cnpj", "DENOM_CIA": "nome"})
    )

    # Aplica filtros
    if filtro_cnpj:
        empresas = empresas[empresas["cnpj"].str.contains(filtro_cnpj, na=False)]
    if filtro_nome:
        empresas = empresas[empresas["nome"].str.upper().str.contains(filtro_nome.upper(), na=False)]

    if empresas.empty:
        print("\n[ERRO] Nenhuma empresa encontrada com os filtros informados.")
        sys.exit(1)

    print(f"\n  Empresas a processar: {len(empresas)}")
    for _, row in empresas.iterrows():
        print(f"    • {row['cnpj']}  {row['nome']}")

    jsons_gerados = []

    for _, emp in empresas.iterrows():
        cnpj   = emp["cnpj"]
        nome   = emp["nome"]
        setor  = config_setores.get(cnpj, "Não informado")

        _banner(f"PROCESSANDO: {nome}", "-")
        print(f"  CNPJ  : {cnpj}")
        print(f"  Setor : {setor}")

        dados_por_ano = {}
        for ano in ANOS_ALVO:
            dados = extrair_dados_empresa_ano(df, cnpj, ano)
            if dados:
                dados_por_ano[ano] = dados
            else:
                print(f"    [AVISO] Sem dados para o ano {ano}. Pulando.")

        if not dados_por_ano:
            print(f"  [ERRO] Nenhum dado válido encontrado. Pulando empresa.")
            continue

        resultados     = calcular_indicadores(dados_por_ano, cnpj=cnpj)
        imprimir_resultado(nome, setor, resultados)
        caminho_json   = exportar_json(nome, cnpj, setor, resultados, PASTA_SAIDA)
        jsons_gerados.append((nome, caminho_json))

    _banner("CONCLUÍDO")
    print(f"\n  {len(jsons_gerados)} empresa(s) processada(s):\n")
    for nome, caminho in jsons_gerados:
        print(f"    • {nome:50s} → {caminho}")

    print(f"\n  Para gerar os pareceres de crédito:")
    print(f"    python agente_credito.py {PASTA_SAIDA}/\n")


if __name__ == "__main__":
    main()