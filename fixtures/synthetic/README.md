# Fixtures sintéticas (BL-110)

Todos os dados deste diretório são **inventados**. Nenhum nome, código, endereço, ligação ou personalização vem de um
sistema real. Os códigos de sistema começam por `SYS-DEMO`, as origens usam o domínio reservado `.invalid` e o
vocabulário de ações (`TOGGLE`, `OPEN`, `LEVEL_50`…) é sintético, diferente do vocabulário do fabricante.

| Arquivo | Conteúdo |
| --- | --- |
| `systems/system-a.json`, `systems/system-b.json` | Inventário e estado inicial gerados por `hermes_homemanager.fixtures.generate_system` (sementes 101 e 202). Regenerar com `python scripts/export_fixtures.py`; os testes verificam que o arquivo é idêntico ao gerado |
| `topologies/system-a-topology.csv` | Topologia de teclados com erros intencionais E1–E6 |
| `topologies/system-b-topology.csv` | Topologia limpa com um erro intencional E7 |
| `customizations/system-a-keypads.json` | Personalizações de teclados de 4 e 6 teclas, com uma ordem física diferente da numeração lógica |

## Erros intencionais

| ID | Arquivo | Erro | O que o engine (SP04) deve fazer |
| --- | --- | --- | --- |
| E1 | system-a-topology | Dois teclados ligados às mesmas entradas (`KP-SALA-1` e `KP-SALA-2`, botões 1–2) | Reconhecer como paralelo **ou** erro e exigir decisão; não decidir sozinho |
| E2 | system-a-topology | Botão 2 repetido no mesmo teclado | Divergência; nunca correção silenciosa |
| E3 | system-a-topology | Botão 3 ausente (salto de numeração) | Divergência |
| E4 | system-a-topology | Mesma entrada em ambientes diferentes com funções incompatíveis | Conflito → `FIELD_PENDING`, sem bloquear o resto |
| E5 | system-a-topology | Módulo inexistente no inventário | Rejeitar a linha |
| E6 | system-a-topology | Entrada fora da faixa do módulo | Rejeitar a linha |
| E7 | system-b-topology | Teclado sem ligação informada | Pendência de campo |
| — | system-a-keypads | `KP-SUITE-A` com ordem física 1,3,2,4 | Matriz física usa a ordem física, não a numeração |
| — | systems/* | ~15% das entradas sem ação; defaults de fábrica (entrada n → dispositivo n, `TOGGLE`, só clique) | Defaults são estado inicial, não decisão de projeto |

A leitura dessas topologias é tarefa da SP04 (BL-401/BL-402). Na SP01 os testes verificam apenas que os arquivos
existem, são sintéticos, passam no gate de sanitização e contêm os erros documentados acima.
