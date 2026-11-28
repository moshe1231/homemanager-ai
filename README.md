# HomeManager AI

[English](README.en.md) · [Guia de campo](skills/homemanager-ai/references/field-guide.md) · [Capacidades e limites](docs/DISTRIBUICAO-SKILL.md)

A skill ajuda a conferir a programação dos HomePads. Inclui um leitor opcional que o integrador aciona sobre uma tabela já aberta no próprio navegador e uma ferramenta para comparar duas leituras, sem redigitar os dados. **O agente não entra na central, não grava teclas, não salva personalizações e não aciona equipamentos.** O acesso à página é do integrador; a compatibilidade com uma instalação HomeManager não está comprovada. Não é preciso simulador, serviço ou VPS.

## Instalar: copie apenas o comando do seu agente

No computador em que roda o agente, use sua conta normal e um terminal `sh`, Bash ou zsh. É preciso ter `python3` (3.9+), `shasum` e a [CLI do GitHub](https://cli.github.com/). Como o repositório é privado, sua conta GitHub precisa de acesso de leitura; se ainda não entrou, execute `gh auth login --hostname github.com --web` uma vez. Isso autentica **no GitHub**, não no HomeManager. Nunca cole credenciais em um pedido ao agente. Os comandos usam o identificador estável deste repositório, uma revisão fixa e SHA-256 antes de executar o instalador. Não é preciso clonar, instalar pacotes Python nem usar `sudo`.

### Codex CLI

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## Primeira tarefa

Abra uma **nova sessão normal** do seu agente e peça:

> Use a skill homemanager-ai. Quero conferir se mudou apenas o clique da tecla escolhida. Explique como obter duas leituras do mesmo relatório na minha interface autorizada, o que comparar e o que não será possível verificar. Não faça login nem grave nada.

O [guia do portal](skills/homemanager-ai/references/portal.md) explica como usar sua própria conta fora do agente, configurar localmente origem e identidade esperadas, selecionar uma tabela visível e comparar o antes e o depois. O navegador, a extensão e suas capturas devem estar fora do controle do agente. A [comparação com a original](docs/ORIGEM-E-OPERACAO.md) identifica o que não veio para a distribuição e por quê. A [ficha opcional](skills/homemanager-ai/references/field-guide.md) continua disponível para documentação; não é um modo de acesso.

## Atualizar ou desinstalar

- **Repetir:** o mesmo comando confere os arquivos e não reescreve uma instalação íntegra da mesma revisão.
- **Atualizar:** copie o comando do README da nova revisão aprovada para o mesmo agente e perfil. Não altere apenas o SHA: a soma do instalador também está fixada. Não há atualização silenciosa a partir de `main`.
- **Remover:** use o comando da revisão instalada e troque apenas `install codex` por `uninstall codex`, `install claude` por `uninstall claude` ou `install hermes` por `uninstall hermes`. A linha baixa o instalador verificado; se já tiver essa cópia local verificada, a remoção em si funciona offline. O instalador só retira a pasta da skill que reconhece pelo recibo e pelos hashes. Se houver arquivos alterados, estranhos ou transação interrompida, ele para. Não apague a pasta à força. Guarde fichas de trabalho fora dela.

## O que é instalado e o que não é

A [skill](skills/homemanager-ai/SKILL.md), seus guias, leitores locais, arquivos da extensão opcional, exemplo, [avisos](skills/homemanager-ai/NOTICE.md) e recibo. O instalador não adiciona a extensão ao navegador, nem deixa uma sessão aberta. Codex usa `~/.agents/skills`, Claude usa `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills` e Hermes usa `${HERMES_HOME:-$HOME/.hermes}/skills`. Para Hermes em outro computador, o comando pertence ao ambiente do perfil que executa o agente, não ao terminal do cliente de chat. Não edita configurações, permissões existentes, credenciais nem skills de terceiros.

[Compatibilidade por cliente](docs/DISTRIBUICAO-SKILL.md) · [Simulador opcional](docs/QUICK-START.md) · [Paridade funcional](docs/PARIDADE-FUNCIONAL.md) · [Decisão de escopo](docs/adr/0016-skill-nativa.md) · [Licença e avisos](LICENSE.md). Avaliação privada; sem licença aberta concedida e sem endosso do fabricante.
