import json
import pandas as pd

# =========================
# CONFIG
# =========================
CAMINHO_JSON = r"C:\Users\sophia.michels\OneDrive\Portfólio\TCC\Pythons\indicadores\WEG_SA.json"

# =========================
# LOAD JSON
# =========================
with open(CAMINHO_JSON, "r", encoding="utf-8") as f:
    data = json.load(f)

anos = data["anos"]

# Ordena anos
anos_ordenados = sorted(anos.keys())

# =========================
# FUNÇÕES AUXILIARES
# =========================
def pct(x):
    return round(x * 100, 1) if x is not None else None

def safe_get(d, path):
    try:
        for p in path:
            d = d[p]
        return d
    except:
        return None

# =========================
# MAPEAMENTO
# =========================
linhas = [
    # DRE
    ("Net Revenues", lambda a: safe_get(a, ["variaveis_brutas", "receita_liquida"])),
    ("Gross Profit", lambda a: a.get("lucro_bruto")),
    ("Gross Margin", lambda a: pct(a.get("margem_bruta"))),
    ("EBITDA", lambda a: a.get("ebitda")),
    ("EBITDA Margin", lambda a: pct(a.get("margem_ebitda"))),
    ("Net Profit", lambda a: safe_get(a, ["variaveis_brutas", "lucro_liquido"])),
    ("Net Margin", lambda a: pct(a.get("margem_liquida"))),

    # Crescimento
    ("Revenue Growth", lambda a: pct(a.get("crescimento_receita"))),
    ("Δ EBITDA Margin", lambda a: pct(a.get("variacao_margem_ebitda"))),
    ("Δ Liquidity", lambda a: pct(a.get("variacao_liquidez_corrente"))),

    # Dívida
    ("Cash", lambda a: a.get("disponibilidades")),
    ("Total Debt", lambda a: a.get("divida_financeira_total")),
    ("Net Debt", lambda a: a.get("divida_liquida")),
    ("ND / EBITDA", lambda a: a.get("divida_liq_ebitda")),
    ("Debt / Equity", lambda a: a.get("divida_total_pl")),

    # Capital de giro
    ("Working Capital (NCG)", lambda a: a.get("ncg")),
    ("Operational Obligations", lambda a: a.get("obrigacoes_operacionais")),
    ("Operational Assets", lambda a: a.get("outros_ativos_operacionais")),

    # Liquidez
    ("Current Assets", lambda a: safe_get(a, ["variaveis_brutas", "ativo_circulante"])),
    ("Current Liabilities", lambda a: safe_get(a, ["variaveis_brutas", "passivo_circulante"])),
    ("Liquidity", lambda a: a.get("liquidez_corrente")),
    ("Cash / ST Debt", lambda a: a.get("caixa_divida_cp")),

    # Cobertura
    ("Interest Coverage", lambda a: a.get("cobertura_juros")),
    ("Equity", lambda a: safe_get(a, ["variaveis_brutas", "patrimonio_liquido"]))
]

# =========================
# CONSTRUÇÃO DO DATAFRAME
# =========================
resultado = []

for nome_linha, func in linhas:
    linha = {"Conta": nome_linha}
    
    for ano in anos_ordenados:
        valor = func(anos[ano])
        linha[ano] = valor
    
    resultado.append(linha)

df = pd.DataFrame(resultado)

# =========================
# FORMATAÇÃO
# =========================
def formatar_valor(v, conta):
    if v is None:
        return ""
    
    # Percentuais
    if conta in [
        "Gross Margin", "EBITDA Margin", "Net Margin",
        "Revenue Growth", "Δ EBITDA Margin", "Δ Liquidity"
    ]:
        return f"{v:.1f}%"
    
    # Múltiplos
    if conta in [
        "ND / EBITDA", "Debt / Equity",
        "Liquidity", "Cash / ST Debt", "Interest Coverage"
    ]:
        return f"{v:.1f}x"
    
    # Numérico
    return f"{v:,.0f}".replace(",", ".")

for col in anos_ordenados:
    df[col] = df.apply(lambda x: formatar_valor(x[col], x["Conta"]), axis=1)

# =========================
# OUTPUT
# =========================
print("\nEmpresa:", data["empresa"])
print("CNPJ:", data["cnpj"])
print("\n")

print(df.to_string(index=False))

# =========================
# EXPORT
# =========================
df.to_excel(r"C:\Users\sophia.michels\OneDrive\Portfólio\TCC\analise_formatada.xlsx", index=False)