# Guia de campo — comparar documentos, não operar a instalação

## Ficha opcional para levantamento documental

Para um pedido de acesso ou de releitura, comece pelo [guia do portal](portal.md). O procedimento abaixo é uma transcrição manual, não uma alternativa equivalente ao acesso operacional.

A skill não recebe login nem se conecta ao painel. Se o integrador já tem acesso autorizado, ele pode abrir a interface oficial que utiliza normalmente, entrar **fora do chat** e conferir o sistema selecionado antes da leitura. No painel de configuração, consulte os ambientes e dispositivos cadastrados; para cada HomePad em escopo, confronte a face com o mapeamento do módulo e anote separadamente as listas atuais de clique e pressão longa. Se a interface não mostrar um vínculo, registre a lacuna. Não use comandos de teste, não acione cargas nem salve mudanças durante o levantamento. Use somente os campos necessários da ficha abaixo; nenhum acesso à conta passa para o agente. Para revisar uma mudança feita posteriormente pelo responsável, use uma nova leitura identificada, não a proposta original.

## Comece com um ambiente, mesmo sem software

Escolha uma central e um ambiente por onde começar. Crie uma legenda privada com apelidos estáveis para ambientes, teclados, módulos, dispositivos e fontes. Em instalações com mais de uma central, separe as fichas: “entrada 2” de um módulo não é a mesma entrada da outra central. Não use identificadores de autenticação como apelidos.

| O que registrar | Fonte que responde | Conclusão que a fonte **não** permite |
|---|---|---|
| Ambiente e face do teclado, orientação, posições e ícones | Desenho de personalização ou anotação presencial datada | Uma tecla desenhada não comprova a ligação instalada. |
| Botão → módulo/entrada | Topologia identificada, com revisão ou confirmação de campo | Não preencha lacunas seguindo a numeração das entradas. |
| Módulo/entrada + gesto → lista ordenada | Registro da configuração existente fornecido pelo integrador | Estado cadastrado não prova resposta de uma carga. |
| Dispositivo, ambiente atendido e tipo de comando | Cadastro e mapa de circuitos do integrador | Um atuador de motor pode usar mais de uma saída; porta de controle remoto não é borne elétrico. |
| Resultado desejado por gesto | Decisão explícita do responsável, com data e escopo | Não derive intenção de um ícone, de um uso anterior ou de uma configuração padrão. |

Se as fontes discordam, registre os dois fatos e isole a associação. Para documentação **as-built**, pare no registrado: entrada habilitada com lista vazia, desabilitada e não documentada são três situações distintas; nenhuma significa “livre em campo”. Na ficha compacta abaixo só se representam eventos informados, não o cadastro de habilitação. Guarde essa distinção na fonte externa.

**Ficha de trabalho manual:** `ambiente | teclado | posição | botão | módulo/entrada | gesto | lista observada | lista pretendida | evidência | pendência`. Mantenha a ordem da face no desenho; registre clique e pressão longa em linhas separadas. Trace de volta cada ação até seu dispositivo. Se o ponto da planta, a carga no quadro ou a porta de controle não estiverem documentados, deixe a associação em aberto. Para paralelos confirmados, mostre as duas faces na matriz física e uma entrada por gesto na lógica, anotando a evidência da equivalência. Sem confirmação, não consolide.

### Duas decisões comuns

- **Iluminação:** identifique o circuito e o ambiente pelo cadastro; circuitos principal e secundário não são intercambiáveis. Se a intenção é desligar um conjunto, alternar não equivale a desligar: uma carga já desligada poderia ligar. Não inclua cargas técnicas, de segurança ou de outro ambiente por proximidade. Não prometa dimerização por gesto sem capacidade documentada.
- **Cortina/persiana:** documente separadamente dispositivo, gesto, movimento pretendido e parada. “Abrir no clique” não implica “fechar na pressão longa”. Duas saídas associadas a um motor não são dois dispositivos independentes. Sentido, curso e parada em campo permanecem não verificados. Para climatização ou mídia, distinga comando discreto de alternância; comando ausente é dependência, não equivalência presumida.

## Preparar o CSV local

Este é um formato de **transcrição próprio da skill**. Não é arquivo nativo da central, backup, plano importável nem interface do fabricante. O integrador seleciona evidências que já tem autorização de usar. Faça uma cópia minimizada **fora da pasta da skill**, em diretório local privado. Guarde separadamente a correspondência entre os apelidos e as fontes com sua revisão/data. Não entregue documentos originais, nomes, fotos, números de série, endereços de rede, dados de cliente ou credenciais a modelos. Nem os apelidos tornam o relatório automaticamente anônimo.

Use CSV UTF-8 (BOM opcional), separador `;`, até 1 MiB. Uma linha de dados por tecla física e gesto **informado**, sem texto livre, colunas extras, campos vazios ou linhas em branco. Copie o cabeçalho exatamente:

```csv
area;keypad;position;button;module;input;event;icon;before;intended;source;decision
```

| Campo | Como preencher |
|---|---|
| `area`, `keypad`, `module` | Ambiente físico do teclado `A1`, teclado `K1`, módulo `M1` etc. Use `?` para ambiente/módulo desconhecido; o teclado precisa de apelido estável. Não atribua o ambiente da carga pela localização da tecla. |
| `position`, `button`, `input` | Posição na face conforme a legenda do desenho, número do botão e índice de entrada no módulo, respectivamente. Posição ou entrada desconhecida: `?`. Não renumere botões para remover uma duplicata. Se não há como distinguir sequer o botão, deixe a pendência na ficha manual. |
| `event`, `icon` | `click` ou `hold`. Ícone: `light`, `shade`, `climate`, `media`, `scene`, `power`, `other` ou `?`. Esses rótulos não criam cenas ou comandos. |
| `before` | Lista **completa** informada para esse gesto, na ordem original, por exemplo `D1:OFF\|D2:OFF`. `-` = lista confirmada vazia; `?` = desconhecida ou não representável. |
| `intended` | Mesma notação. `?` = sem intenção fornecida (inclusive em as-built); `-` = intenção explícita de deixar o evento sem ações, **não** “sem informação”. |
| `source`, `decision` | `F1`, `F2` etc. apontam à fonte do levantamento e à fonte da intenção, respectivamente. A primeira é obrigatória; a segunda pode ser `?`. Uma referência pode identificar um conjunto de evidências no índice privado. O helper não abre nem verifica a fonte. |

Números e sufixos dos apelidos: 1 a 9999, sem zeros à esquerda. Dispositivo é `D` seguido de um desses números. Separe ações por `|`, sem espaços; não deduplique nem reordene. Vocabulário descritivo: `ON`, `OFF`, `TOGGLE`, `OPEN`, `CLOSE`, `STOP`, `PLAY`, `PAUSE`, `RESUME`. Não são instruções executáveis. Se uma sequência incluir função fora do vocabulário (por exemplo, um nível específico), **não descarte só aquela ação**: use `?` para a lista inteira e descreva a limitação no relatório privado. Falta do gesto complementar na ficha não significa lista vazia.

## Ler o relatório

Execute o [helper](../scripts/field_report.py) localmente, conforme os caminhos na [skill](../SKILL.md). Ele só escreve JSON em stdout; não atualiza a ficha. O modo `--example` usa a [ficha fictícia](../examples/survey.csv). O modo com caminho descreve os registros daquele arquivo, sem constatar sua origem real. Não misture fontes para fechar totais. Se a estrutura ou um valor não couber no contrato, a saída de erro tem código 2 e não há relatório parcial.

- `inventory` conta só as linhas fornecidas: áreas, módulos, teclados, botões distintos e endereços lógicos conhecidos. `referenced_devices` inclui menções tanto no observado como na intenção, **não** é cadastro verificado. `records` mantém as linhas originais e a ordem; `record: 1` é a primeira linha de dados após o cabeçalho.
- `replace`, `create` e `remove` são diferenças entre listas transcritas, nunca operações executadas ou liberadas. `preserved_records` agrupa `preserve` (sem pedido de mudança) e `maintain` (listas iguais em conteúdo e ordem). O gesto complementar só é comparado se foi informado.
- `pending_records` bloqueia conclusões locais. `shared_input` pede conferência da ligação entre pontos; o helper **não tem campo para autorizar paralelos**. `duplicate_gesture`, `position_collision` e `inconsistent_button` pedem cruzar a face e a topologia, não descartar uma das linhas. `unknown_position`, `unmapped_input`, `unknown_before` e `missing_decision_source` indicam a evidência que falta. Uma linha pode ter mais de um motivo. `unreported_gestures` aponta lacunas de cobertura nos botões fornecidos; não prova nem que o gesto existe nem que está desabilitado.
- **Conferência do exemplo:** os registros 1 e 2 ficam preservados. Nos registros 3 e 4, a decisão fictícia F2 pede D2 no clique e na pressão longa; só o primeiro substitui uma ação. Os registros 5 e 6 citam a mesma entrada em faces diferentes e ficam pendentes; no 7 falta a ligação. Isso não bloqueia a comparação dos registros 3 e 4. Nenhuma linha foi aplicada.

## Entregar para revisão humana

Informe fonte, data/revisão e recorte; se um desses dados faltar, diga qual. Apresente a matriz por face e gesto, as diferenças com motivo, as linhas preservadas e as pendências. Para cada pendência dê uma pergunta concreta, por exemplo: “Os botões indicados em K2 e K3 estão ligados à mesma entrada de M2? Qual desenho ou registro identificado confirma isso?” Não conte cada ocorrência de conflito como defeito físico. Feche com o que **não** foi coberto: outras centrais, eventos sem fonte, saídas/cargas não identificadas e validação presencial.

Uma comparação posterior exigiria **outra** coleta autorizada, datada e independente: comparar por módulo, entrada, gesto e ordem das ações; conferir também os eventos que deveriam permanecer iguais. Mantenha o “antes” e suas fontes para rastreabilidade. Uma eventual proposta de reversão é uma **nova** decisão, com escopo e revisão próprios, não uma restauração automática. Esta ficha não substitui backup, não comprova persistência e não habilita escrita nem teste físico.
