# HomeManager AI

[English](README.en.md)

O HomeManager AI é uma skill gratuita e de código aberto para integradores que trabalham com o HomeManager. Com ela, você pede em português ao seu agente de IA — **Codex CLI**, **Claude Code** ou **Hermes Agent** — que consulte, programe, personalize, diagnostique e documente o **seu** sistema pela interface oficial. O trabalho acontece num navegador aberto no seu computador, com o **seu** login, e nenhuma alteração é feita sem que você a autorize no navegador.

> **Versão 0.1.0 experimental.** A instalação e a confirmação de alterações foram testadas. A programação em sistemas HomeManager reais **ainda não foi validada** nesta versão: confira sempre o resultado no sistema e no local. Veja [O que já foi validado](#o-que-já-foi-validado).

## O que a skill faz

- **Consultar:** lê as telas e os relatórios do sistema e resume ambientes, módulos, dispositivos, HomePads, teclas e eventos.
- **Programar:** prepara e executa a programação de teclas (clique, pressão longa) pelos editores oficiais.
- **Personalizar:** ajusta funções, nomes e ícones de teclas.
- **Diagnosticar:** procura conflitos, entradas compartilhadas e teclas sem função.
- **Documentar:** gera tabelas técnicas com HomePads, teclas, ambientes, funções e eventos.
- **Verificar:** compara a leitura de antes com a de depois e aponta o que mudou e o que foi preservado.

## Antes de começar (uma vez)

1. **Um computador com tela:** macOS ou Linux com ambiente gráfico. Servidores e VPS sem tela normalmente não abrem o navegador protegido (veja [Se o navegador não abrir](#se-o-navegador-não-abrir)). Windows não é suportado nesta versão.
2. **Um dos agentes instalado e com login feito:** [Codex CLI](https://github.com/openai/codex), [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) ou [Hermes Agent](https://hermes-agent.nousresearch.com/docs).
3. **Python 3.10 ou mais novo:**
   - **macOS:** baixe e instale pelo site [python.org/downloads](https://www.python.org/downloads/). O `curl` já vem no macOS.
   - **Ubuntu/Debian:** abra o Terminal e execute:

```sh
sudo apt update && sudo apt install -y curl python3 python3-venv
```

   Para conferir a versão, execute `python3 --version`.
4. **Internet** para baixar a skill e o navegador (cerca de 200 MB na primeira vez).

Não é preciso conta no GitHub, baixar o repositório nem configurar Python.

## 1. Instalar

Abra o Terminal, copie o comando do seu agente, cole e pressione Enter. O mesmo comando pode ser repetido quantas vezes quiser: ele confere os arquivos e não duplica nada.

### Codex CLI

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

O comando baixa exatamente esta versão, confere a impressão digital (SHA-256) do instalador antes de executá-lo e confere cada arquivo da skill. Depois coloca a skill na pasta do agente e prepara o navegador em `~/.homemanager-ai`. No final, ele mostra:

- `installed: ...` ou `unchanged: ...` — a skill está instalada.
- `browser ready: ...` — o navegador está pronto. Siga para o passo 2.
- `browser setup incomplete: ...` — a skill foi instalada, mas o navegador não abriu. Veja [Se o navegador não abrir](#se-o-navegador-não-abrir).

## 2. Entrar no HomeManager (uma vez)

Execute o comando do seu agente:

**Codex CLI**

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

**Claude Code**

```sh
python3 -ISB "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

**Hermes Agent**

```sh
python3 -ISB "${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

1. Uma janela do navegador se abre com a página "HomeManager AI".
2. Na barra de endereços, digite o endereço do HomeManager que você já usa e entre com o **seu** usuário, senha e segundo fator, se houver.
3. Quando o seu sistema aparecer, volte ao Terminal e pressione **Enter**. O navegador fecha e **a sessão fica salva** para o agente usar.

Faça isso uma vez. A sessão vale para os três agentes. Se ela expirar ou o HomeManager pedir login de novo, o agente avisará: basta repetir este passo.

Nunca digite a sua senha no chat do agente. A skill nunca pede senha, e os campos de senha e de código de verificação nunca são preenchidos por ela.

## 3. Começar a trabalhar

Abra o Terminal e inicie o seu agente. Se ele já estava aberto durante a instalação, feche e abra de novo.

| Agente | Comando |
|---|---|
| Codex CLI | `codex` |
| Claude Code | `claude` |
| Hermes Agent | `hermes` |

Na primeira mensagem, diga qual skill usar e o endereço do seu HomeManager:

> Use a skill homemanager-ai. O endereço do meu HomeManager é https://SEU-ENDERECO. Liste os sistemas e os ambientes que você consegue ver. Não altere nada.

O agente vai pedir permissão para executar os comandos da skill (abrir páginas, ler telas). Aprove. Para alterações, a autorização final é sempre a do navegador (passo 4).

### Exemplos de pedidos

Copie e cole no seu agente:

> **Inventário:** Utilize a skill HomeManager AI para acessar meu sistema e levantar os ambientes, módulos, dispositivos e HomePads disponíveis.

> **Programação:** Prepare a programação do botão 4 do HomePad da sala para abrir a cortina com um clique e interromper o movimento com uma pressão longa.

> **Personalização:** Analise as teclas do HomePad da suíte e personalize suas funções e ícones conforme minhas instruções.

> **Diagnóstico:** Identifique conflitos de programação, entradas compartilhadas e teclas sem funções definidas.

> **Documentação:** Gere uma tabela técnica com os HomePads, suas teclas, ambientes, funções e eventos programados.

> **Verificação:** Compare a programação anterior com a atual e identifique as alterações realizadas e os eventos preservados.

Estas são as capacidades pretendidas da versão experimental:

| Pedido | Como a skill faz | Validado em sistema HomeManager real |
|---|---|---|
| Inventário, diagnóstico, documentação | Lê as telas e as tabelas que o HomeManager exibe; o agente organiza o resultado | Não |
| Programação, personalização | Executa cliques, preenchimentos e seleções na interface oficial, só depois da sua confirmação no navegador | Não |
| Verificação | Captura a tabela antes e depois e compara as duas leituras | Não |

O resultado depende do que a interface do seu sistema mostra. Se uma tela, um botão ou um rótulo não for encontrado exatamente, a skill para e avisa, em vez de agir no lugar errado.

## 4. Confirmar as alterações e conferir o resultado

1. Antes de alterar, o agente mostra no chat o plano: o que existe hoje e o que vai mudar.
2. Quando ele executa, o navegador abre uma aba **"HomeManager AI — confirmar alterações"**, com o endereço do sistema e a lista exata dos passos, com os valores.
3. Confira a lista. Clique em **Autorizar alterações** para aplicar ou em **Recusar** para cancelar. Os botões ficam ativos após 1 segundo.
4. Recusar, fechar a aba ou não responder em 3 minutos **não altera nada**.
5. Depois de aplicar, peça ao agente para reler a tela e comparar com o plano, por exemplo: "Compare a programação anterior com a atual".
6. Teste no local. A tela do sistema não comprova o acionamento físico de cargas, cortinas ou dimerização.

Cada pedido, decisão e alteração fica registrado em `~/.homemanager-ai/browser/audit.log`.

## Atualizar

Quando houver uma nova versão, copie o comando de instalação do README dessa versão, na página [Releases](https://github.com/moshe1231/homemanager-ai/releases), e execute. Não há atualização automática.

## Desinstalar

Execute o comando do seu agente:

**Codex CLI**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall codex --ref "$r")
```

**Claude Code**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall claude --ref "$r")
```

**Hermes Agent**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall hermes --ref "$r")
```

O comando remove só a skill. Para apagar também a sessão salva do HomeManager e o navegador da skill (de todos os agentes), execute:

```sh
rm -rf "$HOME/.homemanager-ai"
```

## Se o navegador não abrir

A skill sempre usa a proteção (sandbox) do navegador e não oferece opção para desligá-la. Se o sistema não permitir essa proteção, o navegador não abre e o instalador avisa `browser setup incomplete`. A skill continua instalada, e o mesmo comando de instalação pode ser repetido depois de resolver a causa.

| Situação | O que fazer |
|---|---|
| A mensagem cita Python 3.10 | Instale Python 3.10 ou mais novo (veja [Antes de começar](#antes-de-começar-uma-vez)) e repita o comando de instalação. |
| Ubuntu 23.10 ou mais novo | O Ubuntu bloqueia a proteção de navegadores baixados fora do sistema. Instale o [Google Chrome](https://www.google.com/chrome/) e repita o comando de instalação: ele testa os navegadores encontrados e usa o primeiro que abrir com proteção. |
| Servidor, VPS ou contêiner sem tela | Não suportado. Use a skill num computador com tela. |
| O agente diz que outro navegador está usando o perfil | Feche a janela de login (Enter no Terminal) e peça de novo. |
| O agente diz que não pode abrir o navegador | Aprove o comando quando o agente pedir permissão. Se o agente bloquear o acesso à rede ou a janelas, use a opção dele para permitir esse comando. |

## O que já foi validado

| Item | Situação |
|---|---|
| Instalação, repetição e remoção nos três agentes | Validado, com os comandos deste README, em pastas limpas |
| Confirmação no navegador: clique por script ignorado, recusa e prazo sem efeito, clique real aplica | Validado no macOS, com o navegador protegido, numa página de teste |
| Consulta, programação e personalização em sistema HomeManager real | **Não validado** nesta versão |
| Um agente conduzindo o fluxo completo, de ponta a ponta | **Não validado** |
| Efeito físico das alterações | **Não validado** |

Detalhes técnicos estão nas [notas da versão](docs/RELEASE-v0.1.0.md); você não precisa delas para usar a skill.

## Segurança e limites

- **Credenciais:** o login é sempre seu, feito no navegador. A sessão fica em `~/.homemanager-ai/browser`. Trate essa pasta como uma senha e não a compartilhe.
- **Confirmação:** impede que o agente aprove alterações sozinho. **Não é isolamento absoluto:** um agente com acesso ao Terminal no mesmo usuário do computador poderia, em tese, contornar a skill com outro programa. Use agentes de sua confiança.
- **Abrir páginas** não pede confirmação. A skill orienta o agente a abrir só telas de consulta.
- **A interface pode mudar.** A skill lê a tela em vez de usar endereços internos fixos. Se algo não for encontrado, ela para.
- **Tela não é campo:** uma alteração gravada não comprova o funcionamento físico.

## Licença

Código e documentação próprios sob a [licença MIT](LICENSE.md). Programas, marcas e materiais de terceiros pertencem aos seus titulares ([avisos](skills/homemanager-ai/NOTICE.md)). O HomeManager AI é um projeto independente, sem afiliação nem endosso do fabricante do HomeManager.
