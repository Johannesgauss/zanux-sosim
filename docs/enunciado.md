# Trabalho de Sistemas Operacionais
*Simulador de Escalonamento*

---

## Objetivos de Aprendizagem

1. Implementar e comparar algoritmos de **escalonamento de processos** em um simulador de eventos discretos.
2. Explorar o impacto de **sobrecargas, deadlines e prioridades** no desempenho do sistema.
3. (Avançado) Entender o princípio de justiça do **escalonador CFS (Completely Fair Scheduler)** do Linux.

---

## Escopo do Trabalho

O aluno (ou grupo de até 4) deverá desenvolver um **simulador de escalonamento de processos** que suporte os algoritmos abaixo, visualize a execução (Gantt) e gere métricas quantitativas.

### Algoritmos obrigatórios

1. **FIFO / FCFS** – First Come, First Served (não preemptivo)
2. **SJF** – Shortest Job First (não preemptivo)
3. **Round-Robin** – quantum fixo (preemptivo)
4. **Prioridades** - Tradicional (preemptivo)
5. **EDF** – Earliest Deadline First (preemptivo)
6. **CFS-Sim** – versão simplificada do *Completely Fair Scheduler* (preemptivo, justo)
7. **Autoral** (Sugestão: baseado em IA)

---

## Entradas do simulador

- Conjunto de processos `P[i]` com atributos:

| Atributo | Descrição |
| :--- | :--- |
| `id` | Identificador único |
| `chegada` | instante de chegada |
| `execução` | tempo total de CPU |
| `prioridade` | inteiro (1 = maior prioridade) |
| `deadline` | instante máximo desejado (absoluto) |
| `Num_paginas` (bônus) | páginas de memória virtual |

Parâmetros globais:

- `quantum` (u.t.) — para os algoritmos preemptivos
- `sobrecarga_contexto` (u.t.) — tempo gasto em cada troca de contexto
- `custo_disco` (u.t.) — atraso em *page fault* (bônus)
- `seed` — garante determinismo para sorteios de página

---

## Regras Gerais de Execução

1. CPU **single-core**.
2. Fila de prontos recebe processos à medida que chegam.
3. Troca de contexto adiciona `sobrecarga_contexto` como CPU ociosa.
4. Caso nenhuma tarefa esteja pronta, o tempo avança até a próxima chegada.
5. Se `termino > deadline`, o processo é marcado como **estourado**.
6. Métricas individuais:
   - `turnaround = termino - chegada`
   - `espera = turnaround - execucao`
7. Métricas globais: médias, throughput, % de CPU ociosa, número de preempções.

---

## Saídas Obrigatórias

- **Gráfico de Gantt:**
  - verde → execução
  - vermelho → sobrecarga de contexto
  - cinza → estouro de deadline
  - linha vertical → deadline absoluto
- **Tabela final:** `chegada`, `execucao`, `deadline`, `prioridade`, `inicio(s)`, `termino`, `espera`, `turnaround`, `deadline_ok?`.
- **Resumo quantitativo:** médias, throughput, % ociosidade, total de trocas de contexto.
- **Modo passo-a-passo** (opcional, p/ demonstração): atraso visual entre eventos.

---

## Algoritmos CFS-SIM

### CFS-Sim — *Completely Fair Scheduler Simplificado*

Versão inspirada no escalonador real do Linux (CFS), com foco em justiça e tempo virtual.

#### Conceito

Cada processo mantém um **tempo virtual** (`vruntime`) que acumula de acordo com o tempo já executado e sua prioridade (*nice*).

$$vruntime_i = vruntime_i + \Delta t \times w(prioridade_i)$$

onde

$$w(prioridade) = 1.25^{(prioridade - 1)}$$

#### Regras

1. Quando um processo chega, `vruntime = tempo_atual`.
2. A cada fatia de CPU ($\Delta t$), o `vruntime` do processo ativo aumenta segundo sua prioridade.
3. O próximo processo a executar é o de **menor `vruntime`**.
4. Se novos processos chegam, entram na estrutura ordenada por `vruntime`.
5. Preempção ocorre quando outro processo tem `vruntime` menor que o atual.
6. **Sem quantum fixo**: o tempo de cada fatia emerge do reequilíbrio entre `vruntime`s.
7. Ao final, métricas iguais às demais políticas.

#### Estrutura sugerida

```python
class Processo:
    id, chegada, execucao, restante, prioridade
    vruntime = 0
```

#### Pseudocódigo resumido

```python
loop:
    adicionar novos processos com vruntime = tempo_atual
    if CPU livre:
        P = min(prontos, key=vruntime)
        executar P por Δt (mínimo entre resto e fatia_granular)
        P.vruntime += Δt * w(P.prioridade)
        if P terminou: remover; else reinserir
```

#### Observações

- O CFS-Sim **não usa filas de prioridade fixas**, mas **balanceia justiça temporal**.
- Representa a ideia de “CPU proporcional” usada no kernel Linux.
- No Gantt, cada processo aparece intercalando execuções curtas e frequentes.
- Faz parte do trabalho estudar/interpretar este código.

---

## Formato de Entrada (JSON) (Opcional ser nesse formato)

```json
{
  "quantum": 2,
  "sobrecarga_contexto": 1,
  "custo_disco": 3,
  "seed": 42,
  "processos": [
    {"id": "P1", "chegada": 0, "execucao": 5, "deadline": 8, "prioridade": 2, "num_paginas": 6},
    {"id": "P2", "chegada": 1, "execucao": 4, "deadline": 12, "prioridade": 1, "num_paginas": 4},
    {"id": "P3", "chegada": 3, "execucao": 6, "deadline": 14, "prioridade": 3, "num_paginas": 3}
  ]
}
```

---

## Linha de Comando (sugerida)

```bash
simso --alg CFS --input casos/caso1.json --gantt out/caso1.png \
      --log out/caso1.log --seed 42 --delay 150
```

---

## Testes Públicos (Opcional ser nesse formato)

### Caso Base (sem memória virtual)

```text
quantum = 2; sobrecarga = 1
P1: chegada=0, execucao=5, deadline=8, prioridade=2
P2: chegada=1, execucao=4, deadline=12, prioridade=1
P3: chegada=3, execucao=2, deadline=20, prioridade=3
```

Publicar Gantt esperado e métricas médias para cada algoritmo (inclusive CFS-Sim).

### Caso com Ociosidade

Processos chegam espaçados → valida tratamento de CPU idle.

### Caso com Memória Virtual (bônus)

Definir `num_paginas` e `custo_disco=3`; demonstrar *page faults* afetando escalonamento.

---

## Avaliação

| Critério | Peso |
| :--- | :--- |
| Correção e fidelidade dos algoritmos | 40 % |
| Visualização (Gantt, legendas, clareza) | 20 % |
| Estrutura e documentação do simulador | 20 % |
| Análise comparativa quantitativa | 20 % |

---

## Entregáveis

1. **Relatório (4-6 páginas)** contendo:
   - design e decisões de implementação;
   - prints de Gantts e tabelas;
   - análise quantitativa dos algoritmos;
   - (bônus) influência da VM nas métricas.
2. **Vídeo de até 6 min** mostrando:
   - execução dos algoritmos;
   - sobrecargas e deadlines visíveis;
   - (opcional) ativação do módulo de memória virtual.
3. **Apresentação com arguição** em data a ser agendada.
