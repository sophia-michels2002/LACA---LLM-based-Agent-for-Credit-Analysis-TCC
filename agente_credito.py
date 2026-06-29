"""
=============================================================
AGENTE DE ANÁLISE DE CRÉDITO (LLM — Azure OpenAI)
Consome o JSON gerado por calculos_financeiros.py
e emite parecer via Azure OpenAI — SEM acesso à internet.
=============================================================

INSTALAÇÃO:
  pip install openai python-dotenv

USO — uma empresa:
  python agente_credito.py indicadores/Empresa_XYZ.json

USO — todas as empresas de uma pasta:
  python agente_credito.py indicadores/

CONFIGURAÇÃO:
  Copie .env.example para .env e preencha suas credenciais.
  O arquivo .env nunca deve ser commitado no Git.
=============================================================
"""

import json
import os
import sys
from datetime import datetime

from dotenv import load_dotenv
from openai import AzureOpenAI

# Carrega variáveis do arquivo .env (se existir)
load_dotenv()


# ─────────────────────────────────────────────────────────────
# CONFIGURAÇÃO — lida do ambiente, nunca hardcoded
# ─────────────────────────────────────────────────────────────

AZURE_ENDPOINT   = os.environ.get("AZURE_OPENAI_ENDPOINT", "")
AZURE_KEY        = os.environ.get("AZURE_OPENAI_KEY", "")
AZURE_DEPLOYMENT = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "credit_agent")
AZURE_API_VER    = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

MAX_COMPLETION_TOKENS  = 2800
TEMPERATURA = 0.2


def _checar_config():
    """Valida que as variáveis obrigatórias estão definidas."""
    faltando = []
    if not AZURE_ENDPOINT:
        faltando.append("AZURE_OPENAI_ENDPOINT")
    if not AZURE_KEY:
        faltando.append("AZURE_OPENAI_KEY")
    if faltando:
        print("\n[ERRO] Variáveis de ambiente não definidas:")
        for v in faltando:
            print(f"  • {v}")
        print("\nCopie .env.example para .env e preencha suas credenciais.")
        sys.exit(1)


# ─────────────────────────────────────────────────────────────
# BASE DE CONHECIMENTO SETORIAL
# ─────────────────────────────────────────────────────────────

CONTEXTOS_SETORIAIS = {
"Varejo": """
SETOR: VAREJO (GERAL / ELETROELETRÔNICOS & MARKETPLACE)

DINÂMICA OPERACIONAL:
- Setor altamente competitivo com margens brutas e EBITDA estreitas, especialmente
  no varejo de eletroeletrônicos, onde a Americanas tem forte presença.
- Modelo omnichannel (lojas físicas + e-commerce + marketplace): exige CAPEX
  crescente em tecnologia, logística e centros de distribuição.
- NCG pode ser negativa (recebimento antecipado via cartão, prazo generoso para
  fornecedores) — vantagem financeira relevante em operação saudável; porém,
  a Americanas utilizava essa estrutura de forma distorcida via operações de
  "risco sacado" (supply chain finance) contabilizadas incorretamente.
- Gestão de estoques crítica: giro alto reduz capital imobilizado; giro baixo
  gera obsolescência, especialmente em eletrônicos com ciclo de vida curto.
- Sazonalidade marcante: Black Friday, Natal, Dia das Mães e Dia dos Pais
  concentram parcela expressiva da receita anual.
- Crédito ao consumidor (cartão próprio, parcelamento) pode ser fonte de receita
  e risco adicional de inadimplência.

ESTRUTURA DE CAPITAL E BENCHMARKS:
- Referência setorial (Damodaran, jan. 2026 — Retail (General) sector, US):
    · Margem Bruta média: ~30%–35%
    · Margem EBITDA média: ~7%–10%
    · Dívida/EBITDA médio: ~3,0x–4,5x
    · Cobertura de Juros (Interest Coverage) média: ~3,5x–5,0x
- Benchmarks aplicados a esta análise:
    · Dívida Líq/EBITDA: ≤ 2,0x confortável | 2,0x–3,5x atenção | > 3,5x alto risco
    · Margem Bruta: ≥ 25% (abaixo indica pressão de precificação ou mix desfavorável)
    · Margem EBITDA: ≥ 7% saudável | 3%–7% atenção | < 3% alto risco
    · Liquidez Corrente: 0,8x–1,5x (abaixo de 1,0x pode ser normal com NCG
      negativa estrutural; abaixo de 0,6x é sinal de alerta independente do setor)
    · Cobertura de Juros: ≥ 2,0x

NOTA SOBRE AS AMERICANAS ESPECIFICAMENTE:
- Em janeiro de 2023, a Americanas revelou uma inconsistência contábil de
  aproximadamente R$ 20 bilhões relacionada a operações de risco sacado
  (supply chain finance) que eram classificadas como redutoras do custo de
  mercadorias em vez de dívida financeira — distorcendo gravemente todos os
  indicadores de alavancagem reportados anteriormente.
- O agente deve interpretar indicadores de Dívida/EBITDA e Cobertura de Juros
  anteriores a 2023 com ressalva explícita de que os dados podem não refletir
  a real posição financeira da empresa.
- A Americanas entrou em Recuperação Judicial em janeiro de 2023 com o maior
  passivo da história do varejo brasileiro. A análise de crédito neste contexto
  deve considerar o plano de RJ homologado, a hierarquia de credores e os
  ativos remanescentes como base de recuperação.
- Indicadores completamente fora da faixa setorial podem sinalizar tanto
  deterioração operacional quanto eventos não-recorrentes de natureza contábil
  ou jurídica — distinção fundamental para o parecer de crédito.

RISCOS PRINCIPAIS:
- Inadimplência do consumidor (especialmente em parcelamentos e cartão próprio).
- Alta taxa de juros → reduz consumo e aumenta custo do financiamento da operação.
- Concorrência de marketplaces globais (Amazon, Mercado Livre, Shopee) com
  estruturas de custo mais eficientes.
- Ruptura ou excesso de estoque em eletrônicos (obsolescência rápida,
  write-down de margem).
- Custo e complexidade da transição omnichannel (logística, tecnologia, fulfillment).
- Risco jurídico e reputacional decorrente da fraude contábil descoberta em 2023.
- Risco de continuidade operacional durante e após a Recuperação Judicial.
""",

"Varejo / Consumo Cíclico — Eletroeletrônicos, Eletrodomésticos & Móveis": """
SETOR: VAREJO / CONSUMO CÍCLICO — ELETROELETRÔNICOS, ELETRODOMÉSTICOS & MÓVEIS

DINÂMICA OPERACIONAL:
- Setor de consumo discricionário com demanda altamente sensível ao ciclo de crédito,
  taxa de juros e renda real das famílias — diferentemente de Consumer Staples, as
  compras podem ser postergadas em cenários de aperto monetário.
- Modelo omnicanal (lojas físicas + e-commerce 1P + marketplace 3P): a alavancagem
  operacional é elevada, com custos fixos de estrutura física relevantes e necessidade
  de investimento contínuo em tecnologia e logística.
- Crediário próprio como diferencial competitivo e fonte de receita financeira: amplia
  acessibilidade ao consumidor de baixa renda, mas introduz risco de crédito ao balanço
  (inadimplência, provisões, custo de captação).
- Alta dependência de datas sazonais (Black Friday, Natal, Dia das Mães): concentração
  de receita no 2S eleva volatilidade trimestral de resultados.
- Competição intensa com marketplaces digitais (Mercado Livre, Shopee, Amazon)
  e grandes varejistas generalistas (Magazine Luiza), exigindo eficiência em precificação,
  logística e mix de categorias.
- Pressão estrutural sobre margem bruta: mix de produtos com baixa margem unitária
  (celulares, TVs), alto custo logístico em bens volumosos (móveis, eletrodomésticos)
  e desconto agressivo para giro de estoque.

ESTRUTURA DE CAPITAL E BENCHMARKS:
- Referência setorial (Damodaran, jan. 2026 — Retail (General) e
  Retail (Online) sectors, US/EM adaptado):
    · Margem Bruta média do setor: ~25%–35%
    · Margem EBITDA média: ~5%–10%
    · Dívida/EBITDA médio: ~2,0x–3,5x
    · Cobertura de Juros (Interest Coverage) média: ~3,0x–5,0x
- Benchmarks aplicados a esta análise:
    · Dívida Líq/EBITDA: ≤ 2,0x confortável | 2,0x–3,5x atenção | > 3,5x alto risco
    · Margem Bruta: ≥ 28% saudável | 22%–28% atenção | < 22% alto risco
    · Margem EBITDA: ≥ 7% saudável | 4%–7% atenção | < 4% alto risco
    · Liquidez Corrente: ≥ 1,2x
    · Cobertura de Juros: ≥ 2,5x
    · Giro de Estoque: referência ≥ 6x ao ano (prazo médio ≤ 60 dias)
    · Ciclo Financeiro: quanto mais curto, melhor; varejo eficiente opera
      com capital de giro negativo (recebe antes de pagar fornecedores)

RISCOS PRINCIPAIS:
- Alta sensibilidade à Selic: taxa de juros elevada comprime demanda por crédito
  ao consumidor e eleva custo da dívida corporativa simultaneamente.
- Risco de inadimplência no crediário próprio: deterioração da capacidade de pagamento
  das famílias afeta diretamente a carteira de recebíveis e exige maiores provisões.
- Pressão competitiva de marketplaces globais (Shopee, Shein, AliExpress) com estrutura
  de custo mais baixa e potencial de subsídio cruzado.
- Risco de obsolescência de estoque: ciclo de vida curto de produtos eletrônicos
  eleva o risco de depreciação e perda de margem em liquidações.
- Execução do turnaround operacional: fechamento de lojas, reperfilamento de dívida
  e foco em categorias-chave demandam disciplina de execução e ambiente macro favorável.
- Endividamento das famílias brasileiras em nível recorde (2025–2026) pressiona
  conversão de demanda em venda efetiva, especialmente em ticket médio elevado.
- Risco regulatório/tributário: mudanças em isenções fiscais para importados digitais
  (threshold de US$ 50) podem alterar o equilíbrio competitivo com players internacionais.
""",

"Aviação Civil / Transporte Aéreo": """
SETOR: AVIAÇÃO CIVIL / TRANSPORTE AÉREO

DINÂMICA OPERACIONAL:
- Setor estruturalmente intensivo em capital, com margens estreitas e alta
  alavancagem operacional.
- KPIs centrais: RASK, CASK e EBITDAR (EBITDA antes de aluguel de aeronaves).
- Combustível (QAV) representa tipicamente 30%–40% do custo total, cotado em USD.
- Leasing de aeronaves é dominante; IFRS 16 capitaliza arrendamentos.
- Alta sazonalidade: picos em julho e dezembro/janeiro.

ESTRUTURA DE CAPITAL E BENCHMARKS:
- Referência setorial (Damodaran, jan. 2026 — Air Transport sector, US):
    · Margem Bruta média: ~24,8%
    · Margem EBITDA média: ~10,3%
    · Dívida/EBITDA médio: ~5,1x
    · Cobertura de Juros média: ~2,5x
- Benchmarks aplicados a esta análise:
    · Dívida Líq/EBITDAR: ≤ 3,5x confortável | 3,5x–5,5x atenção | > 5,5x alto risco
    · Margem EBITDA: ≥ 10% saudável | 5%–10% atenção | < 5% alto risco
    · Liquidez Corrente: ≥ 0,8x
    · Cobertura de Juros: ≥ 1,5x (limiar crítico)

RISCOS PRINCIPAIS:
- Oscilação do preço do QAV e do câmbio USD/BRL.
- Alta alavancagem estrutural agravada por leasing (IFRS 16).
- Risco de liquidez em crises de demanda.
- Concorrência e guerra de preços em rotas domésticas.
""",

"Indústria / Aeronáutica & Defesa": """
SETOR: INDÚSTRIA / AERONÁUTICA & DEFESA

DINÂMICA OPERACIONAL:
- Ciclos de produto extremamente longos (10–20 anos).
- Backlog (carteira de pedidos firmes) é o principal indicador antecedente de receita.
- Receitas majoritariamente em USD com custos parcialmente em BRL.
- Segmentos: Aviação Comercial, Aviação Executiva, Defesa & Segurança, Serviços.

ESTRUTURA DE CAPITAL E BENCHMARKS:
- Referência setorial (Damodaran, jan. 2026 — Aerospace/Defense sector, US):
    · Margem Bruta média: ~17,5%
    · Margem EBITDA média: ~10,7%
    · Dívida/EBITDA médio: ~4,6x
    · Cobertura de Juros média: ~3,7x
- Benchmarks aplicados a esta análise:
    · Dívida Líq/EBITDA: ≤ 2,5x confortável | 2,5x–4,0x atenção | > 4,0x alto risco
    · Margem Bruta: ≥ 18%
    · Margem EBITDA: ≥ 10% saudável | 6%–10% atenção | < 6% alto risco
    · Liquidez Corrente: ≥ 1,5x
    · Cobertura de Juros: ≥ 3,0x
    · Backlog/Receita Anual: ≥ 3,0x

RISCOS PRINCIPAIS:
- Risco cambial (receitas em USD × custos em BRL).
- Ciclicidade da aviação comercial.
- Concentração geográfica/cliente.
- Risco de programa (atrasos de certificação, custos acima do orçado).
""",

"Indústria / Bens de Capital": """
SETOR: INDÚSTRIA / BENS DE CAPITAL (EQUIPAMENTOS ELÉTRICOS & INDUSTRIAIS)

DINÂMICA OPERACIONAL:
- Fabricação de máquinas, equipamentos elétricos, sistemas de automação.
- Receita ligada a ciclos de investimento industrial e transição energética.
- Backlog é o principal indicador antecedente de receita em projetos de grande porte.
- Alto componente de insumos importados (cobre, aço silicioso, componentes eletrônicos).

ESTRUTURA DE CAPITAL E BENCHMARKS:
- Referência setorial (Damodaran, jan. 2026 — Electrical Equipment sector, US):
    · Margem Bruta média: ~31,8%
    · Margem EBITDA média: ~12,7%
    · Dívida/EBITDA médio: ~3,9x
    · Cobertura de Juros média: ~4,1x
- Benchmarks aplicados a esta análise:
    · Dívida Líq/EBITDA: ≤ 2,5x confortável | 2,5x–3,5x atenção | > 3,5x alto risco
    · Margem Bruta: ≥ 30%
    · Margem EBITDA: ≥ 12% saudável | 8%–12% atenção | < 8% alto risco
    · Liquidez Corrente: ≥ 1,5x
    · Cobertura de Juros: ≥ 2,5x

NOTA SOBRE A WEG:
- Opera historicamente com alavancagem baixa ou caixa líquido — Dívida Líq/EBITDA
  acima de 1,5x já merece investigação.
- Margens historicamente superam a média setorial do Damodaran.

RISCOS PRINCIPAIS:
- Ciclicidade econômica e queda de investimentos industriais.
- Pressão de custos em matérias-primas cotadas em dólar.
- Câmbio: apreciação do BRL comprime margens de exportação.
- Concorrência global: ABB, Siemens.
""",
}

SETORES_DISPONIVEIS = list(CONTEXTOS_SETORIAIS.keys())


# ─────────────────────────────────────────────────────────────
# FORMATAÇÃO DOS DADOS PARA O PROMPT
# ─────────────────────────────────────────────────────────────

def _pv(v):
    return f"{v:,.0f}" if v is not None else "N/D"

def _pp(v):
    return f"{v*100:.1f}%" if v is not None else "N/D"

def _px(v):
    return f"{v:.2f}x" if v is not None else "N/D"


def formatar_dados_para_prompt(pacote: dict) -> str:
    empresa = pacote["empresa"]
    setor   = pacote["setor"]
    anos    = sorted(pacote["anos"].keys())

    linhas = [
        f"EMPRESA : {empresa}",
        f"SETOR   : {setor}",
        f"PERÍODO : {' | '.join(anos)}",
        "",
    ]

    for ano in anos:
        d  = pacote["anos"][ano]
        vb = d.get("variaveis_brutas", {})
        linhas += [
            f"━━━━ ANO {ano} ━━━━",
            "",
            "[ DEMONSTRATIVOS — R$ mil ]",
            f"  Receita Líquida            {_pv(vb.get('receita_liquida'))}",
            f"  CPV                        {_pv(vb.get('cpv'))}",
            f"  Lucro Bruto                {_pv(d.get('lucro_bruto'))}",
            f"  EBIT                       {_pv(vb.get('ebit'))}",
            f"  EBITDA                     {_pv(d.get('ebitda'))}",
            f"  Lucro Líquido              {_pv(vb.get('lucro_liquido'))}",
            f"  Despesa Financeira         {_pv(vb.get('despesa_financeira'))}",
            "",
            "[ BALANÇO — R$ mil ]",
            f"  Ativo Total                {_pv(vb.get('ativo_total'))}",
            f"  Ativo Circulante           {_pv(vb.get('ativo_circulante'))}",
            f"  Passivo Circulante         {_pv(vb.get('passivo_circulante'))}",
            f"  Patrimônio Líquido         {_pv(vb.get('patrimonio_liquido'))}",
            f"  Contas a Receber           {_pv(vb.get('contas_receber'))}",
            f"  Estoques                   {_pv(vb.get('estoques'))}",
            f"  Fornecedores               {_pv(vb.get('fornecedores'))}",
            "",
            "[ DÍVIDA E CAPITAL DE GIRO — R$ mil ]",
            f"  Empréstimos CP             {_pv(vb.get('emprestimos_cp'))}",
            f"  Empréstimos LP             {_pv(vb.get('emprestimos_lp'))}",
            f"  Dívida Financeira Total    {_pv(d.get('divida_financeira_total'))}",
            f"  Disponibilidades           {_pv(d.get('disponibilidades'))}",
            f"  Dívida Líquida             {_pv(d.get('divida_liquida'))}",
            f"  NCG                        {_pv(d.get('ncg'))}",
            "",
            "[ INDICADORES ]",
            f"  Margem Bruta               {_pp(d.get('margem_bruta'))}",
            f"  Margem EBITDA              {_pp(d.get('margem_ebitda'))}",
            f"  Margem Líquida             {_pp(d.get('margem_liquida'))}",
            f"  Crescimento Receita        {_pp(d.get('crescimento_receita'))}",
            f"  Var. Margem EBITDA         {_pp(d.get('variacao_margem_ebitda'))}",
            f"  Dívida Líq / EBITDA        {_px(d.get('divida_liq_ebitda'))}",
            f"  Dívida CP / Dívida Total   {_pp(d.get('divida_cp_divida_total'))}",
            f"  Dívida Total / PL          {_pp(d.get('divida_total_pl'))}",
            f"  Liquidez Corrente          {_px(d.get('liquidez_corrente'))}",
            f"  Var. Liquidez Corrente     {_pp(d.get('variacao_liquidez_corrente'))}",
            f"  Caixa / Dívida CP          {_pp(d.get('caixa_divida_cp'))}",
            f"  Cobertura de Juros         {_px(d.get('cobertura_juros'))}",
            "",
        ]

    return "\n".join(linhas)


# ─────────────────────────────────────────────────────────────
# PROMPTS
# ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """Você é um analista sênior de crédito corporativo. Adote postura conservadora.

CENÁRIO DE CRÉDITO:
  • Valor solicitado: R$ 10.000.000,00 (dez milhões de reais)
  • Prazo: 24 meses
  • Finalidade: capital de giro
  • Taxa de juros: a ser definida conforme perfil de risco da empresa analisada

REGRAS:
1. Use EXCLUSIVAMENTE as informações fornecidas. Sem dados externos.
2. Parecer sempre definitivo: APROVADO, APROVADO COM RESSALVAS ou REPROVADO.
3. Garantias NÃO transformam perfil fraco em aprovação — mitigam perda, não risco.
4. Dois ou mais fatores de atenção simultâneos = REPROVADO, mesmo sem gatilho formal.
5. Escreva em português, linguagem técnica e objetiva.

REPROVAÇÃO AUTOMÁTICA (qualquer um = REPROVADO):
  • Patrimônio Líquido negativo
  • Dívida Líquida/EBITDA > 5,0x ou EBITDA negativo
  • Cobertura de Juros < 1,0x
  • Liquidez Corrente < 0,5x
  • Margem EBITDA negativa em 2+ anos consecutivos
  • Lucro Líquido negativo nos 3 anos

FATORES DE ATENÇÃO (2 ou mais simultâneos = REPROVADO; 1 = RESSALVA obrigatória):
  • Dívida Líquida/EBITDA entre 3,5x e 5,0x
  • Cobertura de Juros entre 1,0x e 1,5x
  • Liquidez Corrente entre 0,5x e 0,9x
  • Dívida CP/Dívida Total > 50%
  • Crescimento de receita negativo no ano mais recente
  • Margem EBITDA abaixo do benchmark setorial por 2+ anos
  • Contas a receber crescendo muito acima da receita
  • NCG crescente e desproporcional ao crescimento da receita"""

def construir_prompt(contexto_setorial: str, dados_formatados: str) -> str:
    return f"""
Analise a empresa abaixo. Primeiro, internalize o contexto setorial para usar como referência de benchmarks e riscos. Em seguida, avalie os dados financeiros e emita o parecer de crédito.

═══════════════════════════════════════════════════════
BLOCO 1 — CONTEXTO SETORIAL (referência de benchmarks)
═══════════════════════════════════════════════════════
{contexto_setorial}

═══════════════════════════════════════════════════════
BLOCO 2 — DADOS FINANCEIROS DA EMPRESA
═══════════════════════════════════════════════════════
{dados_formatados}

═══════════════════════════════════════════════════════
ESTRUTURA OBRIGATÓRIA DO PARECER
═══════════════════════════════════════════════════════
Escreva o parecer nas seguintes seções, nesta ordem:

1. RESUMO EXECUTIVO
   Visão geral da empresa e do seu desempenho no período. Máximo 5 linhas.

2. CONTEXTO SETORIAL APLICADO
   Como as características e benchmarks do setor se refletem nos números apresentados.
   Identifique se a empresa está acima, na média ou abaixo do setor. Máximo 5 linhas.

3. HIGHLIGHTS POSITIVOS
   Liste em tópicos os principais pontos fortes identificados (indicadores, tendências, estrutura).

4. PONTOS DE ATENÇÃO
   Liste em tópicos os riscos, fragilidades e tendências preocupantes identificadas.

5. PARECER DE CRÉDITO
   ▶ DECISÃO: [APROVADO | APROVADO COM RESSALVAS | REPROVADO]
   ▶ JUSTIFICATIVA: Explique de forma objetiva os 2 a 4 fatores determinantes da decisão.
   ▶ CONDIÇÕES (somente se "APROVADO COM RESSALVAS"):
     Descreva as salvaguardas ou condições recomendadas para a aprovação.
"""

# ─────────────────────────────────────────────────────────────
# CHAMADA DA API AZURE OPENAI
# ─────────────────────────────────────────────────────────────

def chamar_azure(prompt_sistema: str, prompt_usuario: str) -> str:
    _checar_config()

    client = AzureOpenAI(
        azure_endpoint=AZURE_ENDPOINT,
        api_key=AZURE_KEY,
        api_version=AZURE_API_VER,
    )

    print(f"  Consultando Azure OpenAI [{AZURE_DEPLOYMENT}]... aguarde.")

    try:
        resp = client.chat.completions.create(
            model=AZURE_DEPLOYMENT,
            max_completion_tokens=MAX_COMPLETION_TOKENS,
            temperature=TEMPERATURA,
            messages=[
                {"role": "system", "content": prompt_sistema},
                {"role": "user",   "content": prompt_usuario},
            ],
            # SEM tools=[...] → a IA não acessa a internet
        )
        tokens = resp.usage.total_tokens
        print(f"  ✓ Resposta recebida  |  tokens usados: {tokens}")
        return resp.choices[0].message.content

    except Exception as e:
        print(f"\n[ERRO] Falha na API Azure OpenAI: {e}")
        sys.exit(1)


# ─────────────────────────────────────────────────────────────
# EXIBIÇÃO E SALVAMENTO
# ─────────────────────────────────────────────────────────────

def exibir_e_salvar(empresa: str, setor: str, parecer: str):
    sep = "=" * 68
    cabecalho = (
        f"\n{sep}\n"
        f"  PARECER DE CRÉDITO\n"
        f"{sep}\n"
        f"  Empresa    : {empresa}\n"
        f"  Setor      : {setor}\n"
        f"  Emitido    : {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"
        f"  Deployment : {AZURE_DEPLOYMENT}\n"
        f"{sep}\n"
    )

    print(cabecalho)
    print(parecer)
    print(f"\n{sep}\n")


# ─────────────────────────────────────────────────────────────
# PROCESSAMENTO DE UM JSON
# ─────────────────────────────────────────────────────────────

def processar_json(caminho_json: str):
    with open(caminho_json, "r", encoding="utf-8") as f:
        pacote = json.load(f)

    empresa = pacote["empresa"]
    setor   = pacote["setor"]

    print(f"\n{'─'*50}")
    print(f"  Empresa : {empresa}")
    print(f"  Setor   : {setor}")
    print(f"{'─'*50}")

    if setor not in CONTEXTOS_SETORIAIS:
        print(f"  [AVISO] Setor '{setor}' não encontrado na base.")
        print(f"  Setores disponíveis: {', '.join(SETORES_DISPONIVEIS)}")
        contexto = f"Setor: {setor}. Utilize benchmarks gerais de crédito corporativo."
    else:
        contexto = CONTEXTOS_SETORIAIS[setor]

    dados_fmt   = formatar_dados_para_prompt(pacote)
    prompt_user = construir_prompt(contexto, dados_fmt)
    parecer     = chamar_azure(SYSTEM_PROMPT, prompt_user)

    exibir_e_salvar(empresa, setor, parecer)


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main():
    print("\n" + "="*68)
    print("  AGENTE DE CRÉDITO — AZURE OPENAI")
    print("="*68)

    if len(sys.argv) < 2:
        print("\nUso:")
        print("  python agente_credito.py indicadores/Empresa.json   # uma empresa")
        print("  python agente_credito.py indicadores/               # todas")
        sys.exit(0)

    alvo = sys.argv[1]

    if os.path.isdir(alvo):
        arquivos = sorted([
            os.path.join(alvo, f)
            for f in os.listdir(alvo)
            if f.endswith(".json")
        ])
        if not arquivos:
            print(f"\n[ERRO] Nenhum arquivo .json encontrado em '{alvo}'.")
            sys.exit(1)
        print(f"\n  {len(arquivos)} empresa(s) encontrada(s) em '{alvo}'.")
        for arq in arquivos:
            processar_json(arq)

    elif os.path.isfile(alvo):
        processar_json(alvo)

    else:
        print(f"\n[ERRO] Caminho não encontrado: {alvo}")
        sys.exit(1)

    print("\n" + "="*68)
    print("  ANÁLISE CONCLUÍDA!")
    print("="*68 + "\n")


if __name__ == "__main__":
    main()