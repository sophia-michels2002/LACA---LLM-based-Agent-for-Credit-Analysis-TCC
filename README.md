# LACA - LLM-based Agent for Credit Analysis 🤖💳

Este repositório contém o código-fonte do **LACA (LLM-based Agent for Credit Analysis)**, um agente inteligente baseado em Modelos de Linguagem de Grande Escala (LLMs) desenvolvido como Trabalho de Conclusão de Curso (TCC) para o curso de Ciências Econômicas da Universidade Regional de Blumenau (FURB).

[cite_start]Diferente dos modelos preditivos tradicionais focados em *credit scoring* probabilístico, o LACA propõe uma abordagem analítica estruturada. Ele atua na esteira de análise de crédito corporativo gerando pareceres fundamentados e estruturados em linguagem natural, ponderando indicadores fundamentalistas e o contexto econômico-setorial de empresas.

---

## 📌 Funcionalidades e Abordagem Analítica

- **Raciocínio via Chain-of-Thought (CoT):** O agente utiliza a técnica de cadeia de raciocínio para decompor a complexidade da análise financeira em etapas intermediárias de pensamento antes de emitir um parecer final.
- **Lógica Decisória Estruturada ($D(e)$):** O agente avalia as empresas mapeando seu conjunto de indicadores financeiros sob duas grandes restrições:
  - **Critérios de Reprovação Automática ($C_{auto}$):** Filtros heurísticos determinísticos baseados na política de crédito.
  - **Fatores de Atenção ($F_{at}$):** Sinais de alerta financeiros ou operacionais ponderados de forma holística pelo modelo.
  - **XAI (Inteligência Artificial Explicável):** Mitiga o efeito de "caixa preta" ao emitir uma estrutura obrigatória de parecer contendo: Resumo Executivo, Contexto Setorial Aplicado, *Highlights* Positivos, Pontos de Atenção e Parecer Final de Crédito (Aprovado, Aprovado com Ressalvas ou Reprovado) acompanhado de justificativas explícitas.

---

## 🏗️ Arquitetura Tecnológica e Pipeline

A arquitetura de software implementada é dividida em um pipeline de dados composto por três scripts independentes em Python:

1. **Script de Processamento de Indicadores:** Utiliza a biblioteca `Pandas` para fazer a ingestão dos dados financeiros brutos extraídos da CVM e calcular de forma automatizada as 12 variáveis quantitativas.
2. **Script do LACA:** Gerencia o *System Prompt*, estrutura a lógica de *Chain-of-Thought* e orquestra as chamadas de API para o modelo de linguagem.
3. **Script de Tratamento e Formatação:** Realiza o *parsing* e ajuste das estruturas de arquivos JSON, padronizando visualmente as saídas para a etapa de validação.

### Hiperparâmetros do Agente
- **Modelo Base:** OpenAI ChatGPT versão 5.4 (chamada via API).
- **Temperatura:** `0.2` (Garante maior determinismo, reprodutibilidade e aderência técnica).
- **Limite de Saída:** Máximo de `2.800 tokens` (Assegura profundidade analítica sem perda de coerência).

---

## 📊 Matriz de Variáveis Analisadas

O LACA foi instruído a processar informações multidimensionais para cada empresa, divididas entre aspectos quantitativos e qualitativos:

| Categoria | Variável | [cite_start]Função Analítica  |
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
