# LACA - LLM-based Agent for Credit Analysis 🤖💳

[cite_start]Este repositório contém o código-fonte do **LACA (LLM-based Agent for Credit Analysis)**, um agente inteligente baseado em Modelos de Linguagem de Grande Escala (LLMs) desenvolvido como Trabalho de Conclusão de Curso (TCC) para o curso de Ciências Econômicas da Universidade Regional de Blumenau (FURB)[cite: 1149, 1177].

[cite_start]Diferente dos modelos preditivos tradicionais focados em *credit scoring* probabilístico, o LACA propõe uma abordagem analítica estruturada[cite: 1130]. [cite_start]Ele atua na esteira de análise de crédito corporativo gerando pareceres fundamentados e estruturados em linguagem natural, ponderando indicadores fundamentalistas e o contexto econômico-setorial de empresas[cite: 1120, 1130].

---

## 📌 Funcionalidades e Abordagem Analítica

- [cite_start]**Raciocínio via Chain-of-Thought (CoT):** O agente utiliza a técnica de cadeia de raciocínio para decompor a complexidade da análise financeira em etapas intermediárias de pensamento antes de emitir um parecer final[cite: 932, 933].
- [cite_start]**Lógica Decisória Estruturada ($D(e)$):** O agente avalia as empresas mapeando seu conjunto de indicadores financeiros sob duas grandes restrições[cite: 947]:
  - [cite_start]**Critérios de Reprovação Automática ($C_{auto}$):** Filtros heurísticos determinísticos baseados na política de crédito[cite: 948, 999].
  - [cite_start]**Fatores de Atenção ($F_{at}$):** Sinais de alerta financeiros ou operacionais ponderados de forma holística pelo modelo[cite: 948, 1027].
- [cite_start]**XAI (Inteligência Artificial Explicável):** Mitiga o efeito de "caixa preta" ao emitir uma estrutura obrigatória de parecer contendo: Resumo Executivo, Contexto Setorial Aplicado, *Highlights* Positivos, Pontos de Atenção e Parecer Final de Crédito (Aprovado, Aprovado com Ressalvas ou Reprovado) acompanhado de justificativas explícitas[cite: 1185].

---

## 🏗️ Arquitetura Tecnológica e Pipeline

[cite_start]A arquitetura de software implementada é dividida em um pipeline de dados composto por três scripts independentes em Python[cite: 950]:

1. [cite_start]**Script de Processamento de Indicadores:** Utiliza a biblioteca `Pandas` para fazer a ingestão dos dados financeiros brutos extraídos da CVM e calcular de forma automatizada as 12 variáveis quantitativas[cite: 950].
2. [cite_start]**Script do LACA:** Gerencia o *System Prompt*, estrutura a lógica de *Chain-of-Thought* e orquestra as chamadas de API para o modelo de linguagem[cite: 951].
3. [cite_start]**Script de Tratamento e Formatação:** Realiza o *parsing* e ajuste das estruturas de arquivos JSON, padronizando visualmente as saídas para a etapa de validação[cite: 952].

### Hiperparâmetros do Agente
- [cite_start]**Modelo Base:** OpenAI ChatGPT versão 5.4 (chamada via API)[cite: 1210, 1211, 1212].
- [cite_start]**Temperatura:** `0.2` (Garante maior determinismo, reprodutibilidade e aderência técnica)[cite: 934].
- [cite_start]**Limite de Saída:** Máximo de `2.800 tokens` (Assegura profundidade analítica sem perda de coerência)[cite: 935].

---

## 📊 Matriz de Variáveis Analisadas

[cite_start]O LACA foi instruído a processar informações multidimensionais para cada empresa, divididas entre aspectos quantitativos e qualitativos[cite: 983, 999]:

| Categoria | Variável | [cite_start]Função Analítica [cite: 985, 986] |
| :--- | :--- | :--- |
| **Rentabilidade & Desempenho** | Margem Bruta, Margem EBITDA e Margem Líquida | Eficiência operacional, geração de caixa e lucratividade final após tributos. |
| **Tendências** | Variação da Receita e Variação da Margem EBITDA | Trajetória temporal de crescimento e evolução da performance do negócio. |
| **Endividamento** | Dívida Líquida / EBITDA, Dívida CP / Dívida Total e Dívida Total / PL | Capacidade de pagamento, concentração de vencimentos e alavancagem financeira. |
| **Liquidez & Cobertura** | Liquidez Corrente, Variação da Liquidez, Caixa / Dívida CP e Cobertura de Juros | Capacidade imediata de honrar obrigações de curto prazo e o serviço da dívida. |
| **Qualitativo & Heurístico** | Análise Econômico-Setorial e Referencial Analítico | Alinhamento com benchmarks de mercado (Damodaran, 2026) e políticas internas. |

---

## 🚀 Como Executar o Projeto

### Pré-requisitos
- Python 3.10+
- Conta e Chave de API da OpenAI

### 1. Clonar e Acessar o Repositório
```bash
git clone [https://github.com/sophia-michels2002/LACA---LLM-based-Agent-for-Credit-Analysis-TCC.git](https://github.com/sophia-michels2002/LACA---LLM-based-Agent-for-Credit-Analysis-TCC.git)
cd LACA---LLM-based-Agent-for-Credit-Analysis-TCC
