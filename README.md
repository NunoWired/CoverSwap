CoverSwap
=========

Aplicativo para Batocera / Knulli que troca as capas dos seus jogos pelas capas do
[iiDB](https://iidb.iisu.network), usando a sua própria chave do iiDB.

- Identifica cada jogo pelo `<md5>` que o scraper do Batocera já gravou no `gamelist.xml`
  (e pelo nome, quando o hash não é conhecido).
- Grava a capa nova no mesmo arquivo do `<thumbnail>`, com o mesmo nome e formato:
  o `gamelist.xml` não é alterado.
- Guarda as capas originais em `images/.originais-coverswap/` de cada sistema; a opção
  **Desfazer** coloca todas de volta.
- Cola a moldura do sistema (platform_border do iiDB) por cima de cada capa e
  recorta a capa no formato da moldura (os cantos quadrados não ficam para
  fora da curva); a moldura é baixada uma vez por sistema e guardada em
  `molduras/`. A opção **Molduras** em Configurações liga/desliga (padrão:
  ligado). Sistemas sem moldura no iiDB ficam só com a capa.
- Lembra o que já baixou (`cache.json`): rodar de novo só busca o que mudou.
- Jogos que o iiDB não conhece, ou que ele não tem certeza de qual são, ficam com a capa
  atual e aparecem no `relatorio.txt`.


Instalação
----------

### Pelo menu Ports (recomendado)

Sem SSH e sem terminal, como o PortMaster:

1. Baixe o arquivo `Install.CoverSwap.sh`:
   https://raw.githubusercontent.com/NunoWired/coverswap/main/Install.CoverSwap.sh
2. Copie ele para a pasta compartilhada do aparelho no computador
   (`\\KNULLI\share` no Windows), pasta `roms/ports/` — no aparelho ela é
   `/userdata/roms/ports/`.
3. No aparelho: menu **Start > Configurações de jogos > Atualizar listas de jogos**, para o
   item **Install CoverSwap** aparecer em **Ports**.
4. Abra **Ports > Install CoverSwap** e espere. Ele baixa a versão mais recente do
   CoverSwap do GitHub e instala tudo (é o mesmo instalador do passo abaixo, só
   que sem SSH). No fim, ele mostra o resultado — o que foi instalado
   ou o erro, se alguma coisa falhou — por alguns segundos e fecha sozinho.
   Não precisa apertar nada: num aparelho só com controle não há tecla para
   apertar, e a tela pode nem aparecer durante a instalação (no Trimui ela
   fica preta o tempo todo). O sinal de que deu certo é o item
   **Install CoverSwap** sumir do menu **Ports** (passo 5) e o registro em
   `system/coverswap/install.log`.
5. Depois de instalar com sucesso, o instalador se apaga sozinho: o item
   **Install CoverSwap** some do menu **Ports** depois de atualizar as listas de
   jogos. Para atualizar o CoverSwap depois, use a opção **Atualizar CoverSwap**
   dentro do aplicativo (veja em Uso) — o instalador só é preciso de novo se
   você apagar o aplicativo ou quiser reinstalar do zero.
6. Depois abra **Ports > CoverSwap**. Na primeira vez, o assistente do aplicativo
   pede a sua chave do iiDB e testa a conexão — a chave não é pedida na instalação.

Detalhes:
- O instalador precisa de internet e do repositório público para baixar (o download é
  feito sem login). Se o download ou a instalação falhar, ele mostra o motivo na tela
  final (por alguns segundos) e o instalador **não** se apaga, para você poder rodar de novo.
- Tudo o que o instalador faz fica registrado em `system/coverswap/install.log`
  (na pasta compartilhada, pasta `system/coverswap/`). Se alguma coisa der errado,
  esse é o arquivo para olhar — ou mandar para quem for ajudar.
- Arquivos copiados pela pasta compartilhada chegam sem o bit executável, e o
  EmulationStation precisa dele para rodar um `.sh` (veja a wiki do Batocera,
  systems:ports). Se o item **Install CoverSwap** não abrir, rode uma vez via SSH:
  `chmod +x /userdata/roms/ports/Install.CoverSwap.sh`. O `CoverSwap.sh` do aplicativo
  é instalado com o bit certo pelo instalador, então o aplicativo em si sempre roda.

### Com o instalador via SSH (alternativa)

1. Baixe o CoverSwap: baixe o ZIP do repositório em
   https://github.com/NunoWired/coverswap (botão verde **Code > Download ZIP**)
   ou clone com `git clone https://github.com/NunoWired/coverswap.git`.
2. Copie a pasta `CoverSwap` para a pasta compartilhada do aparelho no computador
   (`\\KNULLI\share` no Windows) — no aparelho ela aparece como `/userdata/CoverSwap`.
3. Conecte via SSH (usuário `root`, senha `linux`) e rode:

       sh /userdata/CoverSwap/instalar.sh

   (Se a pasta estiver em outro lugar, passe o caminho: `sh instalar.sh /caminho/para/CoverSwap`.)
4. O instalador copia os arquivos para os lugares certos (fazendo backup do que já
   existir como `*.bak`), pergunta a sua chave do iiDB, testa a chave na hora e
   cria o `chave.txt`. Se já existir um `roms/ports/gamelist.xml`, ele mescla o
   bloco do CoverSwap dentro dele sem apagar o resto.
5. No aparelho: menu **Start > Configurações de jogos > Atualizar listas de jogos**, para o
   item aparecer em **Ports**, com capa e logo. (O EmulationStation pode sobrescrever o
   `gamelist.xml` se ele estiver aberto enquanto você instala; se o item não aparecer, atualize
   as listas de novo e reinicie o aparelho.)

### Manual (última alternativa)

1. Crie sua chave do iiDB: entre em [iiSU Accounts](https://accounts.iisu.network) e copie a
   chave da API no seu perfil.
2. Com o aparelho na rede, abra a pasta compartilhada dele no computador
   (`\\KNULLI\share` no Windows) e copie:
   - `coverswap.py` para `system/coverswap/`
   - o conteúdo da pasta `ports/` (`CoverSwap.sh`, `gamelist.xml` e `images/`) para
     `roms/ports/`. Se você já tem um `roms/ports/gamelist.xml`, não substitua: copie só o
     bloco `<game>...</game>` do CoverSwap para dentro dele.
   - as imagens do aplicativo (`ports/images/CoverSwap-thumb.png`,
     `ports/images/CoverSwap-thumb-quadrado.png` e `ports/images/CoverSwap-marquee.png`)
     para `system/coverswap/` (são os originais usados pela opção **Imagem do CoverSwap**
     em Configurações).
3. Em `system/coverswap/`, crie o arquivo `chave.txt` com a sua chave, em uma linha
   (veja `chave.txt.exemplo`).
4. No aparelho: menu **Start > Configurações de jogos > Atualizar listas de jogos**, para o
   item aparecer em **Ports**, com capa e logo. (O EmulationStation pode sobrescrever o
   `gamelist.xml` se ele estiver aberto enquanto você copia; se a capa não aparecer, copie de
   novo e reinicie o aparelho.)

Uso
---
**Ports > CoverSwap.** Direcional para cima e para baixo escolhe; o botão de confirmação (A) escolhe a opção e o botão de voltar (B) volta ou sai.

- **Trocar todas as capas**: troca as capas de todos os sistemas.
- **Simular**: mostra no `relatorio.txt` o que seria trocado, sem trocar nada.
- **Desfazer**: volta todas as capas originais.
- **Escolher sistemas**: mostra os sistemas que têm jogos e deixa marcar quais
  processar no momento (A marca/desmarca, B volta salvando). Sem nada marcado,
  todos os sistemas são processados, como antes.
- **Escolher moldura**: para um sistema, mostra as molduras que o iiDB tem para
  ele, uma por vez (esquerda/direita troca, A confirma, B cancela) e guarda a
  escolhida, uma por sistema. Sem escolha, vale a moldura recomendada. Depois
  de escolher, rode **Trocar todas as capas** para aplicar.
- **Escolher imagem do jogo**: para um sistema, mostra os jogos dele (os que já
  têm uma imagem escolhida levam um ✓); para um jogo, mostra as capas que o
  iiDB tem para ele, uma por vez (esquerda/direita troca, A confirma, B
  cancela). A imagem é aplicada na hora (com a moldura do sistema por cima,
  quando as molduras estão ligadas) e guardada em `cache.json`; o **Trocar
  todas as capas** passa a usar a imagem escolhida.
- **Configurações**: idioma do aplicativo (**Idioma / Language**: English ou Português,
  padrão English), o **Botão de voltar** (aperte o botão que volta em tudo: menus,
  telas de mensagem, e para o download), as **Molduras** (Ligado/Desligado) e a
  **Imagem do CoverSwap** (**Retangular** ou **Quadrada**: a capa mostrada para o
  CoverSwap em Ports — a quadrada tem o formato 1:1 das capas do iiDB; aplicada
  na hora, bastando atualizar as listas de jogos para ver), salvos em
  `config.json` e lembrados na próxima vez que abrir.
- **Atualizar CoverSwap**: verifica no GitHub se há uma versão mais nova (versões
  numeradas, vX.Y.Z — a versão atual aparece no menu principal, embaixo do
  título). A verificação usa a página normal do GitHub
  (`github.com/.../releases/latest`), e não a API do GitHub: a API tem limite
  de 60 consultas por hora sem login e pode devolver 403, bloqueando a
  verificação. Se houver versão nova, mostra a versão e as novidades (quando
  a API responde; sem as novidades, a atualização é oferecida do mesmo
  jeito), e pergunta se quer atualizar (A atualiza, B cancela). A atualização baixa a release, substitui
  o `coverswap.py` (guardando o anterior em `coverswap.py.bak`) e os arquivos
  do aplicativo em `roms/ports/` (`CoverSwap.sh`, `images/`), e também entrega
  as imagens do aplicativo em `system/coverswap/` (`CoverSwap-thumb.png`,
  `CoverSwap-thumb-quadrado.png` e `CoverSwap-marquee.png`), e reinicia o
  aplicativo sozinho. Ela nunca toca no `gamelist.xml`, no `chave.txt`, no
  `config.json`, no `cache.json`, nas `molduras/` nem nas capas originais. Sem
  internet, avisa que não conseguiu verificar. No modo texto (via SSH) não há
  opção de atualização: ela só existe no aplicativo com tela.

Nova versão (como cortar uma release)
-------------------------------------
O aplicativo só reconhece versões numeradas, publicadas como releases no GitHub.
Para cortar uma versão nova (por exemplo, a 1.1.0):

1. Mude a constante `VERSAO` no `coverswap.py` para `'1.1.0'` e mescle o PR
   que traz a mudança.
2. No GitHub, em **Releases > Draft a new release**, crie a tag `v1.1.0`
   (na branch `main`) e escreva nas notas o que mudou, em português simples
   (as primeiras linhas aparecem no aplicativo, na tela de confirmação).
3. Publique a release. Pronto: quem abrir **Atualizar CoverSwap** vai ver a
   versão nova.

A primeira versão é a **1.0.0** (o aplicativo já está estável e o repositório
é público). Enquanto não houver nenhuma release publicada, a opção
**Atualizar CoverSwap** avisa que não conseguiu verificar — é normal.

Durante a troca, o botão de voltar (B) para o processo (o que já foi trocado continua trocado). O aplicativo descobre esse botão no arquivo `es_input.cfg` do EmulationStation; em aparelhos que não têm esse arquivo (como o Trimui Smart Pro com Knulli), defina o botão em **Configurações > Botão de voltar**. Sem botão definido, qualquer botão para o processo.
No fim, reinicie o EmulationStation (**Start > Sair > Reiniciar EmulationStation**): ele
guarda as imagens na memória e só mostra as capas novas depois de reiniciar.

Pelo computador, via SSH, também funciona sem tela:

    python3 /userdata/system/coverswap/coverswap.py --texto            # trocar
    python3 /userdata/system/coverswap/coverswap.py --texto --simular  # simular
    python3 /userdata/system/coverswap/coverswap.py --texto --desfazer # desfazer


Arquivos em `system/coverswap/`
-------------------------------
| Arquivo         | O que é                                                    |
|-----------------|------------------------------------------------------------|
| `chave.txt`     | Sua chave do iiDB. Não compartilhe.                        |
| `coverswap.py.bak` | Backup da versão anterior, feito pela atualização dentro do aplicativo. |
| `CoverSwap-thumb.png` | Capa retangular (600x800) do aplicativo, original guardado aqui. |
| `CoverSwap-thumb-quadrado.png` | Capa quadrada (800x800) do aplicativo, original guardado aqui. |
| `CoverSwap-marquee.png` | Logo (marquee) do aplicativo, original guardado aqui. |
| `cache.json`    | O que já foi baixado e as imagens escolhidas por jogo (apagado pelo Desfazer). |
| `config.json`   | Idioma, botão de voltar, molduras e sistemas/molduras escolhidos. |
| `molduras/`     | Molduras baixadas, uma por sistema (cache).              |
| `relatorio.txt` | Resultado da última execução, jogo a jogo.                 |
| `saida.log`     | Mensagens de erro, se o aplicativo fechar sozinho.         |
| `install.log`   | Registro da última instalação pelo menu Ports (o que foi feito e erros). |


Sobre o iiDB
------------
O aplicativo usa somente a API pública do iiDB, com a chave de cada usuário e dentro dos
limites do plano da conta (quando o iiDB pede para esperar, ele espera). Os termos do iiDB
(seção 8) permitem guardar as artes devolvidas pela API em uma biblioteca pessoal offline.
A chave só é enviada para a API do iiDB, nunca para o servidor das imagens.

A capa e o logo do CoverSwap (`ports/images/`, desenhos em `arte/`) foram feitos para ele:
a capa retangular (`capa.svg`, 600x800) e a quadrada (`capa-quadrada.svg`, 800x800, no
formato das capas do iiDB), e o logo (`logo.svg`, 442x88). O instalador e a atualização
dentro do aplicativo colocam os PNGs em `system/coverswap/`; a opção **Imagem do
CoverSwap** em Configurações escolhe qual capa é mostrada em Ports.

Capas: [iiDB](https://iidb.iisu.network). As artes pertencem aos respectivos donos.
CoverSwap não é feito nem endossado pelo iiSU; "iiDB" e "iiSU" são marcas do iiSU LLC,
citadas aqui só como fonte das capas.
