#!/usr/bin/env python3
"""CoverSwap: replaces the game covers on a Batocera / Knulli device with the
covers from iiDB (iisu.network), using the user's own iiDB API key.

How it works
  - Reads /userdata/roms/<system>/gamelist.xml. Each game's <md5> (written by
    the Batocera scraper) identifies the ROM; the name is sent too, as a
    fallback when the hash is unknown.
  - Asks iiDB, 25 games per request (POST /api/v1/resolve/batch), for the
    game and its "boxart" in one go.
  - Saves the new cover over the file named in <thumbnail> (same name, same
    format). When a game has no media field yet, the field is written
    into its gamelist entry (1.2.7, with a backup first) — and when
    the app exits it restarts EmulationStation itself (1.2.8, killed
    rather than asked to quit: on a clean exit ES rewrites
    gamelist.xml from memory and would drop the new fields).
  - Before replacing, the original goes to images/.originais-coverswap/, and the
    "Undo" option puts every original back.
  - Remembers what it downloaded (cache.json), so running it again only
    fetches what changed.
  - Language: Settings > Idioma / Language (Português or English), saved in
    config.json next to this file, so it is remembered next time.
  - Back button (B): goes back everywhere — in menus it picks the last
    option (Back, No or Exit), stops a download and goes back on message
    screens; the confirm button (A) selects. Read from es_input.cfg when
    it exists, or set it in Settings > Back button (press the button once);
    saved in config.json. Needed on devices without es_input.cfg, like the
    Trimui Smart Pro with Knulli, whose controls arrive as keyboard keys
    instead of joystick buttons.
  - Frames: the platform border (platform_border from iiDB, one per
    system) is pasted over each cover before saving it, and the cover
    is clipped to the border's shape, so its square corners do not
    stick out past the frame's rounded corners; Settings > Molduras
    switches frames off, and borders are cached in molduras/.
  - Other images: main menu > Baixar imagens downloads one type at a
    time — Covers (boxart), iiSU Box Arts (iisu_boxart, the border
    already baked in, so no frame is downloaded or pasted), Logos
    (logo, over the <marquee> file), Backgrounds (background, banner
    first and hero as a fallback, over the <fanart> file) and
    Screenshots (screenshot, over the <image> file) — and Icons
    (icon, saved to icones/<system>/, named after the game, for
    future theme work; Undo never touches them). A game with no field
    is downloaded too when it has a ROM path (1.2.7): the file goes
    to the path the Batocera/Knulli scraper would use, and the field
    is written into that game's gamelist entry (gamelist.xml is
    backed up first, and only that field is written); a game with
    neither a field nor a ROM path is skipped and listed in
    relatorio.txt. When fields are created, the app restarts
    EmulationStation itself when you exit (killed, so it cannot
    rewrite the gamelist on exit) so it picks the new fields up.
  - Choosing: main menu > Escolher lists the systems with games, to
    pick which ones to process (saved in config.json; all of them
    when nothing is saved). Main menu > Escolher > Escolher moldura
    shows the iiDB frames of a system, to pick one per system (also
    saved in config.json); without a pick, the recommended frame is used.
  - Choosing a cover: main menu > Escolher imagem do jogo picks a
    system, then a game, and shows the game's iiDB cover options, to
    pick one. The pick is applied at once (frame on top when frames
    are on) and saved in cache.json, by game; batch runs use the pick,
    and fall back to the recommended cover if it is gone.
  - Games iiDB is not sure about ("needs_choice") or does not know
    ("not_found") are left alone and listed in relatorio.txt.
  - CoverSwap image: Settings > Imagem do CoverSwap picks the
    rectangular cover (600x800) or the square one (800x800, like the
    iiDB images) shown for CoverSwap itself in Tools; the choice is
    saved in config.json and applied at once (the marquee is kept
    too). The image masters live next to coverswap.py.
  - Resizing: main menu > Aplicar > Reduzir tamanho das capas shrinks
    every *-thumb.png cover larger than 512px down to 512px (same name,
    same PNG format), so browsing the game grid does not stutter on weak
    handhelds while EmulationStation decodes 1000x1000 covers on
    demand. Originals are kept in system/covers-backup/<system>/
    (never overwritten), free space is checked before anything is
    touched, and running it again only shrinks what is new. It
    needs PIL (Pillow); without it, it says so and changes nothing.
    gamelist.xml and the other image types are never touched. The
    way back is Aplicar > Restaurar tamanho original das capas
    (1.2.12): a kept original goes back over its cover only while
    that cover is still shrunk (never over re-downloaded art), and
    restoring consumes the kept copy.
  - Framing: main menu > Aplicar > Emoldurar capas pastes the system's
    frame (rounded corners included) onto a cover already on the
    device — one game cover, every cover of a system, or a loose
    .jpg/.png file picked in a folder browser, choosing which system's
    frame to use. Same composition, name and format as a download
    (.jpg corners come out black, .png keeps them transparent); the
    original is backed up first, so Undo restores it. Covers the app
    already framed are skipped in the whole-system run and warned
    about in the single ones.
  - Updating: Configurações > Atualizar CoverSwap checks the latest
    GitHub release (numbered versions, vX.Y.Z); when there is a newer
    one it downloads the release, replaces coverswap.py and the tools
    files (never the key, settings, cache, frames, originals or
    gamelist.xml) and restarts the app. The current version shows
    under the title on the main menu.
  - Screen: dark Apple-style — near-black background, compact title
    with a green subtitle (main menu only), rounded menu cards (the
    selected one in blue), simple icons, and the cover of the game
    being processed next to the progress bar. Settings screens show
    the menu on the left and the current values in a panel on the
    right, so more options fit on a small screen. On the first run
    (no key-iidb.txt yet), a short wizard explains where to create
    the iiDB key and tests the connection; it never asks for the key
    on the controller.

Usage
  On the device: Tools > CoverSwap (screen and controller, pygame).
  Over SSH:      python3 coverswap.py --texto [--simular | --desfazer | --reduzir]
  Testing:       CAPAS_ROMS=/path/to/roms python3 coverswap.py --texto --simular

The key goes in key-iidb.txt, next to this file (one line). It is only sent to
the iiDB API, never to the image server, and never written anywhere else.

iiDB terms (iisu.network/terms, section 8): API access with the user's own
key, within the published limits; downloaded artwork may be kept for an
offline personal library. Artwork belongs to its respective owners.
"""
import html
import io
import json
import math
import os

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import re
import shutil
import subprocess
import sys
import tarfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

VERSAO = '1.2.13'
PASTA = os.path.dirname(os.path.abspath(__file__))
ROMS = os.environ.get('CAPAS_ROMS', '/userdata/roms')
ARQ_CHAVE = os.path.join(PASTA, 'key-iidb.txt')
ARQ_CHAVE_ANTIGA = os.path.join(PASTA, 'chave.txt')  # old name: read once, then renamed
ARQ_CACHE = os.path.join(PASTA, 'cache.json')
ARQ_CONFIG = os.path.join(PASTA, 'config.json')
ARQ_RELATORIO = os.path.join(PASTA, 'relatorio.txt')
PASTA_MOLDURAS = os.path.join(PASTA, 'molduras')
ARQ_ES_INPUT = os.environ.get('CAPAS_ES_INPUT',
                              '/userdata/system/configs/emulationstation/es_input.cfg')
API = os.environ.get('CAPAS_API', 'https://iidb-api.iisu.network/api/v1')
AGENTE = f'CoverSwap/{VERSAO}'
LOTE = 25                 # most lookups per batch (API limit)
PAUSA = 0.3               # seconds between batches, to stay well under the limits
LADO_MAX = 1000           # covers larger than this (pixels) are scaled down
LADO_CAPA_REDUZIDA = 512  # Aplicar > Reduzir tamanho das capas: shrink to this
ORIGINAIS = '.originais-coverswap'
# The CoverSwap image shown for the app itself in Tools: the
# rectangular cover (600x800, the default) or the square one (800x800,
# like the iiDB images). Settings > Imagem do CoverSwap picks one,
# saved in config.json. The masters live next to coverswap.py (the
# installer and the in-app updater put them there); applying one
# copies it over roms/tools/images/CoverSwap-thumb.png, the file
# <image> and <thumbnail> already point to — gamelist.xml is never
# edited.
IMAGEM_RETANGULAR = 'retangular'
IMAGEM_QUADRADA = 'quadrada'
IMAGENS_APP = ('images/CoverSwap-thumb.png',
               'images/CoverSwap-thumb-quadrado.png',
               'images/CoverSwap-marquee.png')
ARQ_CAPA_RET = os.path.join(PASTA, 'CoverSwap-thumb.png')
ARQ_CAPA_QUAD = os.path.join(PASTA, 'CoverSwap-thumb-quadrado.png')
ARQ_MARQUEE_APP = os.path.join(PASTA, 'CoverSwap-marquee.png')
IMAGEM_THUMB = os.path.join(ROMS, 'tools', 'images', 'CoverSwap-thumb.png')
IMAGEM_MARQUEE = os.path.join(ROMS, 'tools', 'images', 'CoverSwap-marquee.png')
NAO_ACHADO_DIAS = 30      # "not_found" games are not asked again for this long
IGNORAR = {'ports', 'pygame', 'imageviewer', 'recordings', 'library', 'tools', 'emulators', 'mpv'}

# The image types the app can download (main menu > Baixar imagens),
# one menu option per type. Each type maps to an iiDB slot and to the
# gamelist.xml field whose file it replaces — usually the file that
# is already there, with the same name; a game with no field gets the
# file at the scraper's path and the field written into its gamelist
# entry (1.2.7, with backup). 'campo' is the gamelist field (None for icons: they have no field
# and go to icones/<system>/ instead); 'chave' is the key with the
# file's path in the game dict from ler_jogos(). 'moldura' says
# whether the platform border is pasted on top (only covers).
# 'rotulo' is the translation key for the menu label, 'icone' the
# menu icon.
TIPOS = {
    'boxart': {'slot': 'boxart', 'campo': 'thumbnail', 'chave': 'capa', 'moldura': True,
               'rotulo': 'tipo_capas', 'icone': 'trocar'},
    'iisu_boxart': {'slot': 'iisu_boxart', 'campo': 'thumbnail', 'chave': 'capa', 'moldura': False,
                    'rotulo': 'tipo_iisu', 'icone': 'moldura'},
    'logo': {'slot': 'logo', 'campo': 'marquee', 'chave': 'marquee', 'moldura': False,
             'rotulo': 'tipo_logos', 'icone': 'imagem'},
    'background': {'slot': 'background', 'campo': 'fanart', 'chave': 'fanart', 'moldura': False,
                   'rotulo': 'tipo_fundos', 'icone': 'imagem'},
    'screenshot': {'slot': 'screenshot', 'campo': 'image', 'chave': 'image', 'moldura': False,
                   'rotulo': 'tipo_capturas', 'icone': 'imagem'},
    'icon': {'slot': 'icon', 'campo': None, 'chave': None, 'moldura': False,
             'rotulo': 'tipo_icones', 'icone': 'imagem'},
}
ORDEM_TIPOS = ('boxart', 'iisu_boxart', 'logo', 'background', 'screenshot', 'icon')
PASTA_ICONES = os.path.join(PASTA, 'icones')

# SteamGridDB (second image source, api v2): the key lives in
# key-steamgriddb.txt next to coverswap.py, like key-iidb.txt. Only
# the types below exist there — screenshots and iiSU box arts are
# iiDB-only. The grid size, style, file type and tag filters are in
# Settings > SteamGridDB; sort and language are NOT options: the API
# has no parameter for them and answers by score.
SGDB_API = os.environ.get('CAPAS_SGDB_API', 'https://www.steamgriddb.com/api/v2')
ARQ_CHAVE_SGDB = os.path.join(PASTA, 'key-steamgriddb.txt')
ARQ_CHAVE_SGDB_ANTIGA = os.path.join(PASTA, 'chave-steamgriddb.txt')  # old name: read once, then renamed
SGDB_TIPOS = {'boxart': 'grids', 'background': 'heroes', 'logo': 'logos', 'icon': 'icons'}
SGDB_DIMENSOES = ('600x900', '512x512', '1024x1024', '512x512,1024x1024')
# Display labels for the cover sizes: the combined square option is
# one API value ('512x512,1024x1024' — the API takes both sizes in a
# single dimensions parameter) but shows as '512x512 + 1024x1024'.
SGDB_DIMENSAO_ROTULO = {'512x512,1024x1024': '512x512 + 1024x1024'}


def _rotulo_dimensao(valor):
    """Display label for a SteamGridDB cover size (the raw value is
    what the API gets; the combined option shows with a '+' instead
    of the comma)."""
    return SGDB_DIMENSAO_ROTULO.get(valor, valor)
SGDB_ESTILOS = ('todos', 'alternate', 'blurred', 'material', 'no_logo', 'white_logo')
SGDB_MIMES = ('todos', 'png', 'jpg', 'webp')
FONTE_NOME = {'iiddb': 'iiDB', 'sgdb': 'SteamGridDB'}

# Dark Apple-style palette (see the mockup in coverswap-mockups/):
# near-black background, compact white title with a green subtitle
# (main menu only), frosted rounded cards, the selected card in soft
# blue, grey secondary text.
COR_FUNDO = (12, 12, 14)
COR_TITULO = (255, 255, 255)
COR_SUB = (120, 200, 120)
COR_TEXTO = (235, 235, 238)
COR_TEXTO_FRACO = (160, 160, 165)
COR_CARTAO = (38, 38, 44)
COR_BORDA_CARTAO = (88, 88, 98)
COR_SELECIONADO = (64, 130, 240)
COR_TRILHO = (45, 45, 52)
COR_AVISO = (230, 190, 90)
COR_PILULA = (35, 35, 42)

_CAMINHOS_FONTE = [
    ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
     '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ('/usr/share/fonts/dejavu/DejaVuSans.ttf',
     '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'),
    ('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
     '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'),
    ('/usr/share/fonts/TTF/DejaVuSans.ttf',
     '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf'),
]


def _carregar_fonte(pg, tamanho, negrito=False):
    """A nicer font than pygame's default when the system has one
    (Batocera ships DejaVu); falls back to the default font."""
    for normal, bold in _CAMINHOS_FONTE:
        caminho = bold if negrito else normal
        if os.path.isfile(caminho):
            try:
                return pg.font.Font(caminho, tamanho)
            except Exception:  # noqa: BLE001 - try the next one
                continue
    return pg.font.Font(None, tamanho)


# ---------------------------------------------------------------- texts
# Every string the user sees lives here, in each language. `T` always holds
# the active language; `definir_idioma()` switches it. New languages only
# need a new entry in TRADUCOES and in IDIOMAS.
TRADUCOES = {
    'pt-BR': {
        'titulo': 'CoverSwap',
        'sub': 'Troca as capas dos jogos pelas do iiDB e do SteamGridDB',
        'simular': 'Simular (só mostra, não troca)',
        'desfazer': 'Desfazer trocas (restaurar capas anteriores)',
        'config': 'Configurações',
        'idioma': 'Idioma / Language',
        'voltar': 'Voltar',
        'botao_voltar': 'Botão de voltar',
        'voltar_capturar': 'Aperte o botão de voltar',
        'voltar_capturar_esc': 'Esc cancela',
        'voltar_atual': 'Botão de voltar atual: {botao}',
        'voltar_botao_n': 'botão {id}',
        'voltar_botoes_n': 'botões {ids}',
        'voltar_tecla_n': 'tecla {nome}',
        'voltar_nao_definido': 'não definido (qualquer botão cancela)',
        'molduras': 'Molduras',
        'molduras_atual': 'Molduras: {estado}',
        'imagem_coverswap': 'Imagem do CoverSwap',
        'imagem_coverswap_atual': 'Imagem do CoverSwap: {formato}',
        'retangular': 'Retangular',
        'quadrada': 'Quadrada',
        'imagem_coverswap_ok': 'Imagem do CoverSwap alterada para {formato}.',
        'imagem_coverswap_atualizar': 'Atualize as listas de jogos no EmulationStation para ver a mudança.',
        'imagem_coverswap_sem_arquivos': 'Arquivos de imagem não encontrados. Reinstale pelo Install.CoverSwap.sh.',
        'imagem_coverswap_erro': 'Não foi possível aplicar a imagem. Tente de novo.',
        'fonte_primaria': 'Fonte primária',
        'fonte_secundaria': 'Fonte secundária',
        'fonte_primaria_atual': 'Fonte primária: {fonte}',
        'fonte_secundaria_atual': 'Fonte secundária: {fonte}',
        'fonte_iiddb': 'iiDB',
        'fonte_sgdb': 'SteamGridDB',
        'fonte_nenhuma': 'Nenhuma',
        'sgdb': 'SteamGridDB',
        'sgdb_chave_atual': 'Chave SteamGridDB: {estado}',
        'sgdb_chave_ok': 'configurada',
        'sgdb_chave_falta': 'ausente (opcional)',
        'sgdb_dimensao': 'Tamanho das capas',
        'sgdb_dimensao_atual': 'Tamanho das capas: {tamanho}',
        'sgdb_estilo': 'Estilo',
        'sgdb_estilo_atual': 'Estilo: {estilo}',
        'sgdb_estilo_todos': 'Todos',
        'sgdb_estilo_alternate': 'Alternativo',
        'sgdb_estilo_blurred': 'Desfocado',
        'sgdb_estilo_material': 'Material',
        'sgdb_estilo_no_logo': 'Sem logo',
        'sgdb_estilo_white_logo': 'Logo branco',
        'sgdb_mime': 'Tipo de arquivo',
        'sgdb_mime_atual': 'Tipo de arquivo: {tipo}',
        'sgdb_mime_todos': 'Todos',
        'sgdb_humor': 'Humor',
        'sgdb_humor_atual': 'Humor: {estado}',
        'sgdb_nsfw': 'Conteúdo adulto',
        'sgdb_nsfw_atual': 'Conteúdo adulto: {estado}',
        'sgdb_untagged': 'Sem tag',
        'sgdb_untagged_atual': 'Sem tag: {estado}',
        'sgdb_sem_chave': 'SteamGridDB: sem chave — usando só o iiDB',
        'sgdb_chave_invalida': 'A chave do SteamGridDB foi recusada. Confira o arquivo key-steamgriddb.txt.',
        'sgdb_limite': 'Limite do SteamGridDB: seguindo só com o que já foi baixado.',
        'sgdb_limite_espera': 'Limite do SteamGridDB: aguardando {s} s...',
        'ligado': 'Ligado',
        'desligado': 'Desligado',
        'rel_moldura': 'MOLDURA',
        'rel_sem_moldura': 'SEM MOLDURA',
        'resumo_moldura': 'Molduras: {com} sistemas com moldura, {sem} sem',
        'com_moldura': ' + moldura',
        'escolher_sistemas': 'Escolher sistemas',
        'escolher_moldura': 'Escolher moldura',
        'sistemas_titulo': 'Sistemas com jogos: {n}',
        'sistemas_ajuda': 'A: marcar/desmarcar | B: voltar (salva)',
        'marcar_todos': 'Marcar todos',
        'desmarcar_todos': 'Desmarcar todos',
        'jogos_n': 'jogos',
        'sem_sistemas': 'Nenhum sistema com jogos encontrado.',
        'nenhum_sistema': 'Nenhum sistema selecionado - nada foi trocado.',
        'moldura_sistema': 'Para qual sistema?',
        'carregando': 'Carregando...',
        'moldura_sem': 'Nenhuma moldura no iiDB para este sistema.',
        'moldura_erro': 'Não foi possível carregar as molduras. Confira o Wi-Fi.',
        'moldura_n_de': 'Moldura {i} de {n}',
        'moldura_atual': '(atual)',
        'moldura_ajuda': 'Esquerda/direita: trocar | A: confirmar | B: cancelar',
        'escolher_imagem': 'Escolher imagem do jogo',
        'imagem_jogo': 'Para qual jogo?',
        'jogo_sem_capa': 'sem capa',
        'imagem_n_de': 'Imagem {i} de {n}',
        'imagem_sem': 'Nenhuma imagem encontrada para este jogo.',
        'imagem_incerto': 'O iiDB não tem certeza de qual é este jogo.',
        'imagem_erro': 'Não foi possível carregar as imagens. Confira o Wi-Fi.',
        'imagem_aplicada': 'Imagem aplicada a {jogo}.',
        'imagem_escolhida_falta': 'a imagem escolhida não foi encontrada; usando a recomendada',
        'idioma_atual': 'Idioma atual: {idioma}',
        'sair': 'Sair',
        'sem_chave': 'Chave do iiDB não encontrada. Coloque sua chave no arquivo:',
        'chave_invalida': 'A chave do iiDB foi recusada. Confira o arquivo key-iidb.txt.',
        'conectando': 'Conectando ao iiDB...',
        'sem_rede': 'Sem conexão com o iiDB. Confira o Wi-Fi.',
        'plano': 'Conta iiDB: plano {tier}',
        'lendo': 'Lendo as listas de jogos...',
        'jogos': '{n} jogos com capa em {s} sistemas',
        'sistema': '{sis}: {i} de {n}',
        'fim': 'Pronto!',
        'fim_sim': 'Simulação concluída: nada foi trocado.',
        'resumo': 'Trocadas: {trocadas}   Iguais: {iguais}   Sem capa no iiDB: {sem_capa}',
        'resumo_tipo': '{tipo} — Baixadas: {trocadas}   Iguais: {iguais}   Sem arte no iiDB: {sem_capa}',
        'resumo_pulados': 'Pulados (sem {campo}): {n}',
        'resumo2': 'Não encontrados: {nao_achados}   Incertos: {incertos}   Erros: {erros}',
        'relatorio': 'Detalhes em relatorio.txt. Reinicie o EmulationStation para ver as capas novas.',
        'reinicio_es': 'O gamelist mudou: o EmulationStation vai reiniciar sozinho para mostrar as imagens novas.',
        'desfeito': 'Arquivos originais de volta: {n}',
        'desfeito_criados': 'Arquivos e campos criados removidos: {n}',
        'reduzir_capas': 'Reduzir tamanho das capas (512px)',
        'reduzir_confirma1': 'Reduzir o tamanho das capas maiores que 512px?',
        'reduzir_confirma2': 'As originais ficam guardadas em system/covers-backup/.',
        'reduzir_confirma3': 'O "Desfazer trocas" não restaura estas originais. Para voltar, use Aplicar > Restaurar tamanho original das capas.',
        'reduzir_sim': 'Sim, reduzir',
        'reduzir_lendo': 'Procurando capas...',
        'reduzir_sem_pil': 'Este aparelho não tem a biblioteca de imagem (PIL) que a redução usa. Nada foi alterado.',
        'reduzir_sem_espaco': 'Espaço livre insuficiente para guardar as originais. Nada foi alterado.',
        'reduzir_nenhuma': 'Nenhuma capa maior que 512px encontrada.',
        'reduzir_resumo': 'Capas reduzidas: {n}   {antes} MB -> {depois} MB',
        'reduzir_erros': 'Erros: {n}',
        'reduzir_backup': 'Originais em system/covers-backup/. Reinicie o EmulationStation para sentir o efeito.',
        'reduzir_cancelado': 'Parado. As capas já reduzidas continuam reduzidas.',
        'aplicar': 'Aplicar',
        'aplicar_ajuda': 'Ações nas capas que já estão no aparelho',
        'restaurar_capas': 'Restaurar tamanho original das capas',
        'restaurar_confirma': 'Restaurar o tamanho original das capas reduzidas?',
        'restaurar_contagem': 'Serão restauradas: {n} ({mb} MB). Puladas: {grandes} já maiores que 512px, {sem} sem capa atual.',
        'restaurar_aviso': 'Cada capa restaurada consome a cópia guardada em system/covers-backup/.',
        'restaurar_sim': 'Sim, restaurar',
        'restaurar_lendo': 'Procurando cópias guardadas...',
        'restaurar_sem_pil': 'Este aparelho não tem a biblioteca de imagem (PIL) que a restauração usa. Nada foi alterado.',
        'restaurar_nenhuma': 'Nenhuma cópia guardada em system/covers-backup/. Nada para restaurar.',
        'restaurar_nada': 'Nada para restaurar: {grandes} capas já maiores que 512px, {sem} sem capa atual.',
        'restaurar_resumo': 'Capas restauradas: {n}   Puladas: {puladas}   Erros: {erros}',
        'restaurar_cancelado': 'Parado. As capas já restauradas continuam restauradas.',
        'restaurar_reiniciar': 'Reinicie o EmulationStation para ver as capas no tamanho original.',
        'emoldurar_capas': 'Emoldurar capas',
        'emoldurar_ajuda': 'Cola a moldura do sistema numa capa que já está no aparelho',
        'emoldurar_um_jogo': 'Capa de um jogo',
        'emoldurar_sistema_opcao': 'Todas as capas de um sistema',
        'emoldurar_arquivo_opcao': 'Um arquivo de imagem',
        'emoldurar_confirma_jogo': 'Emoldurar a capa de {jogo} com a moldura de {sistema}?',
        'emoldurar_confirma_arquivo': 'Emoldurar {arquivo} com a moldura de {sistema}?',
        'emoldurar_original_guardado': 'A imagem original fica guardada; o "Desfazer trocas" restaura.',
        'emoldurar_ja_tem': 'Esta capa já tem a moldura aplicada pelo CoverSwap. Emoldurar de novo cola uma segunda moldura por cima.',
        'emoldurar_sim': 'Sim, emoldurar',
        'emoldurar_sem_capa_arquivo': 'Este jogo ainda não tem arquivo de capa. Baixe a capa primeiro ou envie uma para o aparelho.',
        'emoldurar_sem_moldura': 'Nenhuma moldura disponível para {sistema}. Nada foi alterado.',
        'emoldurar_ok': 'Capa emoldurada: {jogo}. Reinicie o EmulationStation para ver.',
        'emoldurar_ok_arquivo': 'Imagem emoldurada: {arquivo}.',
        'emoldurar_sistema_confirma': 'Emoldurar as capas de {sistema}?',
        'emoldurar_sistema_contagem': 'Serão emolduradas: {n}. Puladas: {ja} já emolduradas, {sem} sem arquivo de capa.',
        'emoldurar_sistema_aviso': 'Capas emolduradas fora do CoverSwap não são reconhecidas e ganhariam uma segunda moldura.',
        'emoldurar_nenhuma': 'Nenhuma capa para emoldurar em {sistema}: {ja} já emolduradas, {sem} sem arquivo de capa.',
        'emoldurar_resumo': 'Capas emolduradas: {n}   Puladas: {puladas}   Erros: {erros}',
        'emoldurar_cancelado': 'Parado. As capas já emolduradas continuam emolduradas.',
        'emoldurar_reiniciar': 'Reinicie o EmulationStation para ver as capas emolduradas.',
        'emoldurar_pasta': 'Escolha a imagem (pastas primeiro):',
        'emoldurar_pasta_vazia': 'Nenhuma pasta ou imagem (.jpg/.png) aqui.',
        'rel_emoldurada': 'EMOLDURADA',
        'cancelar_qualquer': 'Aperte qualquer botão para parar',
        'cancelado': 'Parado. O que já foi trocado continua trocado.',
        'aguarde_limite': 'Limite de pedidos do iiDB: aguardando {s} s...',
        'baixar_imagens': 'Baixar imagens',
        'escolher': 'Escolher',
        'tipo_capas': 'Capas',
        'tipo_iisu': 'iiSU Box Arts',
        'tipo_logos': 'Logos',
        'tipo_fundos': 'Fundos',
        'tipo_capturas': 'Capturas',
        'tipo_icones': 'Ícones',
        'confirma_tipo': 'Baixar {tipo}? (as originais ficam guardadas)',
        'rel_pulado': 'PULADO',
        'rel_sem_tipo': 'SEM {tipo}',
        'sem_campo': 'sem {campo}',
        'sim': 'Sim, trocar',
        'nao': 'Não, voltar',
        'rel_erro': 'ERRO',
        'rel_campo_criado': 'CAMPO CRIADO',
        'rel_campo_removido': 'CAMPO REMOVIDO',
        'rel_campo_restaurado': 'CAMPO RESTAURADO',
        'rel_arquivo_removido': 'ARQUIVO REMOVIDO',
        'erro_gamelist': 'Não foi possível escrever no gamelist.xml. Nada foi alterado.',
        'rel_nao_achado': 'NÃO ACHADO',
        'rel_incerto': 'INCERTO',
        'rel_sem_capa': 'SEM CAPA',
        'rel_trocaria': 'TROCARIA',
        'rel_trocada': 'TROCADA',
        'opcoes': 'opções',
        'simulacao': ' (simulação)',
        'relatorio_rodape': 'Capas: iiDB (https://iidb.iisu.network). '
                            'As artes pertencem aos respectivos donos.',
        'aviso_sem_botao': 'AVISO   Sem botão de voltar definido: '
                           'qualquer botão cancela o download. Defina em '
                           'Configurações > Botão de voltar.',
        'rodape_confirmar': 'confirmar',
        'rodape_voltar': 'voltar',
        'rodape_parar': 'parar',
        'ast_bemvindo': 'Bem-vindo ao CoverSwap!',
        'ast_oque': 'O CoverSwap troca as capas dos seus jogos pelas capas do iiDB.',
        'ast_chave1': 'Crie sua chave em accounts.iisu.network',
        'ast_chave2': 'Depois, coloque a chave no arquivo key-iidb.txt, na pasta system/coverswap/',
        'ast_chave3': 'A chave do SteamGridDB é opcional (segunda fonte de imagens)',
        'ast_chave4': 'Crie em steamgriddb.com e coloque no arquivo key-steamgriddb.txt',
        'ast_continuar': 'Continuar',
        'ast_pular': 'Pular',
        'ast_testar': 'Testar conexão',
        'ast_pronto': 'Pronto! A chave funciona.',
        'ast_passo': 'Passo {i} de 3',
        'atualizar': 'Atualizar CoverSwap',
        'versao_atual': 'Versão {versao}',
        'atual_verificando': 'Verificando atualizações...',
        'atual_sem_rede': 'Sem conexão. Confira o Wi-Fi.',
        'atual_erro': 'Não foi possível verificar. Tente de novo mais tarde.',
        'atual_ja': 'Você já está na versão mais recente ({versao}).',
        'atual_nova': 'Nova versão disponível: {versao}',
        'atual_confirmar': 'Atualizar para a versão {versao}?',
        'atual_novidades': 'Novidades:',
        'atual_sim': 'Sim, atualizar',
        'atual_baixando': 'Baixando a atualização...',
        'atual_erro_baixar': 'Não foi possível baixar a atualização. Tente de novo mais tarde.',
        'atual_ok': 'Atualizado para a versão {versao}! O CoverSwap vai reiniciar.',
        'atual_reiniciar': 'Não foi possível reiniciar sozinho. Feche e abra o CoverSwap novamente.',
        'migrou_tools': 'O CoverSwap mudou para Tools. Atualize as listas de jogos (Start > Game Settings > Update Gamelists) para vê-lo lá.',
    },
    'en': {
        'titulo': 'CoverSwap',
        'sub': 'Swaps your game covers for the iiDB and SteamGridDB ones',
        'simular': 'Simulate (preview only, no changes)',
        'desfazer': 'Undo swaps (restore previous covers)',
        'config': 'Settings',
        'idioma': 'Idioma / Language',
        'voltar': 'Back',
        'botao_voltar': 'Back button',
        'voltar_capturar': 'Press the back button',
        'voltar_capturar_esc': 'Esc cancels',
        'voltar_atual': 'Current back button: {botao}',
        'voltar_botao_n': 'button {id}',
        'voltar_botoes_n': 'buttons {ids}',
        'voltar_tecla_n': 'key {nome}',
        'voltar_nao_definido': 'not set (any button cancels)',
        'molduras': 'Frames',
        'molduras_atual': 'Frames: {estado}',
        'imagem_coverswap': 'CoverSwap image',
        'imagem_coverswap_atual': 'CoverSwap image: {formato}',
        'retangular': 'Rectangular',
        'quadrada': 'Square',
        'imagem_coverswap_ok': 'CoverSwap image changed to {formato}.',
        'imagem_coverswap_atualizar': 'Update the game lists in EmulationStation to see the change.',
        'imagem_coverswap_sem_arquivos': 'Image files not found. Reinstall with Install.CoverSwap.sh.',
        'imagem_coverswap_erro': 'Could not apply the image. Try again.',
        'fonte_primaria': 'Primary source',
        'fonte_secundaria': 'Secondary source',
        'fonte_primaria_atual': 'Primary source: {fonte}',
        'fonte_secundaria_atual': 'Secondary source: {fonte}',
        'fonte_iiddb': 'iiDB',
        'fonte_sgdb': 'SteamGridDB',
        'fonte_nenhuma': 'None',
        'sgdb': 'SteamGridDB',
        'sgdb_chave_atual': 'SteamGridDB key: {estado}',
        'sgdb_chave_ok': 'set',
        'sgdb_chave_falta': 'missing (optional)',
        'sgdb_dimensao': 'Cover size',
        'sgdb_dimensao_atual': 'Cover size: {tamanho}',
        'sgdb_estilo': 'Style',
        'sgdb_estilo_atual': 'Style: {estilo}',
        'sgdb_estilo_todos': 'All',
        'sgdb_estilo_alternate': 'Alternate',
        'sgdb_estilo_blurred': 'Blurred',
        'sgdb_estilo_material': 'Material',
        'sgdb_estilo_no_logo': 'No logo',
        'sgdb_estilo_white_logo': 'White logo',
        'sgdb_mime': 'File type',
        'sgdb_mime_atual': 'File type: {tipo}',
        'sgdb_mime_todos': 'All',
        'sgdb_humor': 'Humor',
        'sgdb_humor_atual': 'Humor: {estado}',
        'sgdb_nsfw': 'Adult content',
        'sgdb_nsfw_atual': 'Adult content: {estado}',
        'sgdb_untagged': 'Untagged',
        'sgdb_untagged_atual': 'Untagged: {estado}',
        'sgdb_sem_chave': 'SteamGridDB: no key — using iiDB only',
        'sgdb_chave_invalida': 'The SteamGridDB key was rejected. Check the key-steamgriddb.txt file.',
        'sgdb_limite': 'SteamGridDB limit reached: continuing with what was already downloaded.',
        'sgdb_limite_espera': 'SteamGridDB limit: waiting {s} s...',
        'ligado': 'On',
        'desligado': 'Off',
        'rel_moldura': 'FRAME',
        'rel_sem_moldura': 'NO FRAME',
        'resumo_moldura': 'Frames: {com} systems with a frame, {sem} without',
        'com_moldura': ' + frame',
        'escolher_sistemas': 'Choose systems',
        'escolher_moldura': 'Choose frame',
        'sistemas_titulo': 'Systems with games: {n}',
        'sistemas_ajuda': 'A: check/uncheck | B: back (saves)',
        'marcar_todos': 'Select all',
        'desmarcar_todos': 'Deselect all',
        'jogos_n': 'games',
        'sem_sistemas': 'No system with games found.',
        'nenhum_sistema': 'No system selected - nothing was replaced.',
        'moldura_sistema': 'For which system?',
        'carregando': 'Loading...',
        'moldura_sem': 'No frame on iiDB for this system.',
        'moldura_erro': 'Could not load the frames. Check the Wi-Fi.',
        'moldura_n_de': 'Frame {i} of {n}',
        'moldura_atual': '(current)',
        'moldura_ajuda': 'Left/right: change | A: confirm | B: cancel',
        'escolher_imagem': 'Choose game image',
        'imagem_jogo': 'For which game?',
        'jogo_sem_capa': 'no cover',
        'imagem_n_de': 'Image {i} of {n}',
        'imagem_sem': 'No image found for this game.',
        'imagem_incerto': 'iiDB is not sure which game this is.',
        'imagem_erro': 'Could not load the images. Check the Wi-Fi.',
        'imagem_aplicada': 'Image applied to {jogo}.',
        'imagem_escolhida_falta': 'the chosen image was not found; using the recommended one',
        'idioma_atual': 'Current language: {idioma}',
        'sair': 'Exit',
        'sem_chave': 'iiDB key not found. Put your key in the file:',
        'chave_invalida': 'The iiDB key was rejected. Check the key-iidb.txt file.',
        'conectando': 'Connecting to iiDB...',
        'sem_rede': 'No connection to iiDB. Check the Wi-Fi.',
        'plano': 'iiDB account: {tier} plan',
        'lendo': 'Reading the game lists...',
        'jogos': '{n} games with covers in {s} systems',
        'sistema': '{sis}: {i} of {n}',
        'fim': 'Done!',
        'fim_sim': 'Simulation finished: nothing was replaced.',
        'resumo': 'Replaced: {trocadas}   Unchanged: {iguais}   No cover on iiDB: {sem_capa}',
        'resumo_tipo': '{tipo} — Downloaded: {trocadas}   Unchanged: {iguais}   No artwork on iiDB: {sem_capa}',
        'resumo_pulados': 'Skipped (no {campo}): {n}',
        'resumo2': 'Not found: {nao_achados}   Uncertain: {incertos}   Errors: {erros}',
        'relatorio': 'Details in relatorio.txt. Restart EmulationStation to see the new covers.',
        'reinicio_es': 'The gamelist changed: EmulationStation will restart by itself to show the new images.',
        'desfeito': 'Original files restored: {n}',
        'desfeito_criados': 'Created files and fields removed: {n}',
        'reduzir_capas': 'Shrink cover size (512px)',
        'reduzir_confirma1': 'Shrink covers larger than 512px?',
        'reduzir_confirma2': 'The originals are kept in system/covers-backup/.',
        'reduzir_confirma3': '"Undo swaps" does not restore these originals. To go back, use Apply > Restore original cover size.',
        'reduzir_sim': 'Yes, shrink',
        'reduzir_lendo': 'Looking for covers...',
        'reduzir_sem_pil': 'This device does not have the image library (PIL) the resize needs. Nothing was changed.',
        'reduzir_sem_espaco': 'Not enough free space to keep the originals. Nothing was changed.',
        'reduzir_nenhuma': 'No cover larger than 512px found.',
        'reduzir_resumo': 'Covers resized: {n}   {antes} MB -> {depois} MB',
        'reduzir_erros': 'Errors: {n}',
        'reduzir_backup': 'Originals in system/covers-backup/. Restart EmulationStation to feel the effect.',
        'reduzir_cancelado': 'Stopped. Covers already resized stay resized.',
        'aplicar': 'Apply',
        'aplicar_ajuda': 'Actions on covers already on the device',
        'restaurar_capas': 'Restore original cover size',
        'restaurar_confirma': 'Restore the original size of the shrunk covers?',
        'restaurar_contagem': 'Will be restored: {n} ({mb} MB). Skipped: {grandes} already larger than 512px, {sem} with no current cover.',
        'restaurar_aviso': 'Each restored cover consumes the copy kept in system/covers-backup/.',
        'restaurar_sim': 'Yes, restore',
        'restaurar_lendo': 'Looking for kept originals...',
        'restaurar_sem_pil': 'This device does not have the image library (PIL) the restore needs. Nothing was changed.',
        'restaurar_nenhuma': 'No kept originals in system/covers-backup/. Nothing to restore.',
        'restaurar_nada': 'Nothing to restore: {grandes} covers already larger than 512px, {sem} with no current cover.',
        'restaurar_resumo': 'Restored covers: {n}   Skipped: {puladas}   Errors: {erros}',
        'restaurar_cancelado': 'Stopped. Covers already restored stay restored.',
        'restaurar_reiniciar': 'Restart EmulationStation to see the covers at their original size.',
        'emoldurar_capas': 'Apply frame to covers',
        'emoldurar_ajuda': 'Pastes the system frame onto a cover already on the device',
        'emoldurar_um_jogo': 'One game cover',
        'emoldurar_sistema_opcao': 'All covers of a system',
        'emoldurar_arquivo_opcao': 'An image file',
        'emoldurar_confirma_jogo': 'Apply the {sistema} frame to the cover of {jogo}?',
        'emoldurar_confirma_arquivo': 'Apply the {sistema} frame to {arquivo}?',
        'emoldurar_original_guardado': 'The original image is kept safe; "Undo swaps" restores it.',
        'emoldurar_ja_tem': 'This cover already has the frame applied by CoverSwap. Framing again pastes a second frame on top.',
        'emoldurar_sim': 'Yes, apply frame',
        'emoldurar_sem_capa_arquivo': 'This game has no cover file yet. Download its cover first or copy one to the device.',
        'emoldurar_sem_moldura': 'No frame available for {sistema}. Nothing was changed.',
        'emoldurar_ok': 'Framed cover: {jogo}. Restart EmulationStation to see it.',
        'emoldurar_ok_arquivo': 'Framed image: {arquivo}.',
        'emoldurar_sistema_confirma': 'Apply the frame to the covers of {sistema}?',
        'emoldurar_sistema_contagem': 'Will be framed: {n}. Skipped: {ja} already framed, {sem} with no cover file.',
        'emoldurar_sistema_aviso': 'Covers framed outside CoverSwap are not recognized and would get a second frame.',
        'emoldurar_nenhuma': 'No cover to frame in {sistema}: {ja} already framed, {sem} with no cover file.',
        'emoldurar_resumo': 'Framed covers: {n}   Skipped: {puladas}   Errors: {erros}',
        'emoldurar_cancelado': 'Stopped. Covers already framed stay framed.',
        'emoldurar_reiniciar': 'Restart EmulationStation to see the framed covers.',
        'emoldurar_pasta': 'Pick the image (folders first):',
        'emoldurar_pasta_vazia': 'No folder or image (.jpg/.png) here.',
        'rel_emoldurada': 'FRAMED',
        'cancelar_qualquer': 'Press any button to stop',
        'cancelado': 'Stopped. Covers already replaced stay replaced.',
        'aguarde_limite': 'iiDB request limit: waiting {s} s...',
        'baixar_imagens': 'Download images',
        'escolher': 'Choose',
        'tipo_capas': 'Covers',
        'tipo_iisu': 'iiSU Box Arts',
        'tipo_logos': 'Logos',
        'tipo_fundos': 'Backgrounds',
        'tipo_capturas': 'Screenshots',
        'tipo_icones': 'Icons',
        'confirma_tipo': 'Download {tipo}? (the originals are kept safe)',
        'rel_pulado': 'SKIPPED',
        'rel_sem_tipo': 'NO {tipo}',
        'sem_campo': 'no {campo}',
        'sim': 'Yes, replace',
        'nao': 'No, go back',
        'rel_erro': 'ERROR',
        'rel_campo_criado': 'FIELD ADDED',
        'rel_campo_removido': 'FIELD REMOVED',
        'rel_campo_restaurado': 'FIELD RESTORED',
        'rel_arquivo_removido': 'FILE REMOVED',
        'erro_gamelist': 'Could not write to gamelist.xml. Nothing was changed.',
        'rel_nao_achado': 'NOT FOUND',
        'rel_incerto': 'UNCERTAIN',
        'rel_sem_capa': 'NO COVER',
        'rel_trocaria': 'WOULD REPLACE',
        'rel_trocada': 'REPLACED',
        'opcoes': 'options',
        'simulacao': ' (simulation)',
        'relatorio_rodape': 'Covers: iiDB (https://iidb.iisu.network). '
                            'The artwork belongs to its respective owners.',
        'aviso_sem_botao': 'WARNING   No back button set: '
                           'any button cancels the download. Set it in '
                           'Settings > Back button.',
        'rodape_confirmar': 'confirm',
        'rodape_voltar': 'back',
        'rodape_parar': 'stop',
        'ast_bemvindo': 'Welcome to CoverSwap!',
        'ast_oque': 'CoverSwap swaps your game covers for the iiDB ones.',
        'ast_chave1': 'Create your key at accounts.iisu.network',
        'ast_chave2': 'Then put the key in the key-iidb.txt file, in the system/coverswap/ folder',
        'ast_chave3': 'The SteamGridDB key is optional (a second image source)',
        'ast_chave4': 'Create one at steamgriddb.com and put it in the key-steamgriddb.txt file',
        'ast_continuar': 'Continue',
        'ast_pular': 'Skip',
        'ast_testar': 'Test connection',
        'ast_pronto': 'Done! The key works.',
        'ast_passo': 'Step {i} of 3',
        'atualizar': 'Update CoverSwap',
        'versao_atual': 'Version {versao}',
        'atual_verificando': 'Checking for updates...',
        'atual_sem_rede': 'No connection. Check the Wi-Fi.',
        'atual_erro': 'Could not check for updates. Try again later.',
        'atual_ja': 'You already have the latest version ({versao}).',
        'atual_nova': 'New version available: {versao}',
        'atual_confirmar': 'Update to version {versao}?',
        'atual_novidades': "What's new:",
        'atual_sim': 'Yes, update',
        'atual_baixando': 'Downloading the update...',
        'atual_erro_baixar': 'Could not download the update. Try again later.',
        'atual_ok': 'Updated to version {versao}! CoverSwap will restart.',
        'atual_reiniciar': 'Could not restart by itself. Close and open CoverSwap again.',
        'migrou_tools': 'CoverSwap moved to Tools. Update the game lists (Start > Game Settings > Update Gamelists) to see it there.',
    },
}
IDIOMAS = [('pt-BR', 'Português'), ('en', 'English')]
IDIOMA_PADRAO = 'en'
T = TRADUCOES[IDIOMA_PADRAO]
IDIOMA_ATUAL = IDIOMA_PADRAO


def definir_idioma(codigo):
    """Switches the active language (falls back to English if unknown)."""
    global T, IDIOMA_ATUAL
    if codigo not in TRADUCOES:
        codigo = IDIOMA_PADRAO
    T = TRADUCOES[codigo]
    IDIOMA_ATUAL = codigo
    return codigo


def ler_config():
    try:
        with open(ARQ_CONFIG, encoding='utf-8') as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def gravar_config(cfg):
    with open(ARQ_CONFIG + '.novo', 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(ARQ_CONFIG + '.novo', ARQ_CONFIG)


CONFIG = ler_config()
definir_idioma(CONFIG.get('idioma', IDIOMA_PADRAO))


def molduras_ligadas():
    """Frames on by default; Settings > Molduras switches them off."""
    return bool(CONFIG.get('molduras', True))


def imagem_coverswap():
    """The chosen CoverSwap image: 'retangular' (default) or 'quadrada'."""
    escolha = CONFIG.get('imagem_coverswap', IMAGEM_RETANGULAR)
    if escolha not in (IMAGEM_RETANGULAR, IMAGEM_QUADRADA):
        return IMAGEM_RETANGULAR
    return escolha


def aplicar_imagem_coverswap(escolha):
    """Applies the chosen CoverSwap image: copies its master over
    roms/tools/images/CoverSwap-thumb.png (the file <image> and
    <thumbnail> already point to) and makes sure the marquee is there
    too. Never touches gamelist.xml. Returns 'ok', 'sem_arquivos'
    (the masters are missing — an install from before they existed)
    or 'erro'."""
    origem = ARQ_CAPA_QUAD if escolha == IMAGEM_QUADRADA else ARQ_CAPA_RET
    if not os.path.isfile(origem) or not os.path.isfile(ARQ_MARQUEE_APP):
        return 'sem_arquivos'
    try:
        os.makedirs(os.path.dirname(IMAGEM_THUMB), exist_ok=True)
        shutil.copy2(origem, IMAGEM_THUMB)
        if not os.path.isfile(IMAGEM_MARQUEE):
            shutil.copy2(ARQ_MARQUEE_APP, IMAGEM_MARQUEE)
    except OSError:
        return 'erro'
    return 'ok'


# ---------------------------------------------------------------- iiDB API
class ErroChave(Exception):
    pass


class Api:
    def __init__(self, chave, avisar=None):
        self.chave = chave
        self.avisar = avisar or (lambda msg: None)

    def _pedido(self, metodo, caminho, corpo=None, tentativas=4):
        dados = json.dumps(corpo).encode('utf-8') if corpo is not None else None
        for tentativa in range(tentativas):
            req = urllib.request.Request(API + caminho, data=dados, method=metodo)
            req.add_header('X-API-Key', self.chave)
            req.add_header('User-Agent', AGENTE)
            req.add_header('Accept', 'application/json')
            if dados is not None:
                req.add_header('Content-Type', 'application/json')
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise ErroChave() from e
                if e.code == 429:
                    espera = int(e.headers.get('Retry-After') or 5)
                    self.avisar(T['aguarde_limite'].format(s=espera))
                    time.sleep(espera)
                    continue
                if e.code in (500, 502, 503, 504) and tentativa < tentativas - 1:
                    time.sleep(2 * (tentativa + 1))
                    continue
                raise
            except urllib.error.URLError:
                if tentativa < tentativas - 1:
                    time.sleep(2 * (tentativa + 1))
                    continue
                raise
        raise RuntimeError('iiDB: too many retries')

    def acesso(self):
        return self._pedido('GET', '/me/access')

    def resolver(self, pedidos):
        return self._pedido('POST', '/resolve/batch', {'lookups': pedidos})['results']

    def resolver_plataformas(self, sistemas, candidatos=1):
        lookups = [{'console_id': s, 'artwork': 'recommended',
                    'slots': ['platform_border'], 'candidates_per_slot': candidatos}
                   for s in sistemas]
        return self._pedido('POST', '/resolve/platforms/batch',
                            {'lookups': lookups})['results']


# ---------------------------------------------------------------- SteamGridDB
# Second image source (api v2, https://www.steamgriddb.com/api/v2):
# the user needs their own free key (account preferences page) in
# key-steamgriddb.txt, next to coverswap.py. Search is by name
# only (no md5), so the exact name is preferred and the game id is
# cached in cache.json (sgdb_id) for the search to happen once.
# Mapping: grids -> covers, heroes -> backgrounds, logos -> marquee,
# icons -> icones/<system>/; screenshots and iiSU box arts do not
# exist there and stay iiDB-only. Animated and epilepsy are NEVER
# requested (types=static, epilepsy=false, like the GIF rule); NSFW
# and humor are off unless the user turns them on. The API has no
# sort or language parameter, so it answers by score. Free tier:
# about 500 requests/hour (not officially documented) — on 429 it
# waits once (Retry-After) and retries; a second 429 raises
# ErroLimiteSgdb so the run goes on with what it already has.
class ErroChaveSgdb(Exception):
    pass


class ErroLimiteSgdb(Exception):
    pass


def _migrar_chave(antiga, nova):
    """One-time rename of an old key file to its new name: when the
    new file does not exist yet and the old one does, move it. Any
    failure is ignored — the old file is still read as a fallback."""
    try:
        if not os.path.exists(nova) and os.path.exists(antiga):
            os.rename(antiga, nova)
    except OSError:
        pass


def _ler_arquivo_chave(nova, antiga):
    """Reads a key file: the new name first, the old name as a
    fallback (migrating it to the new name when possible). Returns
    '' when neither file exists."""
    _migrar_chave(antiga, nova)
    for caminho in (nova, antiga):
        try:
            with open(caminho, encoding='utf-8') as f:
                return f.read().strip()
        except OSError:
            continue
    return ''


def ler_chave_sgdb():
    return _ler_arquivo_chave(ARQ_CHAVE_SGDB, ARQ_CHAVE_SGDB_ANTIGA)


def sgdb_cfg():
    """The SteamGridDB settings from config.json, with the safe
    defaults (iiDB first, SteamGridDB second; rectangular 600x900
    covers; all styles and file types; humor and adult content off;
    untagged on). Unknown values fall back to the defaults."""
    cfg = CONFIG.get('sgdb')
    if not isinstance(cfg, dict):
        cfg = {}

    def _val(chave, opcoes, padrao):
        v = cfg.get(chave, padrao)
        return v if v in opcoes else padrao

    return {
        'primaria': _val('primaria', ('iiddb', 'sgdb'), 'iiddb'),
        'secundaria': _val('secundaria', ('iiddb', 'sgdb', 'nenhuma'), 'sgdb'),
        'grid_dimensao': _val('grid_dimensao', SGDB_DIMENSOES, '600x900'),
        'estilo': _val('estilo', SGDB_ESTILOS, 'todos'),
        'mime': _val('mime', SGDB_MIMES, 'todos'),
        'humor': bool(cfg.get('humor', False)),
        'nsfw': bool(cfg.get('nsfw', False)),
        'untagged': bool(cfg.get('untagged', True)),
    }


def _sgdb_config_set(chave, valor):
    cfg = dict(CONFIG.get('sgdb')) if isinstance(CONFIG.get('sgdb'), dict) else {}
    cfg[chave] = valor
    CONFIG['sgdb'] = cfg
    gravar_config(CONFIG)


def sgdb_configurado():
    """True when SteamGridDB is the primary or the secondary source."""
    cfg = sgdb_cfg()
    return 'sgdb' in (cfg['primaria'], cfg['secundaria'])


def ordem_fontes(tipo, sgdb_tem_chave=True):
    """The sources to try for a type, in the user's order. Screenshots
    and iiSU box arts are iiDB-only (SteamGridDB has neither); without
    a SteamGridDB key the SGDB leg is skipped. Never empty: iiDB is
    the fallback when the user picked nothing usable."""
    cfg = sgdb_cfg()
    ordem = []
    for fonte in (cfg['primaria'], cfg['secundaria']):
        if fonte == 'nenhuma' or fonte in ordem:
            continue
        if fonte == 'sgdb' and (tipo not in SGDB_TIPOS or not sgdb_tem_chave):
            continue
        ordem.append(fonte)
    return ordem or ['iiddb']


def _preservar_sgdb(cache, chave, novo):
    """Keeps the cached SteamGridDB game id (and the cached miss) when
    an entry is rewritten: the id was found by name once and must not
    be searched again."""
    velho = cache.get(chave, {})
    for campo in ('sgdb_id', 'sgdb_sem'):
        if campo in velho:
            novo[campo] = velho[campo]
    return novo


class Sgdb:
    """SteamGridDB (api v2): search by name, then images by game id.
    Auth is a Bearer token (the user's own key, in
    key-steamgriddb.txt). Only static art is ever requested and
    epilepsy is always excluded, like GIFs."""

    def __init__(self, chave, avisar=None):
        self.chave = chave
        self.avisar = avisar or (lambda msg: None)

    def _filtros(self, tipo_sgdb):
        """The query for one image list, from the saved filters. The
        style applies to covers (grids) and backgrounds (heroes, only
        the styles heroes accept); logos and icons have their own
        style sets (official/white/black/custom), so no style is sent
        for them. The cover size applies to grids only."""
        cfg = sgdb_cfg()
        params = {'types': 'static', 'epilepsy': 'false'}
        params['nsfw'] = 'any' if cfg['nsfw'] else 'false'
        params['humor'] = 'any' if cfg['humor'] else 'false'
        estilo = cfg['estilo']
        if tipo_sgdb == 'grids':
            params['dimensions'] = cfg['grid_dimensao']
            if estilo != 'todos':
                params['styles'] = estilo
        elif tipo_sgdb == 'heroes' and estilo in ('alternate', 'blurred', 'material'):
            params['styles'] = estilo
        if cfg['mime'] != 'todos':
            params['mimes'] = {'png': 'image/png', 'jpg': 'image/jpeg',
                               'webp': 'image/webp'}[cfg['mime']]
        # 'Untagged' is a client-side pick (first image with no tags),
        # so fetch a few when it is on; otherwise the best one is enough.
        params['limit'] = '10' if cfg['untagged'] else '1'
        return params

    def _pedido(self, caminho, params=None, tentativas=2):
        """One GET; on 429 it waits (Retry-After, at most 120 s) and
        retries once, then raises ErroLimiteSgdb. A bad key raises
        ErroChaveSgdb. tentativas is the total number of tries."""
        url = SGDB_API + caminho
        if params:
            url += '?' + urllib.parse.urlencode(params, doseq=True)
        for tentativa in range(tentativas):
            req = urllib.request.Request(url)
            req.add_header('Authorization', 'Bearer ' + self.chave)
            req.add_header('User-Agent', AGENTE)
            req.add_header('Accept', 'application/json')
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise ErroChaveSgdb() from e
                if e.code == 429:
                    if tentativa < tentativas - 1:
                        espera = int(e.headers.get('Retry-After') or 60)
                        espera = max(1, min(espera, 120))
                        self.avisar(T['sgdb_limite_espera'].format(s=espera))
                        time.sleep(espera)
                        continue
                    raise ErroLimiteSgdb() from e
                if e.code in (500, 502, 503, 504) and tentativa < tentativas - 1:
                    time.sleep(2 * (tentativa + 1))
                    continue
                raise
            except urllib.error.URLError:
                if tentativa < tentativas - 1:
                    time.sleep(2 * (tentativa + 1))
                    continue
                raise
        raise RuntimeError('SteamGridDB: too many retries')

    def buscar(self, nome):
        """The best SteamGridDB game for a name: the exact match when
        there is one, otherwise the first result; None when the search
        finds nothing. Matching is by name only (no md5)."""
        termo = (nome or '').strip()
        if not termo:
            return None
        dados = self._pedido('/search/autocomplete/' + urllib.parse.quote(termo))
        jogos = dados.get('data') or []
        if not isinstance(jogos, list):
            return None
        alvo = termo.casefold()
        for j in jogos:
            if isinstance(j, dict) and str(j.get('name', '')).strip().casefold() == alvo:
                return j
        for j in jogos:
            if isinstance(j, dict):
                return j
        return None

    def imagens(self, tipo_sgdb, game_id, limite=None):
        """The images of a game, best first (the API answers by
        score), with the configured filters. Returns the list
        (possibly empty). `limite` overrides how many the API
        returns (the per-game gallery asks for up to 6); without it,
        the filter default applies."""
        params = self._filtros(tipo_sgdb)
        if limite is not None:
            params['limit'] = str(limite)
        dados = self._pedido(f'/{tipo_sgdb}/game/{game_id}', params=params)
        lista = dados.get('data') or []
        return lista if isinstance(lista, list) else []

    def testar(self):
        """A simple search (mario) just to check the key: True when
        the API answers. A bad key raises ErroChaveSgdb; the limit
        raises ErroLimiteSgdb."""
        self._pedido('/search/autocomplete/mario')
        return True


def _escolher_sgdb(lista):
    """First image, preferring one with no tags when 'Untagged' is on
    (the default): the tag filters (humor/nsfw/epilepsy) already
    excluded the tagged ones, so the first untagged image is usually
    the best one. Falls back to the first image when every image has
    tags, so a game still gets art."""
    if not lista:
        return None
    if sgdb_cfg().get('untagged', True):
        for img in lista:
            if isinstance(img, dict) and not (img.get('tags') or []):
                return img
    return lista[0] if isinstance(lista[0], dict) else None


def _id_jogo_sgdb(sgdb, jogo, cache, chave):
    """The SteamGridDB game id for a game: cached in sgdb_id, so the
    name search happens once; a search with no match is cached too
    (sgdb_sem, 30 days, like the iiDB 'not_found'). None when the
    search finds nothing or the game has no name."""
    agora = time.time()
    entrada = cache.get(chave, {})
    game_id = entrada.get('sgdb_id')
    if game_id:
        return game_id
    if entrada.get('sgdb_sem') and agora - entrada.get('sgdb_sem', 0) < NAO_ACHADO_DIAS * 86400:
        return None
    nome = (jogo.get('nome') or '').strip()
    if not nome:
        return None
    achado = sgdb.buscar(nome)
    if achado is None:
        entrada = dict(entrada)
        entrada['sgdb_sem'] = agora
        cache[chave] = entrada
        return None
    game_id = achado.get('id')
    if not game_id:
        return None
    entrada = dict(entrada)
    entrada['sgdb_id'] = game_id
    cache[chave] = entrada
    return game_id


def listar_sgdb(sgdb, tipo, sistema, jogo, cache, limite=6):
    """The SteamGridDB images for one game (best first, with the
    configured filters, up to `limite`): [] when there is no key, the
    type is not on SteamGridDB, or the search finds nothing. A bad
    key raises ErroChaveSgdb and the limit raises ErroLimiteSgdb;
    other errors (network, server) give [] — that leg just has no
    candidates, and the next source is tried."""
    if sgdb is None or tipo not in SGDB_TIPOS:
        return []
    chave = f"{sistema}/{jogo['md5'] or jogo['nome']}"
    try:
        game_id = _id_jogo_sgdb(sgdb, jogo, cache, chave)
        if not game_id:
            return []
        lista = sgdb.imagens(SGDB_TIPOS[tipo], game_id, limite=limite)
    except (ErroChaveSgdb, ErroLimiteSgdb):
        raise
    except Exception:  # noqa: BLE001 - network/server: no candidates
        return []
    return lista if isinstance(lista, list) else []


def buscar_sgdb(sgdb, tipo, sistema, jogo, cache):
    """SteamGridDB art for one game: (arte, marca) or None. arte is
    the image dict ({'url': ..., 'id': ...}); marca is 'sgdb:<id>'.
    For covers, a picked image (main menu > Escolher imagem do
    jogo, saved in cache.json as 'imagem') wins over the best one;
    when the pick is no longer on SteamGridDB, None is returned so
    the other source can take the game. The game id is saved in
    cache.json (sgdb_id) so the name search happens once; a search
    with no match is saved too (sgdb_sem, 30 days, like the iiDB
    'not_found')."""
    if sgdb is None or tipo not in SGDB_TIPOS:
        return None
    chave = f"{sistema}/{jogo['md5'] or jogo['nome']}"
    game_id = _id_jogo_sgdb(sgdb, jogo, cache, chave)
    if not game_id:
        return None
    lista = sgdb.imagens(SGDB_TIPOS[tipo], game_id)
    if tipo == 'boxart':
        escolha = (cache.get(chave, {}) or {}).get('imagem')
        if escolha and str(escolha).startswith('sgdb:'):
            for img in lista:
                if isinstance(img, dict) and f"sgdb:{img.get('id')}" == escolha:
                    if img.get('url'):
                        return img, escolha
            return None
    arte = _escolher_sgdb(lista)
    if arte is None or not arte.get('url'):
        return None
    return arte, f"sgdb:{arte.get('id')}"


def _marca_arte(arte, fonte):
    """The cache mark of a gallery candidate: 'id:revision' for iiDB,
    'sgdb:<id>' for SteamGridDB — the same marks the batch writes."""
    if fonte == 'sgdb':
        return f"sgdb:{arte.get('id')}"
    return f"{arte.get('id')}:{arte.get('revision')}"


def _sgdb_leg(sgdb, tipo, slot, lote, cache, linhas, solucoes, res_por_chave, parar, antes,
              ja_aplicados=None, ja_aplicado=None):
    """SteamGridDB leg of one batch: tries SGDB for the games in lote
    that have no art yet, and records them in solucoes[chave] =
    (arte, marca, fonte). When antes is True, SGDB is the primary
    source and every game is tried (before the iiDB batch); otherwise
    only the games the iiDB batch left without art (matched without
    art, or not_found — a game the iiDB batch failed on, or never
    asked about, is also tried). Games whose SGDB art for this type
    is already applied (ja_aplicado, e.g. the cached 'sgdb:' mark
    with the file still there) are recorded in ja_aplicados instead
    of being asked again — the run only fetches what changed.
    Returns True when the SGDB leg stopped for the rest of the run
    (bad key or limit): the caller goes on with iiDB only, and the
    reason is already in the report lines."""
    for chave, sistema, jogo in lote:
        if chave in solucoes or parar():
            continue
        if not antes:
            res = res_por_chave.get(chave)
            if res is not None:
                status = (res.get('match') or {}).get('status', res.get('status'))
                if status not in ('matched', 'not_found'):
                    continue
                if status == 'matched' and (res.get('artwork') or {}).get(slot):
                    # Unless the user picked a SteamGridDB cover for
                    # this game: the pick is respected, like an iiDB
                    # pick (buscar_sgdb returns it, or nothing when
                    # it is gone, so iiDB's cover stands).
                    if tipo != 'boxart' or not (cache.get(chave, {}).get('imagem') or '').startswith('sgdb:'):
                        continue
        if ja_aplicado is not None and ja_aplicado(chave, sistema, jogo):
            if ja_aplicados is not None:
                ja_aplicados.add(chave)
            continue
        try:
            achado = buscar_sgdb(sgdb, tipo, sistema, jogo, cache)
        except ErroLimiteSgdb:
            linhas.append(f"{T['rel_erro']}  {T['sgdb_limite']}")
            return True
        except ErroChaveSgdb:
            linhas.append(f"{T['rel_erro']}  {T['sgdb_chave_invalida']}")
            return True
        except Exception as e:  # noqa: BLE001 - network/server: SGDB off for the run
            linhas.append(f"{T['rel_erro']}  SteamGridDB: {e}")
            return True
        if achado is None:
            continue
        arte, marca = achado
        solucoes[chave] = (arte, marca, 'sgdb')
    return False


def baixar(url):
    """Artwork comes from a public URL: no key is sent there (iiDB's rule)."""
    req = urllib.request.Request(url, headers={'User-Agent': AGENTE})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


# The image file names the Batocera/Knulli scraper writes for a game
# (Scraper::getSaveAsPath in batocera-emulationstation): the ROM file
# name without extension, in images/, with a suffix per media field.
# CoverSwap 1.2.7 uses the same names when a game has no field yet,
# so a later scrape finds the file where it expects it.
SUFIXO_CAMPO = {'thumbnail': 'thumb', 'image': 'image',
                'marquee': 'marquee', 'fanart': 'fanart'}


def _caminho_imagem_scraper(pasta, rom_rel, campo):
    """Absolute path of the image file the scraper would use for this
    game and field, or None when there is no ROM path or no suffix
    for the field. '<rom-stem>-<suffix>.png' in the images/ folder,
    next to the ROM folder."""
    if not rom_rel:
        return None
    sufixo = SUFIXO_CAMPO.get(campo)
    base = os.path.splitext(os.path.basename(rom_rel))[0]
    if not sufixo or not base:
        return None
    return os.path.join(pasta, 'images', base + '-' + sufixo + '.png')


def _valor_relativo_scraper(pasta, rom_rel, campo):
    """The gamelist value for the scraper path ('./images/...'), or
    None when it cannot be derived."""
    caminho = _caminho_imagem_scraper(pasta, rom_rel, campo)
    if caminho is None:
        return None
    return './' + os.path.relpath(caminho, pasta).replace(os.sep, '/')


def _inserir_campo_bloco(bloco, campo, valor, substituir=False):
    """Inserts (or fills) one field in a <game>...</game> block.
    Returns the new block, or None when the field is already there
    with a value (with substituir, a different existing value is
    replaced instead — the framing correction of a field pointing
    at a missing file, 1.2.13). The field goes right after the
    <path> line, with the same indentation as the other lines, and
    the rest of the block is left byte-for-byte."""
    mc = re.search(r'<%s>(.*?)</%s>' % (campo, campo), bloco, re.DOTALL)
    if mc is not None:
        atual = mc.group(1).strip()
        if atual and not substituir:
            return None  # already has a value: nothing to write
        if atual == valor:
            return None  # already points there: nothing to write
        return bloco[:mc.start()] + '<%s>%s</%s>' % (
            campo, html.escape(valor), campo) + bloco[mc.end():]
    if re.search(r'<%s\s*/>' % campo, bloco):
        return re.sub(r'<%s\s*/>' % campo, '<%s>%s</%s>' % (
            campo, html.escape(valor), campo), bloco, count=1)
    mp = re.search(r'<path>.*?</path>', bloco, re.DOTALL)
    if mp is None:
        return None
    inicio_linha = bloco.rfind('\n', 0, mp.start()) + 1
    indent = bloco[inicio_linha:mp.start()]
    indentacao = indent if not indent.strip() else '\t\t'
    fim_linha = bloco.find('\n', mp.end())
    if fim_linha == -1:
        return bloco[:mp.end()] + '<%s>%s</%s>' % (
            campo, html.escape(valor), campo) + bloco[mp.end():]
    return (bloco[:fim_linha + 1] + indentacao + '<%s>%s</%s>\n' % (
        campo, html.escape(valor), campo) + bloco[fim_linha + 1:])


def _ler_texto_gamelist(arq):
    """The gamelist text, or None when it is missing, unreadable or
    malformed — a broken file is never touched."""
    if not arq or not os.path.isfile(arq):
        return None
    try:
        with open(arq, encoding='utf-8') as f:
            texto = f.read()
        ET.fromstring(texto)  # well-formedness check
    except (OSError, ValueError, ET.ParseError):
        return None
    return texto


def _bloco_jogo(texto, rom):
    """The <game>...</game> match of the entry whose <path> is rom,
    or None. ScreenScraper writes <game id="...">: attributes on the
    tag are accepted (1.2.9) — never <gameList>, never a
    self-closing <game/>."""
    if not rom:
        return None
    for m in re.finditer(r'<game\b[^>]*(?<!/)>.*?</game>', texto, re.DOTALL):
        mp = re.search(r'<path>(.*?)</path>', m.group(0), re.DOTALL)
        if mp is None:
            continue
        caminho = html.unescape(mp.group(1)).strip()
        if caminho == rom.strip() \
                or os.path.normpath(caminho) == os.path.normpath(rom.strip()):
            return m
    return None


def _gravar_texto_gamelist(arq, texto, novo_texto):
    """Writes novo_texto over the gamelist, backing the file up
    first (gamelist.xml.bak, once per gamelist per run, so the
    backup keeps the state from before this run's first write) and
    recording it in _GAMELISTS_ALTERADOS, so the app restarts
    EmulationStation (killed, so it cannot rewrite the gamelist on
    exit) when you exit, and the fresh ES picks the change up
    (1.2.8). A failed write puts the original text back and
    returns False."""
    try:
        if arq not in _GAMELISTS_COM_BACKUP:
            shutil.copy2(arq, arq + '.bak')
            _GAMELISTS_COM_BACKUP.add(arq)
        with open(arq, 'w', encoding='utf-8') as f:
            f.write(novo_texto)
        _GAMELISTS_ALTERADOS.add(arq)
    except OSError:
        try:
            with open(arq, 'w', encoding='utf-8') as f:
                f.write(texto)
        except OSError:
            pass
        return False
    return True


def _escrever_campo_gamelist(jogo, campo):
    """Writes one media field into this game's <game> entry in its
    gamelist.xml (1.2.7: for games the scraper never wrote a field
    for). The gamelist is backed up first (gamelist.xml.bak, the
    same *.bak pattern the installer uses for the Tools gamelist) —
    once per gamelist per run, so the backup keeps the state from
    before this run's first write, even when several games write
    fields into the same file; only this game's entry is touched,
    and only this field — the rest of the file is left byte-for-byte.
    Returns True when the field is now in the file (or was already
    there with a value). A missing or malformed gamelist, a game
    that cannot be found in it, or any write error returns False
    without changing anything: the original text is written back on
    a failed write. A field actually written here is recorded in
    _GAMELISTS_ALTERADOS, so the app restarts EmulationStation
    (killed, so it cannot rewrite the gamelist on exit) when you
    exit, and the fresh ES picks the new field up (1.2.8)."""
    arq = jogo.get('gamelist')
    rom = jogo.get('rom')
    texto = _ler_texto_gamelist(arq)
    if texto is None or not rom:
        return False
    valor = _valor_relativo_scraper(os.path.dirname(arq), rom, campo)
    if valor is None:
        return False
    alvo = _bloco_jogo(texto, rom)
    if alvo is None:
        return False
    novo_bloco = _inserir_campo_bloco(alvo.group(0), campo, valor)
    if novo_bloco is None:
        return True
    novo_texto = texto[:alvo.start()] + novo_bloco + texto[alvo.end():]
    return _gravar_texto_gamelist(arq, texto, novo_texto)


def _remover_campo_gamelist(gamelist, rom, campo):
    """Removes one media field from a game's <game> entry in its
    gamelist.xml — the Undo of a field the app created for a game
    with no field (1.2.7). The gamelist is backed up first
    (gamelist.xml.bak, once per gamelist per run, the same rule as
    the write side); only this game's entry is touched, and only
    this field — the field's whole line goes away when it sits alone
    on its line, otherwise only the element itself. Returns True
    when the field was there and is now gone, None when there is
    nothing to remove (the gamelist, the game entry, or the field is
    already gone), and False when the field could not be removed (a
    malformed gamelist or a write error): then nothing is changed,
    and the original text is written back on a failed write."""
    if not gamelist or not rom or not os.path.isfile(gamelist):
        return None
    texto = _ler_texto_gamelist(gamelist)
    if texto is None:
        return False
    alvo = _bloco_jogo(texto, rom)
    if alvo is None:
        return None
    bloco = alvo.group(0)
    mc = re.search(r'<%s>(.*?)</%s>|<%s\s*/>' % (campo, campo, campo),
                   bloco, re.DOTALL)
    if mc is None:
        return None  # field already gone: nothing to remove
    inicio_linha = bloco.rfind('\n', 0, mc.start()) + 1
    if bloco[inicio_linha:mc.start()].strip() == '':
        # the field sits alone on its line: take the whole line
        inicio = inicio_linha
        fim = mc.end()
        if fim < len(bloco) and bloco[fim] == '\n':
            fim += 1
    else:
        inicio, fim = mc.start(), mc.end()
    novo_bloco = bloco[:inicio] + bloco[fim:]
    novo_texto = texto[:alvo.start()] + novo_bloco + texto[alvo.end():]
    return _gravar_texto_gamelist(gamelist, texto, novo_texto)


def _valor_campo_bloco(bloco, campo):
    """The current value of one field in a <game> block: the text
    (possibly empty), or None when the field is absent or
    self-closing."""
    mc = re.search(r'<%s>(.*?)</%s>' % (campo, campo), bloco, re.DOTALL)
    if mc is None:
        return None
    return html.unescape(mc.group(1)).strip()


def _apontar_campo_gamelist(jogo, campo, caminho):
    """Points this game's media field at caminho, the cover file
    that is actually on the device (1.2.13: framing a hand-copied
    .jpg cover whose gamelist has no <thumbnail> yet, or whose
    field points at a missing .png). A field that already points
    at an existing file is never overwritten. Returns
    ('existente', None) when nothing needed writing, ('criado',
    None) when the field was absent/empty and was written,
    ('corrigido', valor_anterior) when a value pointing at a
    missing file was replaced — Undo puts valor_anterior back —
    and False when nothing could be written (missing/malformed
    gamelist, game not found, write error; the file is left
    unchanged). Backup and ES-restart recording follow
    _gravar_texto_gamelist, like the field creation."""
    arq = jogo.get('gamelist')
    rom = jogo.get('rom')
    texto = _ler_texto_gamelist(arq)
    if texto is None or not rom:
        return False
    alvo = _bloco_jogo(texto, rom)
    if alvo is None:
        return False
    atual = _valor_campo_bloco(alvo.group(0), campo)
    if atual:
        apontado = atual if os.path.isabs(atual) else os.path.normpath(
            os.path.join(os.path.dirname(arq), atual))
        if os.path.isfile(apontado):
            return 'existente', None
    valor = './' + os.path.relpath(caminho, os.path.dirname(arq)) \
        .replace(os.sep, '/')
    novo_bloco = _inserir_campo_bloco(alvo.group(0), campo, valor,
                                      substituir=True)
    if novo_bloco is None:
        return 'existente', None
    novo_texto = texto[:alvo.start()] + novo_bloco + texto[alvo.end():]
    if not _gravar_texto_gamelist(arq, texto, novo_texto):
        return False
    return ('corrigido', atual) if atual else ('criado', None)


def _definir_campo_gamelist(gamelist, rom, campo, valor):
    """Sets one media field to valor (inserting or replacing) —
    the Undo of a field correction (1.2.13), putting back the
    value the field had before framing pointed it at the real
    cover file. Returns True when the field now holds valor, None
    when there is nothing to set (the gamelist or the game entry
    is gone), and False when it could not be written (a malformed
    gamelist or a write error): then nothing is changed."""
    if not gamelist or not rom or not os.path.isfile(gamelist):
        return None
    texto = _ler_texto_gamelist(gamelist)
    if texto is None:
        return False
    alvo = _bloco_jogo(texto, rom)
    if alvo is None:
        return None
    novo_bloco = _inserir_campo_bloco(alvo.group(0), campo, valor,
                                      substituir=True)
    if novo_bloco is None:
        return True  # already holds valor
    novo_texto = texto[:alvo.start()] + novo_bloco + texto[alvo.end():]
    return _gravar_texto_gamelist(gamelist, texto, novo_texto)


# Gamelists already backed up in this run (see
# _escrever_campo_gamelist): one backup per file per run.
_GAMELISTS_COM_BACKUP = set()


# Gamelists this run changed on disk (a field created by
# _escrever_campo_gamelist, or removed by _remover_campo_gamelist):
# EmulationStation must be restarted for the change to be picked up
# — see reiniciar_es_gamelist (1.2.8).
_GAMELISTS_ALTERADOS = set()
# The set survives the app's own restart (os.execv keeps the
# environment): reiniciar() saves it in COVERSWAP_GAMELISTS_ALTERADOS
# before re-execing, so a mid-session update does not lose the
# pending ES restart.
if os.environ.get('COVERSWAP_GAMELISTS_ALTERADOS'):
    try:
        _GAMELISTS_ALTERADOS.update(
            json.loads(os.environ['COVERSWAP_GAMELISTS_ALTERADOS']))
    except (ValueError, TypeError):
        pass


# ---------------------------------------------------------------- gamelists
def ler_jogos():
    """[(system, rom folder, game dict)] for every game in the
    gamelists. The dict holds the resolved file path of each media
    field that exists, or None: 'capa' is the <thumbnail>, 'marquee'
    the <marquee>, 'fanart' the <fanart> and 'image' the <image>. A
    game with no media field is included too when it has a <path>
    (1.2.7): the field's path is derived from the ROM name with the
    same names the Batocera/Knulli scraper writes (see
    _caminho_imagem_scraper), and 'campos_novos' lists the fields
    that were derived because the gamelist has none. 'rom' is the
    <path> as written in the gamelist, 'gamelist' is the gamelist
    file this game came from. A game with neither a media field nor
    a <path> is skipped (there is nothing to download to). This
    function only reads the gamelist; it never writes it (the field
    is written by _escrever_campo_gamelist, when a download happens)."""
    jogos = []
    if not os.path.isdir(ROMS):
        return jogos
    for sistema in sorted(os.listdir(ROMS)):
        pasta = os.path.join(ROMS, sistema)
        arq = os.path.join(pasta, 'gamelist.xml')
        if sistema in IGNORAR or not os.path.isfile(arq):
            continue
        try:
            raiz = ET.parse(arq).getroot()
        except ET.ParseError:
            continue
        for g in raiz.iter('game'):
            campos = {}
            for campo in ('thumbnail', 'marquee', 'fanart', 'image'):
                valor = (g.findtext(campo) or '').strip()
                if not valor:
                    continue
                campos[campo] = (os.path.normpath(os.path.join(pasta, valor))
                                 if not os.path.isabs(valor) else valor)
            rom = (g.findtext('path') or '').strip()
            if not campos and not rom:
                continue
            jogo = {
                'nome': (g.findtext('name') or '').strip(),
                'md5': (g.findtext('md5') or '').strip().lower(),
                'regiao': (g.findtext('region') or '').strip().lower(),
                'capa': campos.get('thumbnail'),
                'marquee': campos.get('marquee'),
                'fanart': campos.get('fanart'),
                'image': campos.get('image'),
                'rom': rom or None,
                'gamelist': arq,
                'campos_novos': set(),
            }
            for campo, chave in (('thumbnail', 'capa'), ('marquee', 'marquee'),
                                 ('fanart', 'fanart'), ('image', 'image')):
                if jogo[chave] is None and rom:
                    derivado = _caminho_imagem_scraper(pasta, rom, campo)
                    if derivado is not None:
                        jogo[chave] = derivado
                        jogo['campos_novos'].add(chave)
            jogos.append((sistema, pasta, jogo))
    return jogos


def pedido_para(sistema, jogo, candidatos=1, slots=('boxart',)):
    p = {'artwork': 'recommended', 'slots': list(slots), 'candidates_per_slot': candidatos,
         'preferred_console': sistema, 'preferred_artwork_console': sistema}
    if len(jogo['md5']) == 32:
        p['identity'] = {'kind': 'md5', 'value': jogo['md5']}
    if jogo['nome']:
        p['title'] = jogo['nome'][:500]
    # Always a valid label (1.2.8): the API validates preferred_region
    # against an exact list, so a lowercased, Portuguese or short-code
    # gamelist <region> is mapped to the right label, and anything
    # unknown (or missing) becomes World ('no preference').
    p['preferred_region'] = _regiao_iiddb(jogo.get('regiao'))
    return p


# iiDB preferred_region labels, exact case the API validates
# (https://iisu.network/wiki/iidb-developers/fields-options — "Use
# World when you have no preference"; aliases such as US, EU and JP
# are also accepted). A gamelist <region> is free text — the Batocera
# scraper writes it in any case, in Portuguese, or as a short code —
# so the value is normalised before it is sent.
REGIOES_IIDB = ('World', 'USA', 'Europe', 'Japan', 'Australia', 'Asia',
                'Brazil', 'Canada', 'China', 'France', 'Germany',
                'Hong Kong', 'Italy', 'Korea', 'Latin America', 'Mexico',
                'Netherlands', 'New Zealand', 'Russia', 'Scandinavia',
                'South Africa', 'Spain', 'Sweden', 'Taiwan',
                'United Kingdom', 'Unknown')
_REGIAO_ALIASES = {
    'us': 'USA', 'eua': 'USA', 'estados unidos': 'USA',
    'united states': 'USA', 'united states of america': 'USA',
    'america': 'USA',
    'eu': 'Europe', 'europa': 'Europe',
    'jp': 'Japan', 'japao': 'Japan',
    'br': 'Brazil', 'brasil': 'Brazil',
    'wor': 'World',
    'uk': 'United Kingdom', 'reino unido': 'United Kingdom',
    'inglaterra': 'United Kingdom', 'great britain': 'United Kingdom',
    'kr': 'Korea', 'coreia': 'Korea', 'coreia do sul': 'Korea',
    'south korea': 'Korea',
    'cn': 'China',
    'ca': 'Canada',
    'au': 'Australia',
    'fr': 'France', 'franca': 'France',
    'de': 'Germany', 'alemanha': 'Germany',
    'it': 'Italy', 'italia': 'Italy',
    'es': 'Spain', 'espanha': 'Spain',
    'nl': 'Netherlands', 'holanda': 'Netherlands',
    'paises baixos': 'Netherlands',
    'mx': 'Mexico', 'mexico': 'Mexico',
    'ru': 'Russia', 'russia': 'Russia',
    'se': 'Sweden', 'suecia': 'Sweden',
    'tw': 'Taiwan',
    'nz': 'New Zealand', 'nova zelandia': 'New Zealand',
    'za': 'South Africa', 'africa do sul': 'South Africa',
    'hk': 'Hong Kong',
    'latam': 'Latin America', 'america latina': 'Latin America',
    'escandinavia': 'Scandinavia',
    'desconhecido': 'Unknown', 'desconhecida': 'Unknown',
}


def _regiao_iiddb(regiao):
    """The iiDB preferred_region for a gamelist <region> value (1.2.8):
    the API rejects anything outside its label list with
    invalid_request, so the value is matched case-insensitively (and
    without accents) against the labels, then against the short-code
    and Portuguese aliases; anything unknown, or no region at all,
    becomes World, which the API never rejects."""
    if not regiao:
        return 'World'
    chave = unicodedata.normalize('NFKD', str(regiao)).encode(
        'ascii', 'ignore').decode('ascii').strip().lower()
    for rotulo in REGIOES_IIDB:
        if rotulo.lower() == chave:
            return rotulo
    return _REGIAO_ALIASES.get(chave, 'World')


def sistemas_com_jogos():
    """[(system, game count)] for the folders that have a gamelist with
    at least one game with a media field — the systems the app can work on."""
    contagem = {}
    for sistema, _, _ in ler_jogos():
        contagem[sistema] = contagem.get(sistema, 0) + 1
    return sorted(contagem.items())


def sistemas_selecionados(todos):
    """The systems to process: all of them when nothing was picked yet
    (main menu > Escolher sistemas), else only the picked ones that
    still exist."""
    salvos = CONFIG.get('sistemas')
    if not isinstance(salvos, list):
        return list(todos)
    sel = set(salvos)
    return [s for s in todos if s in sel]


# ---------------------------------------------------------------- images
_pygame = None


def _pg():
    global _pygame
    if _pygame is None:
        try:
            import pygame
            _pygame = pygame
        except ImportError:
            _pygame = False
    return _pygame


def _mascara_exterior(pg, moldura, limite=0.25):
    """Mask of the frame's outside: fully transparent pixels connected to
    the image border. Returns a pygame Mask, or None when there is nothing
    to clip (square frame) or the frame is not a closed ring: then the
    outside would be too large, and clipping is skipped so a broken frame
    never eats the cover."""
    w, h = moldura.get_size()
    anel = pg.mask.from_surface(moldura, 1)
    transp = anel.copy()
    transp.invert()
    exterior = pg.mask.Mask((w, h))
    for s in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
              (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]:
        if transp.get_at(s):
            exterior.draw(transp.connected_component(s), (0, 0))
    n = exterior.count()
    if n == 0 or n > limite * w * h:
        return None
    return exterior


def colar_moldura(pg, img, moldura):
    """Pastes the platform border over the cover, scaled to the cover size,
    and clips the cover to the border's shape. Borders are square and
    transparent (iiDB rule) with rounded corners, while covers are square:
    the cover pixels outside the border's outline (fully transparent
    pixels connected to the image border) become transparent, so no square
    corner sticks out past the frame's curve. The cover keeps its full
    size, so no empty gap appears inside the frame. Semi-transparent edge
    pixels of the frame are left alone, keeping the curve smooth.
    Returns img."""
    w, h = img.get_size()
    if moldura.get_size() != (w, h):
        try:
            moldura = pg.transform.smoothscale(moldura, (w, h))
        except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
            moldura = pg.transform.scale(moldura, (w, h))
    exterior = _mascara_exterior(pg, moldura)
    mult = getattr(pg, 'BLEND_RGBA_MULT', None)
    if exterior is not None and mult is not None:
        if not (img.get_flags() & pg.SRCALPHA):
            img = img.convert_alpha()
        mascara = pg.Surface((w, h), pg.SRCALPHA)
        exterior.to_surface(mascara, setcolor=(0, 0, 0, 0),
                            unsetcolor=(255, 255, 255, 255))
        img.blit(mascara, (0, 0), special_flags=mult)
    img.blit(moldura, (0, 0))
    return img


def gravar_capa(dados, destino, url, moldura=None, lado_max=LADO_MAX):
    """Saves the downloaded image over destino, in destino's format (png/jpg).
    Uses pygame to convert and scale down; without it, only same-format files.
    With moldura (a pygame surface), the platform border is pasted over the
    cover first; without pygame the cover is saved without a frame.
    Images wider than lado_max are scaled down (covers use LADO_MAX,
    backgrounds use 1920 so wide fanart keeps its detail). The
    destination folder is created when it does not exist yet (1.2.7:
    the images/ folder of a game that never had a field)."""
    ext = os.path.splitext(destino)[1].lower()
    temp = destino + '.novo'
    pasta_destino = os.path.dirname(destino)
    if pasta_destino:
        os.makedirs(pasta_destino, exist_ok=True)
    pg = _pg()
    if pg:
        dica = os.path.splitext(url.split('?')[0])[1] or '.png'
        img = pg.image.load(io.BytesIO(dados), 'capa' + dica)
        w, h = img.get_size()
        if max(w, h) > lado_max:
            f = lado_max / max(w, h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                img = pg.transform.smoothscale(img, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                img = pg.transform.scale(img, novo)
        if moldura is not None:
            img = colar_moldura(pg, img, moldura)
        pg.image.save(img, temp + ext)
        os.replace(temp + ext, destino)
        return
    assinatura = {'.png': b'\x89PNG', '.jpg': b'\xff\xd8', '.jpeg': b'\xff\xd8'}
    if not dados.startswith(assinatura.get(ext, b'\x00\x00\x00')):
        raise ValueError('formato diferente e sem pygame para converter')
    with open(temp, 'wb') as f:
        f.write(dados)
    os.replace(temp, destino)


def _extensao_imagem(url, dados):
    """Extension of a downloaded image, from its URL or its bytes
    (PNG, JPEG, GIF, WebP). Icons keep their original format."""
    ext = os.path.splitext(url.split('?')[0])[1].lower()
    if ext in ('.png', '.jpg', '.jpeg', '.gif', '.webp'):
        return '.jpg' if ext == '.jpeg' else ext
    if dados.startswith(b'\x89PNG'):
        return '.png'
    if dados.startswith(b'\xff\xd8'):
        return '.jpg'
    if dados.startswith(b'GIF8'):
        return '.gif'
    if dados[:4] == b'RIFF' and dados[8:12] == b'WEBP':
        return '.webp'
    return '.png'


def _nome_arquivo_seguro(nome):
    """A file name safe on any system: letters, digits, space, dash,
    underscore and dot stay; everything else becomes '_'. Falls back
    to 'jogo' when nothing is left."""
    seguro = ''.join(c if c.isalnum() or c in ' -_.' else '_'
                     for c in (nome or '').strip())
    return seguro.strip(' .') or 'jogo'


def _caminho_icone(sistema, jogo, url, dados):
    """Where an icon goes: icones/<system>/<game name>.<original ext>.
    Icons have no gamelist field; they are saved for the user's future
    theme work, and Undo never touches them."""
    nome = _nome_arquivo_seguro(jogo['nome'] or jogo['md5'] or 'jogo')
    return os.path.join(PASTA_ICONES, sistema,
                        nome + _extensao_imagem(url, dados))


def _guardar_tipo(cache, chave, tipo, marca, arquivo=None, capa_tipo=None):
    """Records a downloaded image type in cache.json: the game's entry
    keeps its other types (and the cover pick), only this type's mark
    is replaced. 'arquivo' is the saved file name (icons). 'capa_tipo'
    records which cover variant currently occupies the thumbnail file
    ('boxart', 'iisu_boxart' or 'sgdb'), so a later run of another
    variant does not mistake the file for its own."""
    entrada = dict(cache.get(chave, {}))
    entrada['status'] = 'matched'
    tipos = dict(entrada.get('tipos') or {})
    marca_tipo = {'arte': marca}
    if arquivo:
        marca_tipo['arquivo'] = arquivo
    tipos[tipo] = marca_tipo
    entrada['tipos'] = tipos
    if capa_tipo is not None:
        entrada['capa_tipo'] = capa_tipo
    cache[chave] = entrada


def guardar_original(caminho):
    """Moves the original cover to images/.originais-coverswap/ (only the first time)."""
    pasta = os.path.join(os.path.dirname(caminho), ORIGINAIS)
    copia = os.path.join(pasta, os.path.basename(caminho))
    if os.path.exists(caminho) and not os.path.exists(copia):
        os.makedirs(pasta, exist_ok=True)
        shutil.copy2(caminho, copia)


def desfazer():
    """Restores the original files (images/.originais-coverswap/),
    removes the files and gamelist fields the app created for
    games with no field (1.2.7, recorded in cache.json 'criados')
    and puts back the old value of a field framing corrected to
    point at the real cover file (1.2.13, 'valor_anterior' in the
    record; that cover file itself pre-existed and is restored
    from its backup, never deleted).
    Icons are never touched. Returns (restaurados, removidos):
    restored original files, and created file/field pairs removed —
    a pair counts when its file and/or its field was actually
    removed. A missing gamelist, a game entry that is gone, or a
    file that is already gone is skipped without error, and the rest
    still runs; a field that cannot be removed (malformed gamelist
    or write error) is logged, its file is left alone, and the rest
    still runs. The removals are written to relatorio.txt (CAMPO
    REMOVIDO / ARQUIVO REMOVIDO). The gamelist is backed up before
    the first removal in each file (gamelist.xml.bak, once per
    gamelist per run). cache.json is deleted at the end, like
    before, so a second Undo has nothing left to remove."""
    restaurados = 0
    removidos = 0
    linhas = []
    if os.path.isdir(ROMS):
        for raiz, pastas, arquivos in os.walk(ROMS):
            if os.path.basename(raiz) != ORIGINAIS:
                continue
            for a in arquivos:
                shutil.copy2(os.path.join(raiz, a), os.path.join(os.path.dirname(raiz), a))
                restaurados += 1
            shutil.rmtree(raiz)
    cache = ler_cache()
    criados = cache.get('criados')
    if isinstance(criados, list):
        for reg in criados:
            if not isinstance(reg, dict):
                continue
            sistema = reg.get('sistema') or ''
            nome = reg.get('jogo') or reg.get('md5') or '?'
            campo = reg.get('campo')
            gamelist = reg.get('gamelist')
            rom = reg.get('rom')
            arquivo = reg.get('arquivo')
            tirou_alguma = False
            valor_anterior = reg.get('valor_anterior')
            if campo and gamelist and rom and valor_anterior:
                # A field correction (1.2.13): the field existed and
                # pointed at a missing file; framing pointed it at
                # the real cover. Undo puts the old value back and
                # never deletes the cover file, which pre-existed.
                estado = _definir_campo_gamelist(gamelist, rom, campo,
                                                 valor_anterior)
                if estado is True:
                    linhas.append(f"{T['rel_campo_restaurado']}  {sistema}  {nome}  ({campo})")
                    tirou_alguma = True
                elif estado is False:
                    linhas.append(f"{T['rel_erro']}  {sistema}  {nome}: {T['erro_gamelist']}")
                    continue
                if tirou_alguma:
                    removidos += 1
                continue
            if campo and gamelist and rom:
                estado = _remover_campo_gamelist(gamelist, rom, campo)
                if estado is True:
                    linhas.append(f"{T['rel_campo_removido']}  {sistema}  {nome}  ({campo})")
                    tirou_alguma = True
                elif estado is False:
                    linhas.append(f"{T['rel_erro']}  {sistema}  {nome}: {T['erro_gamelist']}")
                    continue
            if arquivo and os.path.isfile(arquivo):
                try:
                    os.remove(arquivo)
                except OSError as e:
                    linhas.append(f"{T['rel_erro']}  {sistema}  {nome}: {e}")
                    continue
                linhas.append(f"{T['rel_arquivo_removido']}  {sistema}  {nome}  ({campo})")
                tirou_alguma = True
            if tirou_alguma:
                removidos += 1
    if linhas:
        try:
            with open(ARQ_RELATORIO, 'a', encoding='utf-8') as f:
                f.write(f"CoverSwap {VERSAO} - {time.strftime('%Y-%m-%d %H:%M')} "
                        f"({T['desfazer']})\n")
                f.write('\n'.join(sorted(linhas)) + '\n')
        except OSError:
            pass
    if os.path.exists(ARQ_CACHE):
        os.remove(ARQ_CACHE)
    return restaurados, removidos


def _pasta_backup_capas(roms=None):
    """Where the resize keeps the original covers:
    system/covers-backup/, next to the roms folder (on the device,
    /userdata/system/covers-backup/). CAPAS_BACKUP overrides it
    (testing)."""
    env = os.environ.get('CAPAS_BACKUP')
    if env:
        return env
    base = os.path.dirname(os.path.abspath(roms or ROMS))
    return os.path.join(base, 'system', 'covers-backup')


def _listar_thumbs(roms=None):
    """[(system, path)] of every *-thumb.png cover, top level of each
    system's images/ folder only — the covers, nothing else (no
    fanart, marquee or screenshot, and never the originals kept in
    images/.originais-coverswap/)."""
    roms = roms or ROMS
    arquivos = []
    try:
        sistemas = sorted(os.listdir(roms))
    except OSError:
        return arquivos
    for sistema in sistemas:
        pasta = os.path.join(roms, sistema, 'images')
        try:
            nomes = sorted(os.listdir(pasta))
        except OSError:
            continue
        for nome in nomes:
            if nome.endswith('-thumb.png'):
                caminho = os.path.join(pasta, nome)
                if os.path.isfile(caminho):
                    arquivos.append((sistema, caminho))
    return arquivos


def reduzir_capas(progresso=None, parar=None, roms=None, backup=None):
    """Shrinks every *-thumb.png cover larger than LADO_CAPA_REDUZIDA
    down to that size, same name and PNG format, swapped in
    atomically (tmp + replace). The originals go to
    system/covers-backup/<system>/, never overwriting a backup that
    is already there, so running it again after downloading new
    covers is safe (covers already at 512px are skipped). Free space
    for the backup plus a margin is checked before anything is
    touched. gamelist.xml and the other image types are never
    touched, and Undo does not restore these originals (they live
    outside images/.originais-coverswap/).

    Needs PIL (Pillow), imported here so the rest of the app never
    depends on it: without PIL it returns status 'sem_pil' and
    changes nothing. progresso(sistema, feitos, total, caminho) is
    called before each cover; parar() returning True stops between
    covers (what was already resized stays resized).

    Returns a dict: status ('ok', 'sem_pil' or 'sem_espaco'), total
    covers found, reduzidas, antes/depois in bytes (only the resized
    ones), erros and parado."""
    cont = {'status': 'ok', 'total': 0, 'reduzidas': 0, 'antes': 0,
            'depois': 0, 'erros': 0, 'parado': False}
    try:
        from PIL import Image
    except ImportError:
        cont['status'] = 'sem_pil'
        return cont
    roms = roms or ROMS
    backup = backup or _pasta_backup_capas(roms)
    arquivos = _listar_thumbs(roms)
    cont['total'] = len(arquivos)
    total_bytes = 0
    for _, caminho in arquivos:
        try:
            total_bytes += os.path.getsize(caminho)
        except OSError:
            pass
    try:
        livre = shutil.disk_usage(roms if os.path.isdir(roms)
                                  else os.path.dirname(os.path.abspath(roms))).free
    except OSError:
        livre = 0
    if livre < total_bytes + 200 * 1024 * 1024:
        cont['status'] = 'sem_espaco'
        return cont
    for i, (sistema, caminho) in enumerate(arquivos, 1):
        if parar is not None and parar():
            cont['parado'] = True
            break
        if progresso is not None:
            progresso(sistema, i, len(arquivos), caminho)
        try:
            with Image.open(caminho) as img:
                if max(img.size) <= LADO_CAPA_REDUZIDA:
                    continue
                pasta_backup = os.path.join(backup, sistema)
                destino = os.path.join(pasta_backup, os.path.basename(caminho))
                if not os.path.exists(destino):
                    os.makedirs(pasta_backup, exist_ok=True)
                    shutil.copy2(caminho, destino)
                antes = os.path.getsize(caminho)
                img.thumbnail((LADO_CAPA_REDUZIDA, LADO_CAPA_REDUZIDA),
                              Image.LANCZOS)
                tmp = caminho + '.tmp'
                img.save(tmp, 'PNG', optimize=True)
            os.replace(tmp, caminho)
            cont['antes'] += antes
            cont['depois'] += os.path.getsize(caminho)
            cont['reduzidas'] += 1
        except Exception:  # noqa: BLE001 - one bad cover never stops the rest
            cont['erros'] += 1
            try:
                os.remove(caminho + '.tmp')
            except OSError:
                pass
    return cont


def _listar_backup_capas(backup=None, roms=None):
    """[(system, backup path, current cover path)] of every original
    the resize kept: system/covers-backup/<system>/*-thumb.png, whose
    current cover lives in roms/<system>/images/ with the same name."""
    backup = backup or _pasta_backup_capas(roms)
    arquivos = []
    try:
        sistemas = sorted(os.listdir(backup))
    except OSError:
        return arquivos
    for sistema in sistemas:
        pasta = os.path.join(backup, sistema)
        try:
            nomes = sorted(os.listdir(pasta))
        except OSError:
            continue
        for nome in nomes:
            if nome.endswith('-thumb.png'):
                caminho = os.path.join(pasta, nome)
                if os.path.isfile(caminho):
                    atual = os.path.join(roms or ROMS, sistema, 'images', nome)
                    arquivos.append((sistema, caminho, atual))
    return arquivos


def planejar_restaurar_capas(roms=None, backup=None):
    """Splits the kept originals for Aplicar > Restaurar tamanho
    original das capas (1.2.12): 'restaurar' (current cover present
    and shrunk, longest side up to LADO_CAPA_REDUZIDA), 'grandes'
    (current cover already larger than that — possibly re-downloaded
    new art, never overwritten), 'sem_capa' (no current cover) and
    'erros' (current cover unreadable). Needs PIL to read the
    current sizes, like the resize: without it, status 'sem_pil'
    and empty lists. 'bytes' is the total size of the originals
    that would come back."""
    plano = {'status': 'ok', 'restaurar': [], 'grandes': [],
             'sem_capa': [], 'erros': [], 'bytes': 0}
    try:
        from PIL import Image
    except ImportError:
        plano['status'] = 'sem_pil'
        return plano
    for sistema, guardada, atual in _listar_backup_capas(backup, roms):
        item = (sistema, guardada, atual)
        if not os.path.isfile(atual):
            plano['sem_capa'].append(item)
            continue
        try:
            with Image.open(atual) as img:
                tamanho = max(img.size)
        except Exception:  # noqa: BLE001 - unreadable: skip, keep the backup
            plano['erros'].append(item)
            continue
        if tamanho > LADO_CAPA_REDUZIDA:
            plano['grandes'].append(item)
        else:
            plano['restaurar'].append(item)
            try:
                plano['bytes'] += os.path.getsize(guardada)
            except OSError:
                pass
    return plano


def restaurar_capas(progresso=None, parar=None, roms=None, backup=None,
                    plano=None):
    """Restores the original cover sizes the resize shrank (Aplicar >
    Restaurar tamanho original das capas, 1.2.12): each kept original
    in system/covers-backup/<system>/ goes back over its current
    cover, only when that cover exists and is still shrunk (longest
    side up to LADO_CAPA_REDUZIDA) — re-checked at restore time, so
    a cover re-downloaded since the plan is never overwritten. The
    swap is atomic (tmp + replace) and a successfully restored
    original is consumed: its backup file is removed, so a future
    shrink keeps a fresh copy of the restored original. A failed
    restore keeps its backup and counts as an error; a backup that
    was not restored is never deleted. Cancel stops between covers,
    leaving every file consistent.

    Needs PIL (Pillow), like the resize: without it, status
    'sem_pil' and nothing is touched. progresso(sistema, feitos,
    total, caminho) is called once at the start (feitos 0, caminho
    None) and after each cover with the restored cover's path, so
    the screen advances cover by cover showing the last one done.
    Returns counters: status, restauradas, puladas_grandes,
    sem_capa, erros, parado and bytes restored."""
    cont = {'status': 'ok', 'restauradas': 0, 'puladas_grandes': 0,
            'sem_capa': 0, 'erros': 0, 'parado': False, 'bytes': 0}
    try:
        from PIL import Image
    except ImportError:
        cont['status'] = 'sem_pil'
        return cont
    if plano is None:
        plano = planejar_restaurar_capas(roms, backup)
    cont['puladas_grandes'] = len(plano['grandes'])
    cont['sem_capa'] = len(plano['sem_capa'])
    cont['erros'] = len(plano['erros'])
    total = len(plano['restaurar'])
    if progresso is not None:
        progresso('', 0, total, None)
    feitos = 0
    for sistema, guardada, atual in plano['restaurar']:
        if parar is not None and parar():
            cont['parado'] = True
            break
        feitos += 1
        try:
            if not os.path.isfile(atual):
                cont['sem_capa'] += 1
            else:
                with Image.open(atual) as img:
                    tamanho = max(img.size)
                if tamanho > LADO_CAPA_REDUZIDA:
                    cont['puladas_grandes'] += 1
                else:
                    tmp = atual + '.tmp'
                    shutil.copy2(guardada, tmp)
                    os.replace(tmp, atual)
                    cont['restauradas'] += 1
                    try:
                        cont['bytes'] += os.path.getsize(atual)
                    except OSError:
                        pass
                    # The backup is consumed only after the restore
                    # landed; if removing it fails, the cover stays
                    # restored and the kept copy is skipped next time
                    # (the cover is large again), never overwritten.
                    try:
                        os.remove(guardada)
                    except OSError:
                        cont['erros'] += 1
        except Exception:  # noqa: BLE001 - one bad cover never stops the rest
            cont['erros'] += 1
            try:
                os.remove(atual + '.tmp')
            except OSError:
                pass
        if progresso is not None:
            progresso(sistema, feitos, total, atual)
    return cont


# ---------------------------------------------------------------- framing
# Aplicar > Emoldurar capas (1.2.12): paste the system's frame,
# rounded corners included, onto a cover that is already on the
# device — one game, a whole system, or a loose image file. The
# composition is gravar_capa's, identical to a download's: same name
# and format, so a .jpg keeps black clipped corners and a .png keeps
# them transparent, and gamelist fields never break. The original is
# backed up first (guardar_original, first original wins), so
# "Desfazer trocas" restores it byte-for-byte — for a loose file the
# backup sits in .originais-coverswap/ next to the file, which
# desfazer() already walks under ROMS.
EXTENSOES_IMAGEM_SOLTA = ('.jpg', '.jpeg', '.png')


def capa_existente(jogo):
    """Path of the game's cover file that is actually on the
    device, or None. jogo['capa'] is the gamelist <thumbnail>
    value or the derived scraper path (always .png); a cover
    copied by hand may sit next to it with another extension
    (.jpg/.jpeg, any case — 1.2.13, Antonio's manual Super
    Nintendo cover), so when the expected file is missing the
    same stem is tried with the other image extensions, the
    expected extension first (a .PNG where a .png was expected).
    Framing and marker paths only: downloads keep writing to
    jogo['capa'] exactly as before."""
    capa = jogo.get('capa')
    if not capa:
        return None
    if os.path.isfile(capa):
        return capa
    pasta = os.path.dirname(capa)
    raiz, ext = os.path.splitext(os.path.basename(capa))
    ext = ext.lower()
    ordem = ([ext] if ext in EXTENSOES_IMAGEM_SOLTA else []) + \
        [e for e in EXTENSOES_IMAGEM_SOLTA if e != ext]
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return None
    for extensao in ordem:
        for nome in nomes:
            nome_raiz, nome_ext = os.path.splitext(nome)
            if nome_raiz == raiz and nome_ext.lower() == extensao:
                caminho = os.path.join(pasta, nome)
                if os.path.isfile(caminho):
                    return caminho
    return None


def _chave_jogo(sistema, jogo):
    """The cache.json key of a game, as the download flow writes it."""
    return f"{sistema}/{jogo['md5'] or jogo['nome']}"


def capa_ja_emoldurada(cache, sistema, jogo):
    """True when the cache says this game's cover was applied with a
    frame (the 'moldura' mark the download and the framing write)
    and the cover file is still there. A cover framed outside the
    app has no mark and cannot be recognized."""
    entrada = cache.get(_chave_jogo(sistema, jogo), {})
    return bool(entrada.get('moldura')) and capa_existente(jogo) is not None


def _registrar_moldura(cache, sistema, jogo, marca):
    """Records in cache.json that this game's cover now carries the
    frame 'marca', keeping the rest of the entry (applied art, pick,
    other types). A manual cover never downloaded gets an entry with
    only the mark; the download flow treats it as unknown and still
    offers to replace the cover later."""
    chave = _chave_jogo(sistema, jogo)
    entrada = dict(cache.get(chave, {}))
    entrada['moldura'] = marca
    cache[chave] = entrada


def obter_moldura(api, sistema, cache):
    """(surface, marca) of the frame chosen for this system — the
    molduras/ cache file when it is current, fetched the same way
    the download flow fetches it (buscar_molduras) when it is not.
    (None, None) when the system has no frame on iiDB or the lookup
    failed: the caller shows a message and changes nothing. An
    invalid key still raises ErroChave, like the download flow."""
    linhas = []
    superficies, _tem, marcas = buscar_molduras(api, [sistema], cache,
                                                False, linhas)
    sup = superficies.get(sistema)
    if sup is None:
        return None, None
    return sup, marcas.get(sistema)


def emoldurar_arquivo(caminho, moldura):
    """Pastes the frame over the image file at caminho, in place:
    same name, same format, rounded corners clipped by the frame's
    shape — the exact composition gravar_capa gives a downloaded
    cover (including the LADO_MAX downscale). The original is backed
    up first (guardar_original: .originais-coverswap/ next to the
    file, never overwriting an existing backup), so Undo restores
    it. The image is loaded once before anything is touched, so a
    corrupt file raises with the original and the backup folder
    untouched. Without pygame it raises: framing is composition,
    there is no same-format shortcut."""
    pg = _pg()
    if not pg:
        raise ValueError('sem pygame para emoldurar')
    with open(caminho, 'rb') as f:
        dados = f.read()
    ext = os.path.splitext(caminho)[1].lower() or '.png'
    pg.image.load(io.BytesIO(dados), 'capa' + ext)   # validate first
    guardar_original(caminho)
    gravar_capa(dados, caminho, caminho, moldura)


def _apontar_capa_e_registrar(cache, sistema, jogo, caminho):
    """After framing the cover file caminho: if the gamelist
    <thumbnail> is absent or points at a missing file, point it at
    caminho so EmulationStation reliably shows the framed cover,
    recording the creation/correction in 'criados' so Undo removes
    the field or puts the old value back (1.2.13). The cover file
    itself pre-existed, so the record carries no file to delete.
    Best-effort: a field that cannot be written never unframes the
    cover."""
    resultado = _apontar_campo_gamelist(jogo, 'thumbnail', caminho)
    if resultado is False or resultado[0] == 'existente':
        return
    _registrar_criado(cache, sistema, jogo, 'thumbnail', None,
                      valor_anterior=resultado[1])


def emoldurar_capa_jogo(sistema, jogo, moldura, marca, cache):
    """Frames one game's current cover in place and records the
    frame mark in the cache, so the batch run skips it later and
    the single run can warn about a second frame. The cover file
    is the one actually on the device (capa_existente: a
    hand-copied .jpg counts, 1.2.13), and afterwards the
    <thumbnail> is pointed at it when it was absent or pointed at
    a missing file."""
    caminho = capa_existente(jogo)
    if caminho is None:
        raise ValueError(T['emoldurar_sem_capa_arquivo'])
    emoldurar_arquivo(caminho, moldura)
    _apontar_capa_e_registrar(cache, sistema, jogo, caminho)
    _registrar_moldura(cache, sistema, jogo, marca)


def _jogo_da_capa(caminho, jogos=None):
    """(sistema, jogo) whose cover file is caminho, or None: a loose
    file that happens to be a game's cover is treated like that
    game's cover (double-frame warning, cache mark). The exact
    <thumbnail>/derived path wins; only then does the
    sibling-extension fallback count (1.2.13), so a hand-copied
    .jpg next to a missing .png still matches its game."""
    alvo = os.path.normpath(os.path.abspath(caminho))
    todos = jogos if jogos is not None else ler_jogos()
    for sistema, _pasta, jogo in todos:
        capa = jogo.get('capa')
        if capa and os.path.normpath(os.path.abspath(capa)) == alvo:
            return sistema, jogo
    for sistema, _pasta, jogo in todos:
        existente = capa_existente(jogo)
        if existente and os.path.normpath(os.path.abspath(existente)) == alvo:
            return sistema, jogo
    return None


def emoldurar_arquivo_solto(caminho, moldura, marca, cache, jogos=None):
    """Frames a loose image file in place (backup next to it, Undo
    restores it). When the file is some game's cover, that game's
    cache entry gets the frame mark too, and its <thumbnail> is
    pointed at the file when it was absent or pointed at a
    missing file (1.2.13). Returns the (sistema, jogo) it matched,
    or None."""
    emoldurar_arquivo(caminho, moldura)
    achado = _jogo_da_capa(caminho, jogos)
    if achado is not None:
        _apontar_capa_e_registrar(cache, achado[0], achado[1], caminho)
        _registrar_moldura(cache, achado[0], achado[1], marca)
    return achado


def planejar_emoldurar_sistema(sistema, cache, jogos=None):
    """Splits a system's games for the whole-system framing:
    'emoldurar' (cover file present, no frame mark), 'ja' (already
    framed by the app, per the cache — skipped) and 'sem_arquivo'
    (no cover file on the device — skipped). Two games sharing one
    cover file frame it once; the second counts as already framed,
    so a shared file never gets a double frame."""
    plano = {'emoldurar': [], 'ja': [], 'sem_arquivo': []}
    vistos = set()
    for sis, _pasta, jogo in (jogos if jogos is not None else ler_jogos()):
        if sis != sistema:
            continue
        capa = capa_existente(jogo)
        if capa is None:
            plano['sem_arquivo'].append(jogo)
        elif capa_ja_emoldurada(cache, sistema, jogo) \
                or os.path.normpath(os.path.abspath(capa)) in vistos:
            plano['ja'].append(jogo)
        else:
            vistos.add(os.path.normpath(os.path.abspath(capa)))
            plano['emoldurar'].append(jogo)
    return plano


def emoldurar_sistema(sistema, moldura, marca, cache, progresso=None,
                      parar=None, plano=None, jogos=None):
    """Frames every cover of a system that the plan says to frame,
    one by one. progresso(sistema, feitos, total, jogo) is called
    once at the start (feitos 0, jogo None) and after each cover
    with the game just framed, so the screen advances cover by
    cover showing the last one done, like the 1.2.11 download.
    parar() returning True stops between covers (what was framed
    stays framed). One bad cover counts as an error and never stops
    the rest. Returns counters: emolduradas, puladas_ja,
    sem_arquivo, erros, parado and nomes (framed game names, for
    the report). The cache marks are updated in place; the caller
    saves the cache."""
    if plano is None:
        plano = planejar_emoldurar_sistema(sistema, cache, jogos)
    cont = {'emolduradas': 0, 'puladas_ja': len(plano['ja']),
            'sem_arquivo': len(plano['sem_arquivo']), 'erros': 0,
            'parado': False, 'nomes': []}
    total = len(plano['emoldurar'])
    if progresso is not None:
        progresso(sistema, 0, total, None)
    for jogo in plano['emoldurar']:
        if parar is not None and parar():
            cont['parado'] = True
            break
        try:
            emoldurar_capa_jogo(sistema, jogo, moldura, marca, cache)
            cont['emolduradas'] += 1
            cont['nomes'].append(jogo['nome'] or jogo['md5'] or '?')
        except Exception:  # noqa: BLE001 - one bad cover never stops the rest
            cont['erros'] += 1
        if progresso is not None:
            progresso(sistema, cont['emolduradas'] + cont['erros'], total, jogo)
    return cont


def listar_pasta_imagens(pasta):
    """[(nome, caminho, eh_pasta)] for the loose-file browser:
    folders first, then .jpg/.jpeg/.png files, each alphabetical.
    Hidden entries (dot names, including the .originais-coverswap/
    backups) never show. An unreadable folder lists as empty."""
    pastas, arquivos = [], []
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return []
    for nome in nomes:
        if nome.startswith('.'):
            continue
        caminho = os.path.join(pasta, nome)
        if os.path.isdir(caminho):
            pastas.append((nome, caminho, True))
        elif os.path.isfile(caminho) \
                and os.path.splitext(nome)[1].lower() in EXTENSOES_IMAGEM_SOLTA:
            arquivos.append((nome, caminho, False))
    pastas.sort(key=lambda item: item[0].lower())
    arquivos.sort(key=lambda item: item[0].lower())
    return pastas + arquivos


def _relatorio_emoldurar(sistema, nomes):
    """Appends the framed covers to relatorio.txt, like desfazer()
    appends its removals. Best-effort: a report that cannot be
    written never undoes the framing."""
    if not nomes:
        return
    linhas = [f"{T['rel_emoldurada']}  {sistema}  {nome}" for nome in nomes]
    try:
        with open(ARQ_RELATORIO, 'a', encoding='utf-8') as f:
            f.write(f"CoverSwap {VERSAO} - {time.strftime('%Y-%m-%d %H:%M')} "
                    f"({T['emoldurar_capas']})\n")
            f.write('\n'.join(sorted(linhas)) + '\n')
    except OSError:
        pass


# ---------------------------------------------------------------- main job
def ler_cache():
    try:
        with open(ARQ_CACHE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def gravar_cache(cache):
    with open(ARQ_CACHE + '.novo', 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False)
    os.replace(ARQ_CACHE + '.novo', ARQ_CACHE)


def _registrar_criado(cache, sistema, jogo, campo, arquivo,
                      valor_anterior=None):
    """Records a file+field the app created for a game with no field
    (1.2.7), in cache.json under 'criados', so Undo can remove them
    later: {sistema, jogo, md5, rom, campo, arquivo, gamelist}.
    Framing a pre-existing cover whose field was absent or pointed
    at a missing file records arquivo=None (nothing to delete) and,
    for a corrected value, valor_anterior for Undo to put back
    (1.2.13). Only recorded creations are ever removed by Undo — a
    file or field that was already there is never touched. The
    record is written together with the rest of the cache at the
    end of the run (or batch); an interrupted run may lose it, like
    any other cache update. Icons are never recorded: they have no
    gamelist field."""
    criados = cache.get('criados')
    if not isinstance(criados, list):
        criados = cache['criados'] = []
    if any(isinstance(r, dict) and r.get('arquivo') == arquivo
           and r.get('campo') == campo
           and r.get('gamelist') == jogo.get('gamelist')
           and r.get('rom') == jogo.get('rom') for r in criados):
        return
    criados.append({'sistema': sistema,
                    'jogo': jogo.get('nome') or jogo.get('md5'),
                    'md5': jogo.get('md5'), 'rom': jogo.get('rom'),
                    'campo': campo, 'arquivo': arquivo,
                    'gamelist': jogo.get('gamelist'),
                    'valor_anterior': valor_anterior})


def buscar_molduras(api, sistemas, cache, simular, linhas):
    """One platform border per system, resolved in batches of LOTE.

    Returns (superficies, tem, marcas): superficies maps system -> the
    loaded pygame surface (real runs only); tem is the set of systems
    that have a border on iiDB; marcas maps system -> 'id:revision' of
    the border that will be applied. When a frame was picked for a
    system (main menu > Escolher moldura, saved in config.json), that
    one is used; otherwise the recommended one (the first candidate).
    A border is downloaded once and kept in molduras/<sistema>.png; the
    cache.json entry 'moldura:<sistema>' (id:revision) tells whether the
    saved file is still current, so a second run of the same system does
    not download it again. Systems without a border are left alone,
    without error. A failed platform lookup leaves every system without
    a border (logged, covers still swap); an invalid key still raises
    ErroChave. Opaque "borders" (no transparency) are ignored: pasting
    one would hide the cover."""
    superficies = {}
    tem = set()
    marcas = {}
    if not sistemas:
        return superficies, tem, marcas
    try:
        resultados = []
        for i in range(0, len(sistemas), LOTE):
            resultados += api.resolver_plataformas(sistemas[i:i + LOTE], candidatos=6)
    except ErroChave:
        raise
    except Exception as e:  # noqa: BLE001 - borders are optional, covers still swap
        linhas.append(f"{T['rel_erro']}  {T['molduras']}: {e}")
        return superficies, tem, marcas
    pg = _pg()
    escolhidas = CONFIG.get('molduras_escolhidas')
    if not isinstance(escolhidas, dict):
        escolhidas = {}
    for sistema, res in zip(sistemas, resultados):
        bordas = (res.get('artwork') or {}).get('platform_border') or []
        if not bordas:
            continue
        arte = bordas[0]
        escolhida = escolhidas.get(sistema)
        if escolhida is not None:
            for b in bordas:
                if str(b.get('id')) == str(escolhida):
                    arte = b
                    break
        tem.add(sistema)
        marca = f"{arte.get('id')}:{arte.get('revision')}"
        marcas[sistema] = marca
        if simular or not pg:
            continue
        arquivo = os.path.join(PASTA_MOLDURAS, sistema + '.png')
        entrada = cache.get(f'moldura:{sistema}', {})
        if entrada.get('marca') != marca or not os.path.isfile(arquivo):
            try:
                dados = baixar(arte['url'])
                os.makedirs(PASTA_MOLDURAS, exist_ok=True)
                with open(arquivo + '.novo', 'wb') as f:
                    f.write(dados)
                os.replace(arquivo + '.novo', arquivo)
                cache[f'moldura:{sistema}'] = {'marca': marca}
            except Exception as e:  # noqa: BLE001 - this system stays frameless
                linhas.append(f"{T['rel_erro']}  {sistema}  {T['molduras']}: {e}")
                tem.discard(sistema)
                marcas.pop(sistema, None)
                continue
        try:
            sup = pg.image.load(arquivo)
        except Exception as e:  # noqa: BLE001 - corrupt cache file: drop it, retry next run
            linhas.append(f"{T['rel_erro']}  {sistema}  {T['molduras']}: {e}")
            tem.discard(sistema)
            marcas.pop(sistema, None)
            try:
                os.remove(arquivo)
            except OSError:
                pass
            continue
        if not (sup.get_flags() & pg.SRCALPHA) and sup.get_colorkey() is None:
            tem.discard(sistema)
            marcas.pop(sistema, None)
            continue
        superficies[sistema] = sup
    return superficies, tem, marcas


def processar(api, simular, progresso, parar, sgdb=None):
    """progresso(texto, feitos, total); parar() -> True to stop. Returns the counters.
    sgdb is a Sgdb instance (or None when there is no SteamGridDB
    key): per batch, the configured sources are tried in order
    (primary, then secondary) — SteamGridDB by name, one game at a
    time, iiDB in batches of 25. The frame is pasted on SteamGridDB
    covers too; the per-game pick can come from either source, and
    the batch respects it (a SteamGridDB pick is kept, like an iiDB
    pick, while it is still applied)."""
    cont = dict(trocadas=0, iguais=0, sem_capa=0, nao_achados=0, incertos=0, erros=0)
    linhas = []
    cache = ler_cache()
    agora = time.time()
    jogos = ler_jogos()
    todos = sorted({s for s, _, _ in jogos})
    selecionados = sistemas_selecionados(todos)
    if 'sistemas' in CONFIG and not selecionados:
        linhas.append(T['nenhum_sistema'])
        return cont, linhas, False
    if selecionados != todos:
        sel = set(selecionados)
        jogos = [j for j in jogos if j[0] in sel]
    jogos = [j for j in jogos if j[2].get('capa')]
    ordem = ordem_fontes('boxart', sgdb is not None)
    usar_sgdb = 'sgdb' in ordem
    sgdb_off = False
    pendentes = []
    iiddb_falta = set()
    for sistema, pasta, jogo in jogos:
        chave = f"{sistema}/{jogo['md5'] or jogo['nome']}"
        c = cache.get(chave, {})
        if c.get('status') == 'not_found' and agora - c.get('quando', 0) < NAO_ACHADO_DIAS * 86400:
            if usar_sgdb and not (c.get('sgdb_sem') and agora - c.get('sgdb_sem', 0) < NAO_ACHADO_DIAS * 86400):
                # iiDB doesn't know this game, but SteamGridDB was
                # never tried for it: let it through (iiDB won't be
                # asked again for it in this run).
                pendentes.append((chave, sistema, jogo))
                iiddb_falta.add(chave)
                continue
            cont['nao_achados'] += 1
            continue
        pendentes.append((chave, sistema, jogo))
    total = len(pendentes)
    feitos = 0
    ultima_capa = None   # (nome, caminho) da última capa baixada
    superficies, tem_moldura, aplicadas, marcas_moldura = {}, set(), set(), {}
    if molduras_ligadas() and pendentes:
        sistemas = sorted({s for _, s, _ in pendentes})
        superficies, tem_moldura, marcas_moldura = buscar_molduras(api, sistemas, cache, simular, linhas)
        aplicadas = tem_moldura if simular else set(superficies)
        for s in sistemas:
            linhas.append(f"{T['rel_moldura'] if s in aplicadas else T['rel_sem_moldura']}  {s}")
        linhas.append(T['resumo_moldura'].format(com=len(aplicadas),
                                                 sem=len(sistemas) - len(aplicadas)))

    def _ja_aplicado_sgdb(chave, sistema, jogo):
        """True when this game's cover is already the SteamGridDB one
        (cached 'sgdb:' mark, same frame, file still there): the SGDB
        leg skips it, so a run only fetches what changed."""
        entrada = cache.get(chave, {})
        if not (entrada.get('arte') or '').startswith('sgdb:'):
            return False
        if entrada.get('capa_tipo', 'boxart') != 'sgdb':
            return False
        if not os.path.exists(jogo['capa']):
            return False
        marca_moldura = marcas_moldura.get(sistema) if sistema in aplicadas else None
        return entrada.get('moldura') == marca_moldura

    for i in range(0, total, LOTE):
        if parar():
            return cont, linhas, True
        lote = pendentes[i:i + LOTE]
        # The preview only ever shows a cover that was just
        # downloaded (ultima_capa); before the first one it stays
        # empty, and it holds until the next download lands.
        progresso(T['sistema'].format(sis=lote[0][1], i=feitos + 1, n=total), feitos, total,
                  capa=ultima_capa)
        solucoes = {}   # chave -> (arte, marca, fonte)
        ja_aplicados = set()
        # SteamGridDB first when it is the primary source.
        if usar_sgdb and not sgdb_off and ordem[0] == 'sgdb':
            sgdb_off = _sgdb_leg(sgdb, 'boxart', 'boxart', lote, cache, linhas,
                                 solucoes, {}, parar, antes=True,
                                 ja_aplicados=ja_aplicados,
                                 ja_aplicado=_ja_aplicado_sgdb)
        # iiDB batch for the games without art yet.
        alvos = [(chave, sistema, jogo) for chave, sistema, jogo in lote
                 if chave not in solucoes and chave not in ja_aplicados
                 and 'iiddb' in ordem and chave not in iiddb_falta]
        res_por_chave = {}
        falha_iiddb = set()
        if alvos:
            pedidos = []
            for _, s, j in alvos:
                chave_pedido = f"{s}/{j['md5'] or j['nome']}"
                n_cand = 6 if cache.get(chave_pedido, {}).get('imagem') else 1
                pedidos.append(pedido_para(s, j, candidatos=n_cand))
            try:
                resultados = api.resolver(pedidos)
                res_por_chave = {c: r for (c, _, _), r in zip(alvos, resultados)}
            except ErroChave:
                raise
            except Exception as e:  # noqa: BLE001 - network/server: report and go on
                falha_iiddb = {c for c, _, _ in alvos}
                linhas += [f"{T['rel_erro']}  {s}  {j['nome']}: {e}" for _, s, j in alvos]
                # SteamGridDB may still find art for them below.
        # SteamGridDB for the games iiDB left without a cover (or
        # never knew), when it is the secondary source.
        if usar_sgdb and not sgdb_off and ordem[0] != 'sgdb':
            sgdb_off = _sgdb_leg(sgdb, 'boxart', 'boxart', lote, cache, linhas,
                                 solucoes, res_por_chave, parar, antes=False,
                                 ja_aplicados=ja_aplicados,
                                 ja_aplicado=_ja_aplicado_sgdb)
        anterior = None
        for chave, sistema, jogo in lote:
            if anterior is not None:
                # The previous game just finished: advance the
                # counter/bar now (not only at the batch edges) and
                # show its cover if it was the one just downloaded.
                progresso(T['sistema'].format(sis=anterior, i=min(feitos + 1, total),
                                              n=total),
                          feitos, total, capa=ultima_capa)
            if parar():
                break
            feitos += 1
            anterior = sistema
            if chave in ja_aplicados:
                # The SteamGridDB cover is already applied.
                cont['iguais'] += 1
                continue
            com_moldura = sistema in aplicadas
            marca_moldura = marcas_moldura.get(sistema) if com_moldura else None
            if chave in solucoes:
                arte, marca, fonte = solucoes[chave]
            else:
                res = res_por_chave.get(chave)
                if res is None:
                    if chave in falha_iiddb:
                        # iiDB batch failed and SteamGridDB found
                        # nothing: the error line is already above.
                        cont['erros'] += 1
                        continue
                    if chave in iiddb_falta:
                        cont['nao_achados'] += 1
                        linhas.append(f"{T['rel_nao_achado']}  {sistema}  {jogo['nome']}")
                        continue
                    # iiDB is not a source: SteamGridDB found nothing.
                    cont['sem_capa'] += 1
                    linhas.append(f"{T['rel_sem_capa']}  {sistema}  {jogo['nome']}")
                    continue
                status = (res.get('match') or {}).get('status', res.get('status'))
                if status == 'not_found':
                    cont['nao_achados'] += 1
                    novo = {'status': 'not_found', 'quando': agora}
                    if cache.get(chave, {}).get('imagem'):
                        novo['imagem'] = cache[chave]['imagem']
                    if cache.get(chave, {}).get('tipos'):
                        novo['tipos'] = cache[chave]['tipos']
                    _preservar_sgdb(cache, chave, novo)
                    cache[chave] = novo
                    linhas.append(f"{T['rel_nao_achado']}  {sistema}  {jogo['nome']}")
                    continue
                if status == 'needs_choice':
                    cont['incertos'] += 1
                    linhas.append(f"{T['rel_incerto']}  {sistema}  {jogo['nome']} ({res.get('candidate_count', '?')} {T['opcoes']})")
                    continue
                if status != 'matched':
                    cont['erros'] += 1
                    linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {json.dumps(res)[:200]}")
                    continue
                capas = (res.get('artwork') or {}).get('boxart') or []
                if not capas:
                    cont['sem_capa'] += 1
                    linhas.append(f"{T['rel_sem_capa']}  {sistema}  {jogo['nome']}")
                    continue
                arte = capas[0]
                escolha = cache.get(chave, {}).get('imagem')
                if escolha:
                    # The game has a picked cover (main menu > Escolher imagem
                    # do jogo): use it when it is still among the candidates.
                    for c in capas:
                        if f"{c.get('id')}:{c.get('revision')}" == escolha:
                            arte = c
                            break
                    else:
                        linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: "
                                       f"{T['imagem_escolhida_falta']}")
                marca = f"{arte['id']}:{arte['revision']}"
                fonte = 'iiddb'
            capa_tipo_esperado = 'sgdb' if fonte == 'sgdb' else 'boxart'
            if cache.get(chave, {}).get('arte') == marca and os.path.exists(jogo['capa']) \
                    and cache.get(chave, {}).get('moldura') == marca_moldura \
                    and cache.get(chave, {}).get('capa_tipo', 'boxart') == capa_tipo_esperado:
                cont['iguais'] += 1
                continue
            if simular:
                cont['trocadas'] += 1
                linhas.append(f"{T['rel_trocaria']}  {sistema}  {jogo['nome']}  <- {arte['url']}"
                             f"{T['com_moldura'] if com_moldura else ''}  ({FONTE_NOME[fonte]})")
                continue
            try:
                dados = baixar(arte['url'])
                if 'capa' in jogo.get('campos_novos', ()):
                    # No <thumbnail> in the gamelist yet: write the
                    # field first (with backup), so the downloaded
                    # cover has somewhere to be found; a failed write
                    # changes nothing and counts as an error.
                    if not _escrever_campo_gamelist(jogo, 'thumbnail'):
                        raise ValueError(T['erro_gamelist'])
                    linhas.append(f"{T['rel_campo_criado']}  {sistema}  {jogo['nome']}  (thumbnail)")
                guardar_original(jogo['capa'])
                gravar_capa(dados, jogo['capa'], arte['url'], superficies.get(sistema))
                if 'capa' in jogo.get('campos_novos', ()):
                    # Record the file+field this run created, so
                    # Undo can remove them later (there was no
                    # original to restore).
                    _registrar_criado(cache, sistema, jogo, 'thumbnail', jogo['capa'])
                cont['trocadas'] += 1
                ultima_capa = (jogo['nome'], jogo['capa'])
                novo = {'status': 'matched', 'arte': marca, 'moldura': marca_moldura,
                        'capa_tipo': capa_tipo_esperado}
                if cache.get(chave, {}).get('imagem'):
                    novo['imagem'] = cache[chave]['imagem']
                if cache.get(chave, {}).get('tipos'):
                    novo['tipos'] = cache[chave]['tipos']
                _preservar_sgdb(cache, chave, novo)
                cache[chave] = novo
                linhas.append(f"{T['rel_trocada']}  {sistema}  {jogo['nome']}"
                             f"{T['com_moldura'] if com_moldura else ''}  ({FONTE_NOME[fonte]})")
            except Exception as e:  # noqa: BLE001
                cont['erros'] += 1
                linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {e}")
        if not simular:
            gravar_cache(cache)
        progresso(T['sistema'].format(sis=lote[-1][1], i=feitos, n=total), feitos, total,
                  capa=ultima_capa)
        time.sleep(PAUSA)
    return cont, linhas, False


def processar_tipo(api, tipo, progresso, parar, sgdb=None):
    """Downloads one image type for the selected systems (main menu >
    Baixar imagens), overwriting the file the gamelist points to. A
    game with no field is downloaded too when it has a ROM path
    (1.2.7): the file goes to the path the Batocera/Knulli scraper
    would use, and the field is written into that game's gamelist
    entry (with a backup of gamelist.xml first). A game with the
    field but a missing file is downloaded too. A game with neither
    a field nor a ROM path is skipped and listed in relatorio.txt.
    iiSU box arts get no frame: the border is already baked in, so
    no platform border is downloaded or pasted for them. Icons have
    no gamelist field: they go to icones/<system>/, named after the
    game, in their original format, and Undo never touches them. sgdb is a Sgdb instance (or
    None when there is no SteamGridDB key): per batch, the configured
    sources are tried in order (primary, then secondary) — SteamGridDB
    by name, one game at a time, iiDB in batches of 25. Screenshots
    and iiSU box arts are iiDB-only (SteamGridDB has neither). Covers
    ('boxart') respect the per-game pick (main menu > Escolher imagem
    do jogo), like the main batch, and get the platform border pasted
    on top when frames are on. Returns
    (cont, linhas, parado), like processar; cont has the same keys,
    plus 'pulados'."""
    info = TIPOS[tipo]
    campo = info['campo']
    chave_campo = info['chave']
    rotulo = T[info['rotulo']]
    cont = dict(trocadas=0, iguais=0, sem_capa=0, nao_achados=0, incertos=0, erros=0, pulados=0)
    linhas = []
    cache = ler_cache()
    agora = time.time()
    jogos = ler_jogos()
    todos = sorted({s for s, _, _ in jogos})
    selecionados = sistemas_selecionados(todos)
    if 'sistemas' in CONFIG and not selecionados:
        linhas.append(T['nenhum_sistema'])
        return cont, linhas, False
    if selecionados != todos:
        sel = set(selecionados)
        jogos = [j for j in jogos if j[0] in sel]
    elegiveis = []
    for sistema, pasta, jogo in jogos:
        if tipo == 'icon':
            elegiveis.append((sistema, jogo))
            continue
        alvo = jogo.get(chave_campo)
        if alvo is None:
            # No field and no ROM path to derive one from (1.2.7):
            # there is nowhere to download to.
            cont['pulados'] += 1
            linhas.append(f"{T['rel_pulado']}  {sistema}  {jogo['nome']} "
                         f"({T['sem_campo'].format(campo=campo)})")
            continue
        # A field with a missing file is downloaded too (1.2.7), and
        # a derived path is written into the gamelist when the file
        # is saved, so these games are eligible like the others.
        elegiveis.append((sistema, jogo))
    ordem = ordem_fontes(tipo, sgdb is not None)
    usar_sgdb = 'sgdb' in ordem
    sgdb_off = False
    pendentes = []
    iiddb_falta = set()
    for sistema, jogo in elegiveis:
        chave = f"{sistema}/{jogo['md5'] or jogo['nome']}"
        c = cache.get(chave, {})
        if c.get('status') == 'not_found' and agora - c.get('quando', 0) < NAO_ACHADO_DIAS * 86400:
            if usar_sgdb and not (c.get('sgdb_sem') and agora - c.get('sgdb_sem', 0) < NAO_ACHADO_DIAS * 86400):
                # iiDB doesn't know this game, but SteamGridDB was
                # never tried for it: let it through (iiDB won't be
                # asked again for it in this run).
                pendentes.append((chave, sistema, jogo))
                iiddb_falta.add(chave)
                continue
            cont['nao_achados'] += 1
            continue
        pendentes.append((chave, sistema, jogo))
    total = len(pendentes)
    feitos = 0
    ultima_capa = None   # (nome, caminho) da última imagem baixada
    # Covers get the platform border, like the main batch: the frame
    # is downloaded once per system (only 'boxart' — the other types
    # have no frame, and iiSU box arts have it baked in).
    superficies, tem_moldura, aplicadas, marcas_moldura = {}, set(), set(), {}
    if tipo == 'boxart' and molduras_ligadas() and pendentes:
        sistemas = sorted({s for _, s, _ in pendentes})
        superficies, tem_moldura, marcas_moldura = buscar_molduras(api, sistemas, cache, False, linhas)
        aplicadas = set(superficies)
        for s in sistemas:
            linhas.append(f"{T['rel_moldura'] if s in aplicadas else T['rel_sem_moldura']}  {s}")
        linhas.append(T['resumo_moldura'].format(com=len(aplicadas),
                                                 sem=len(sistemas) - len(aplicadas)))

    def _ja_aplicado_sgdb(chave, sistema, jogo):
        """True when this game's image of this type is already the
        SteamGridDB one (cached 'sgdb:' mark, file still there): the
        SGDB leg skips it, so a run only fetches what changed."""
        entrada = (cache.get(chave, {}) or {}).get('tipos', {}).get(tipo, {})
        if not (entrada.get('arte') or '').startswith('sgdb:'):
            return False
        if tipo == 'icon':
            arquivo = entrada.get('arquivo')
            return bool(arquivo) and os.path.isfile(
                os.path.join(PASTA_ICONES, sistema, arquivo))
        alvo = jogo.get(chave_campo)
        return alvo is not None and os.path.exists(alvo)

    for i in range(0, total, LOTE):
        if parar():
            return cont, linhas, True
        lote = pendentes[i:i + LOTE]
        # Same preview rule as processar: only the image just
        # downloaded shows, and it holds until the next one lands.
        progresso(T['sistema'].format(sis=lote[0][1], i=feitos + 1, n=total), feitos, total,
                  capa=ultima_capa)
        solucoes = {}   # chave -> (arte, marca, fonte)
        ja_aplicados = set()
        # SteamGridDB first when it is the primary source.
        if usar_sgdb and not sgdb_off and ordem[0] == 'sgdb':
            sgdb_off = _sgdb_leg(sgdb, tipo, info['slot'], lote, cache, linhas,
                                 solucoes, {}, parar, antes=True,
                                 ja_aplicados=ja_aplicados,
                                 ja_aplicado=_ja_aplicado_sgdb)
        # iiDB batch for the games without art yet.
        alvos = [(chave, sistema, jogo) for chave, sistema, jogo in lote
                 if chave not in solucoes and chave not in ja_aplicados
                 and 'iiddb' in ordem and chave not in iiddb_falta]
        res_por_chave = {}
        falha_iiddb = set()
        if alvos:
            # A game with a picked cover needs all its candidates, so
            # the pick can be found among them (like the main batch).
            pedidos = [pedido_para(s, j, slots=[info['slot']],
                                   candidatos=6 if tipo == 'boxart'
                                   and (cache.get(c, {}) or {}).get('imagem')
                                   else 1)
                       for c, s, j in alvos]
            try:
                resultados = api.resolver(pedidos)
                res_por_chave = {c: r for (c, _, _), r in zip(alvos, resultados)}
            except ErroChave:
                raise
            except Exception as e:  # noqa: BLE001 - network/server: report and go on
                falha_iiddb = {c for c, _, _ in alvos}
                linhas += [f"{T['rel_erro']}  {s}  {j['nome']}: {e}" for _, s, j in alvos]
                # SteamGridDB may still find art for them below.
        # SteamGridDB for the games iiDB left without art (or never
        # knew), when it is the secondary source.
        if usar_sgdb and not sgdb_off and ordem[0] != 'sgdb':
            sgdb_off = _sgdb_leg(sgdb, tipo, info['slot'], lote, cache, linhas,
                                 solucoes, res_por_chave, parar, antes=False,
                                 ja_aplicados=ja_aplicados,
                                 ja_aplicado=_ja_aplicado_sgdb)
        anterior = None
        for chave, sistema, jogo in lote:
            if anterior is not None:
                # Per-image progress, like processar: the counter
                # and bar advance as each game finishes, not only
                # at the batch edges.
                progresso(T['sistema'].format(sis=anterior, i=min(feitos + 1, total),
                                              n=total),
                          feitos, total, capa=ultima_capa)
            if parar():
                break
            feitos += 1
            anterior = sistema
            if chave in ja_aplicados:
                # The SteamGridDB image is already applied.
                cont['iguais'] += 1
                continue
            if chave in solucoes:
                arte, marca, fonte = solucoes[chave]
            else:
                res = res_por_chave.get(chave)
                if res is None:
                    if chave in falha_iiddb:
                        # iiDB batch failed and SteamGridDB found
                        # nothing: the error line is already above.
                        cont['erros'] += 1
                        continue
                    if chave in iiddb_falta:
                        cont['nao_achados'] += 1
                        linhas.append(f"{T['rel_nao_achado']}  {sistema}  {jogo['nome']}")
                        continue
                    # iiDB is not a source: SteamGridDB found nothing.
                    cont['sem_capa'] += 1
                    linhas.append(f"{T['rel_sem_tipo'].format(tipo=rotulo)}  {sistema}  {jogo['nome']}")
                    continue
                status = (res.get('match') or {}).get('status', res.get('status'))
                if status == 'not_found':
                    cont['nao_achados'] += 1
                    novo = dict(cache.get(chave, {}))
                    novo.update({'status': 'not_found', 'quando': agora})
                    cache[chave] = novo
                    linhas.append(f"{T['rel_nao_achado']}  {sistema}  {jogo['nome']}")
                    continue
                if status == 'needs_choice':
                    cont['incertos'] += 1
                    linhas.append(f"{T['rel_incerto']}  {sistema}  {jogo['nome']} ({res.get('candidate_count', '?')} {T['opcoes']})")
                    continue
                if status != 'matched':
                    cont['erros'] += 1
                    linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {json.dumps(res)[:200]}")
                    continue
                artes = (res.get('artwork') or {}).get(info['slot']) or []
                if not artes:
                    cont['sem_capa'] += 1
                    linhas.append(f"{T['rel_sem_tipo'].format(tipo=rotulo)}  {sistema}  {jogo['nome']}")
                    continue
                arte = artes[0]
                if tipo == 'boxart':
                    # The game has a picked cover (main menu > Escolher
                    # imagem do jogo): use it when it is still among
                    # the candidates, like the main batch does.
                    escolha = (cache.get(chave, {}) or {}).get('imagem')
                    if escolha:
                        for c in artes:
                            if f"{c.get('id')}:{c.get('revision')}" == escolha:
                                arte = c
                                break
                        else:
                            linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: "
                                           f"{T['imagem_escolhida_falta']}")
                marca = f"{arte['id']}:{arte['revision']}"
                fonte = 'iiddb'
            entrada_tipo = (cache.get(chave, {}) or {}).get('tipos', {}).get(tipo, {})
            if tipo == 'icon':
                arquivo = entrada_tipo.get('arquivo')
                destino = os.path.join(PASTA_ICONES, sistema, arquivo) if arquivo else None
                if entrada_tipo.get('arte') == marca and destino and os.path.isfile(destino):
                    cont['iguais'] += 1
                    continue
                try:
                    dados = baixar(arte['url'])
                    destino = _caminho_icone(sistema, jogo, arte['url'], dados)
                    os.makedirs(os.path.dirname(destino), exist_ok=True)
                    with open(destino + '.novo', 'wb') as f:
                        f.write(dados)
                    os.replace(destino + '.novo', destino)
                except Exception as e:  # noqa: BLE001
                    cont['erros'] += 1
                    linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {e}")
                    continue
                cont['trocadas'] += 1
                ultima_capa = (jogo['nome'], destino)
                _guardar_tipo(cache, chave, tipo, marca,
                              arquivo=os.path.basename(destino))
                linhas.append(f"{T['rel_trocada']}  {sistema}  {jogo['nome']}  ({FONTE_NOME[fonte]})")
                continue
            alvo = jogo.get(chave_campo)
            com_moldura = tipo == 'boxart' and sistema in aplicadas
            marca_moldura = marcas_moldura.get(sistema) if com_moldura else None
            if entrada_tipo.get('arte') == marca and os.path.exists(alvo) \
                    and (tipo != 'iisu_boxart'
                         or cache.get(chave, {}).get('capa_tipo') == 'iisu_boxart') \
                    and (tipo != 'boxart'
                         or cache.get(chave, {}).get('moldura') == marca_moldura):
                cont['iguais'] += 1
                continue
            try:
                dados = baixar(arte['url'])
                if chave_campo in jogo.get('campos_novos', ()):
                    # No field in the gamelist yet: write it first
                    # (with backup), so the downloaded image has
                    # somewhere to be found; a failed write changes
                    # nothing and counts as an error.
                    if not _escrever_campo_gamelist(jogo, campo):
                        raise ValueError(T['erro_gamelist'])
                    linhas.append(f"{T['rel_campo_criado']}  {sistema}  {jogo['nome']}  ({campo})")
                guardar_original(alvo)
                gravar_capa(dados, alvo, arte['url'],
                            moldura=superficies.get(sistema) if com_moldura else None,
                            lado_max=1920 if tipo == 'background' else LADO_MAX)
                if chave_campo in jogo.get('campos_novos', ()):
                    # Record the file+field this run created, so
                    # Undo can remove them later (there was no
                    # original to restore).
                    _registrar_criado(cache, sistema, jogo, campo, alvo)
                cont['trocadas'] += 1
                ultima_capa = (jogo['nome'], alvo)
                _guardar_tipo(cache, chave, tipo, marca,
                              capa_tipo='iisu_boxart' if tipo == 'iisu_boxart' else None)
                if tipo == 'boxart':
                    # The frame mark of the thumbnail file, like the
                    # main batch records it: a frame change is noticed
                    # on the next run.
                    cache[chave]['moldura'] = marca_moldura
                linhas.append(f"{T['rel_trocada']}  {sistema}  {jogo['nome']}"
                             f"{T['com_moldura'] if com_moldura else ''}  ({FONTE_NOME[fonte]})")
            except Exception as e:  # noqa: BLE001
                cont['erros'] += 1
                linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {e}")
        gravar_cache(cache)
        progresso(T['sistema'].format(sis=lote[-1][1], i=feitos, n=total), feitos, total,
                  capa=ultima_capa)
        time.sleep(PAUSA)
    return cont, linhas, False


def escrever_relatorio(cont, linhas, simular, tipo=None):
    rotulo = f" - {T[TIPOS[tipo]['rotulo']]}" if tipo else ''
    with open(ARQ_RELATORIO, 'w', encoding='utf-8') as f:
        f.write(f"CoverSwap {VERSAO} - {time.strftime('%Y-%m-%d %H:%M')}"
                f"{T['simulacao'] if simular else ''}{rotulo}\n")
        if tipo:
            f.write(T['resumo_tipo'].format(tipo=T[TIPOS[tipo]['rotulo']], **cont) + '\n'
                    + T['resumo2'].format(**cont) + '\n\n')
        else:
            f.write(T['resumo'].format(**cont) + '\n' + T['resumo2'].format(**cont) + '\n\n')
        f.write('\n'.join(sorted(linhas)) + '\n')
        f.write('\n' + T['relatorio_rodape'] + '\n')


def ler_chave():
    return _ler_arquivo_chave(ARQ_CHAVE, ARQ_CHAVE_ANTIGA)


# ---------------------------------------------------------------- update (GitHub releases)
# Numbered versions (vX.Y.Z): the app checks the latest release on
# GitHub, and when there is a newer one it downloads the release
# tarball, replaces coverswap.py and the CoverSwap files in tools/
# (never gamelist.xml, key-iidb.txt, config.json, cache.json, molduras/
# or the originals) and restarts itself. Cutting a release is in the
# README.
# The version is checked on the normal GitHub web page
# (github.com/.../releases/latest), which redirects to
# /releases/tag/vX.Y.Z — the GitHub API is NOT used for the version:
# it can answer 403 when its unauthenticated limit (60/hour per IP)
# is spent, and the check failed on the device because of it. The
# release notes are fetched from the API as a best-effort extra and
# may be missing; the update never depends on the API.
GITHUB_WEB_LATEST = 'https://github.com/NunoWired/CoverSwap/releases/latest'
GITHUB_API_RELEASE = 'https://api.github.com/repos/NunoWired/coverswap/releases/latest'
GITHUB_TARBALL = 'https://codeload.github.com/NunoWired/coverswap/tar.gz/refs/tags/{tag}'


def analisar_versao(texto):
    """'v1.2.3' or '1.2' -> (1, 2, 3); anything that is not a plain
    dotted number -> None (a tag like that is never an update)."""
    if not isinstance(texto, str):
        return None
    texto = texto.strip()
    if texto[:1] in ('v', 'V'):
        texto = texto[1:]
    partes = texto.split('.')
    if not 1 <= len(partes) <= 3:
        return None
    try:
        numeros = tuple(int(p) for p in partes)
    except ValueError:
        return None
    if any(n < 0 for n in numeros):
        return None
    return numeros + (0,) * (3 - len(numeros))


def comparar_versoes(a, b):
    """-1 when a < b, 0 when equal, 1 when a > b (number tuples, padded)."""
    n = max(len(a), len(b))
    a = a + (0,) * (n - len(a))
    b = b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def formatar_versao(tupla):
    return '.'.join(str(n) for n in tupla)


def buscar_notas(abrir=None):
    """Release notes, best-effort, from the GitHub API. Any failure
    (the API can answer 403 when its unauthenticated limit is spent)
    returns '' — the update decision never depends on the API."""
    abrir = abrir or urllib.request.urlopen
    req = urllib.request.Request(
        GITHUB_API_RELEASE,
        headers={'User-Agent': AGENTE, 'Accept': 'application/vnd.github+json'})
    try:
        with abrir(req, timeout=5) as r:
            dados = json.loads(r.read().decode('utf-8'))
    except Exception:  # noqa: BLE001 - notes are optional
        return ''
    if not isinstance(dados, dict):
        return ''
    return str(dados.get('body') or '')


def consultar_release(abrir=None):
    """The latest GitHub release: {'tag': 'v1.1.0', 'notas': '...'}.
    The version comes from the web page (github.com/.../releases/latest),
    which redirects to /releases/tag/vX.Y.Z — only the final URL is
    read, not the page body. The notes come from the API as a
    best-effort extra (buscar_notas) and may be empty. Raises URLError
    when there is no connection, ValueError when the answer is not
    usable (HTTP error or no tag in the redirect)."""
    abrir = abrir or urllib.request.urlopen
    req = urllib.request.Request(GITHUB_WEB_LATEST, headers={'User-Agent': AGENTE})
    try:
        with abrir(req, timeout=10) as r:
            url_final = r.geturl()
    except urllib.error.HTTPError as e:
        raise ValueError(f'GitHub: HTTP {e.code}') from e
    marcador = '/releases/tag/'
    if marcador not in url_final:
        raise ValueError('GitHub: sem redirecionamento para a tag')
    tag = url_final.split(marcador, 1)[1].split('/')[0].split('?')[0].strip()
    if not tag:
        raise ValueError('GitHub: sem tag')
    return {'tag': tag, 'notas': buscar_notas(abrir)}


# The files for the CoverSwap entry itself (launcher + images),
# relative to the system-menu folder (roms/ports/ before 1.2.6,
# roms/tools/ now).
ARQUIVOS_ENTRADA = ('CoverSwap.sh', 'images/CoverSwap-thumb.png',
                    'images/CoverSwap-thumb-quadrado.png',
                    'images/CoverSwap-marquee.png')
CAMINHO_ENTRADA = './CoverSwap.sh'  # <path> of the CoverSwap game


def _ler_bloco_entrada(texto):
    """The <game>...</game> block of the CoverSwap entry in a gamelist
    text, or None when the entry is not there."""
    if not texto or CAMINHO_ENTRADA not in texto:
        return None
    pos = texto.find(CAMINHO_ENTRADA)
    inicio = texto.rfind('<game>', 0, pos)
    fim = texto.find('</game>', pos)
    if inicio < 0 or fim < 0:
        return None
    return texto[inicio:fim + len('</game>')]


def _garantir_entrada_tools(bloco, modelo):
    """Makes sure roms/tools/gamelist.xml has the CoverSwap game:
    writes the template when there is no gamelist yet, inserts the
    <game> block before </gameList> when the entry is missing, does
    nothing when it is already there. Returns True when the Tools
    gamelist now has the entry. Only the CoverSwap entry itself is
    touched — never any game's data."""
    ferramentas = os.path.join(ROMS, 'tools', 'gamelist.xml')
    try:
        if not os.path.isfile(ferramentas):
            os.makedirs(os.path.dirname(ferramentas), exist_ok=True)
            with open(ferramentas, 'w', encoding='utf-8') as f:
                f.write(modelo if modelo else
                        '<?xml version="1.0"?>\n<gameList>\n' + bloco +
                        '\n</gameList>\n')
            return True
        with open(ferramentas, encoding='utf-8') as f:
            texto = f.read()
        if CAMINHO_ENTRADA in texto:
            return True
        if '</gameList>' not in texto:
            return False
        with open(ferramentas, 'w', encoding='utf-8') as f:
            f.write(texto.replace('</gameList>', bloco + '\n</gameList>', 1))
        return True
    except OSError:
        return False


def migrar_para_tools(modelo=None):
    """One-time move of CoverSwap itself from Ports to Tools (1.2.6):
    copies the entry files from roms/ports/ to roms/tools/, makes sure
    roms/tools/gamelist.xml has the CoverSwap game, and removes the old
    Ports entry and files. Idempotent and best-effort: returns True
    when it removed anything from Ports, False otherwise; never raises.
    modelo is the full tools/gamelist.xml template text (from the
    release tarball when called from the updater); without it, the
    <game> block is taken from the old Ports gamelist. The old Ports
    traces are only removed after the Tools entry is in place, so a
    failed migration leaves the app working where it was."""
    try:
        ports_dir = os.path.join(ROMS, 'ports')
        tools_dir = os.path.join(ROMS, 'tools')
        gamelist_ports = os.path.join(ports_dir, 'gamelist.xml')
        bloco = _ler_bloco_entrada(modelo) if modelo else None
        texto_ports = None
        if os.path.isfile(gamelist_ports):
            try:
                with open(gamelist_ports, encoding='utf-8') as f:
                    texto_ports = f.read()
            except OSError:
                texto_ports = None
        if bloco is None and texto_ports is not None:
            bloco = _ler_bloco_entrada(texto_ports)
        if bloco is None:
            return False
        # 1. Copy the entry files to Tools (the launcher + the images).
        for rel in ARQUIVOS_ENTRADA:
            origem = os.path.join(ports_dir, *rel.split('/'))
            destino = os.path.join(tools_dir, *rel.split('/'))
            if os.path.isfile(origem) and not os.path.isfile(destino):
                try:
                    os.makedirs(os.path.dirname(destino), exist_ok=True)
                    shutil.copy2(origem, destino)
                    if rel == 'CoverSwap.sh':
                        os.chmod(destino, 0o755)
                except OSError:
                    return False
        # 2. Make sure the Tools gamelist has the entry; without it the
        # app would be nowhere, so stop here and retry next time.
        if not _garantir_entrada_tools(bloco, modelo):
            return False
        # 3. Only now remove the old Ports traces.
        removeu = False
        if texto_ports is not None:
            bloco_ports = _ler_bloco_entrada(texto_ports)
            if bloco_ports is not None:
                try:
                    with open(gamelist_ports, 'w', encoding='utf-8') as f:
                        f.write(texto_ports.replace(bloco_ports, '', 1))
                    removeu = True
                except OSError:
                    pass
        for rel in ARQUIVOS_ENTRADA:
            caminho = os.path.join(ports_dir, *rel.split('/'))
            try:
                if os.path.isfile(caminho):
                    os.remove(caminho)
                    removeu = True
            except OSError:
                pass
        return removeu
    except Exception:  # noqa: BLE001 - migration never fails the app
        return False


def aplicar_atualizacao(dados, tag):
    """Replaces coverswap.py and the CoverSwap files in tools/ with the
    ones from the release tarball (bytes), and puts the app's own
    images next to coverswap.py too. Then it puts back the CoverSwap
    image chosen in Settings > Imagem do CoverSwap — the tarball's
    rectangular thumb would otherwise replace a chosen square one.
    Returns the new version string. Never touches gamelist.xml,
    key-iidb.txt, config.json, cache.json, molduras/ or the
    originals. The tarball's own VERSAO must match the release tag;
    anything else raises ValueError."""
    nova = analisar_versao(tag)
    if nova is None:
        raise ValueError('tag inválida')
    try:
        tar = tarfile.open(fileobj=io.BytesIO(dados), mode='r:gz')
    except Exception as e:
        raise ValueError('pacote inválido') from e
    with tar:
        membros = [m for m in tar.getmembers() if m.isfile()]
        arq_py = None
        for m in membros:
            if m.name == 'coverswap.py' or m.name.endswith('/coverswap.py'):
                arq_py = m
                break
        if arq_py is None:
            raise ValueError('pacote sem coverswap.py')
        novo_py = tar.extractfile(arq_py).read()
        if not novo_py or b'VERSAO' not in novo_py:
            raise ValueError('coverswap.py inválido')
        versao_tar = None
        for linha in novo_py.decode('utf-8', 'replace').splitlines():
            linha = linha.strip()
            if linha.startswith('VERSAO'):
                try:
                    versao_tar = analisar_versao(
                        linha.split('=', 1)[1].strip().strip('\'"'))
                except (IndexError, ValueError):
                    versao_tar = None
                break
        if versao_tar != nova:
            raise ValueError('a versão do pacote não é a da release')
        caminho_py = os.path.join(PASTA, 'coverswap.py')
        temp_py = caminho_py + '.novo'
        with open(temp_py, 'wb') as f:
            f.write(novo_py)
        if os.path.isfile(caminho_py):
            shutil.copy2(caminho_py, caminho_py + '.bak')
        os.replace(temp_py, caminho_py)
        # The tarball's own gamelist.xml is only a template: its <game>
        # block is merged into roms/tools/gamelist.xml by
        # migrar_para_tools() below, never written over an existing
        # gamelist.
        modelo_tools = None
        for m in membros:
            partes = m.name.split('/')
            if 'ports' not in partes:
                continue
            rel = '/'.join(partes[partes.index('ports') + 1:])
            if not rel or '..' in partes:
                continue
            if rel == 'gamelist.xml':
                try:
                    modelo_tools = tar.extractfile(m).read().decode('utf-8')
                except Exception:  # noqa: BLE001 - no template, no merge
                    modelo_tools = None
                continue
            dados_m = tar.extractfile(m).read()
            # The repo folder is still called ports/ (it holds the files
            # for the system-menu entry); on the device they live in
            # roms/tools/ since 1.2.6.
            destino = os.path.join(ROMS, 'tools', *rel.split('/'))
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            temp = destino + '.novo'
            with open(temp, 'wb') as f:
                f.write(dados_m)
            os.replace(temp, destino)
            if rel == 'CoverSwap.sh':
                os.chmod(destino, 0o755)
            # The app's own images also live next to coverswap.py, so
            # Settings > Imagem do CoverSwap can apply them.
            if rel in IMAGENS_APP:
                destino_app = os.path.join(PASTA, os.path.basename(rel))
                temp_app = destino_app + '.novo'
                with open(temp_app, 'wb') as f:
                    f.write(dados_m)
                os.replace(temp_app, destino_app)
    # The tools files were just replaced, including the rectangular
    # CoverSwap-thumb.png — put back the image chosen in Settings >
    # Imagem do CoverSwap (its master is already next to
    # coverswap.py). Best-effort: a missing master must not fail an
    # update that already worked.
    try:
        aplicar_imagem_coverswap(imagem_coverswap())
    except Exception:  # noqa: BLE001 - update already applied
        pass
    # Move CoverSwap itself to Tools when it still lives in Ports
    # (users updating from 1.2.5 or older): best-effort, never fails
    # an update that already worked.
    try:
        migrar_para_tools(modelo_tools)
    except Exception:  # noqa: BLE001 - migration is best-effort
        pass
    return formatar_versao(nova)


def reiniciar(executar=None):
    """Starts the app again, so the new coverswap.py loads. On success
    this never returns; returns False when the restart failed (the
    caller then tells the user to reopen the app by hand)."""
    executar = executar or os.execv
    if _GAMELISTS_ALTERADOS:
        # Keep the pending ES restart across the re-exec (see
        # _GAMELISTS_ALTERADOS above): the new process picks it up.
        os.environ['COVERSWAP_GAMELISTS_ALTERADOS'] = json.dumps(
            sorted(_GAMELISTS_ALTERADOS))
    try:
        executar(sys.executable,
                 [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
    except Exception:
        return False
    return True


def reiniciar_es_gamelist():
    """Restarts EmulationStation so it picks up the gamelist fields
    this run created or removed (1.2.8). Returns True when the restart
    was scheduled, False when there was nothing to restart for (or
    when it is skipped for testing).

    ES is KILLED (SIGKILL), not asked to quit: on a clean exit it
    rewrites gamelist.xml from the copy in its memory (Batocera ES:
    SystemData::deleteSystems calls updateGamelist on exit, when
    SaveGamelistsOnExit is on), and that copy does not have the new
    fields — a clean restart would drop them again for every game
    whose metadata changed in that session, which is exactly why
    'Baixar Logos' looked like it never wrote to the gamelist. A
    killed ES cannot rewrite anything, and its launcher
    (S31emulationstation) starts it again, so the fresh ES reads the
    edited gamelist.

    The restart is scheduled a few seconds in the future, detached
    (setsid, like the Tabs Port does): this app runs from inside ES,
    so killing ES now would kill the app itself. Does nothing when ES
    is not running — then there is nothing to preserve, and ES reads
    the fields when it next starts. COVERSWAP_NO_RESTART=1 skips it
    (tests)."""
    if not _GAMELISTS_ALTERADOS:
        return False
    if os.environ.get('COVERSWAP_NO_RESTART') == '1':
        return False
    cmd = ("sleep 3; "
           "if command -v pidof >/dev/null 2>&1; then "
           "_pids=$(pidof emulationstation 2>/dev/null); else _pids=''; fi; "
           "[ -n \"$_pids\" ] && kill -9 $_pids 2>/dev/null")
    try:
        if shutil.which('setsid'):
            subprocess.Popen(['setsid', 'sh', '-c', cmd],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL)
        else:
            subprocess.Popen(['sh', '-c', cmd],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL,
                             start_new_session=True)
    except Exception:
        return False
    return True


def atualizar(tela):
    """Configurações > Atualizar CoverSwap (in the main menu until
    1.2.12): checks the latest GitHub release, and when there is a
    newer one, downloads the tag tarball, replaces coverswap.py and
    the tools files and restarts the app. Text mode has no update
    option (it has no menu)."""
    tela.progresso(T['atual_verificando'], 0, 0)
    try:
        release = consultar_release()
    except urllib.error.URLError:
        tela.mensagem([T['atual_sem_rede']])
        return
    except Exception:  # noqa: BLE001 - bad answer: show it plainly
        tela.mensagem([T['atual_erro']])
        return
    nova = analisar_versao(release['tag'])
    atual = analisar_versao(VERSAO)
    if nova is None:
        # A tag that is not a plain number is not an update.
        tela.mensagem([T['atual_erro']])
        return
    if comparar_versoes(nova, atual) <= 0:
        tela.mensagem([T['atual_ja'].format(versao=VERSAO)])
        return
    versao_nova = formatar_versao(nova)
    linhas = [T['atual_nova'].format(versao=versao_nova),
             T['atual_confirmar'].format(versao=versao_nova)]
    notas = [l.strip() for l in release['notas'].splitlines() if l.strip()][:4]
    if notas:
        linhas.append(T['atual_novidades'])
        linhas += [tela._corta(l, tela.f_peq, int(tela.w * 0.9)) for l in notas]
    if tela.menu([T['atual_sim'], T['nao']], linhas,
                 icones=['atualizar', 'voltar']) != 0:
        return
    tela.progresso(T['atual_baixando'], 0, 0)
    try:
        dados = baixar(GITHUB_TARBALL.format(tag=release['tag']))
    except Exception:  # noqa: BLE001 - network/download: plain message
        tela.mensagem([T['atual_erro_baixar']])
        return
    try:
        versao_nova = aplicar_atualizacao(dados, release['tag'])
    except Exception as e:  # noqa: BLE001 - bad package: show it plainly
        tela.mensagem([f"{T['rel_erro']}  {e}"])
        return
    tela.mensagem([T['atual_ok'].format(versao=versao_nova)])
    if not reiniciar():
        tela.mensagem([T['atual_reiniciar']])


# ---------------------------------------------------------------- text mode (SSH)
def modo_texto(args):
    if '--reduzir' in args:
        sistema_atual = [None]

        def progresso(sis, i, n, caminho):
            if sis != sistema_atual[0]:
                sistema_atual[0] = sis
                print(T['sistema'].format(sis=sis, i=i, n=n))

        cont = reduzir_capas(progresso=progresso)
        if cont['status'] == 'sem_pil':
            print(T['reduzir_sem_pil'])
        elif cont['status'] == 'sem_espaco':
            print(T['reduzir_sem_espaco'])
        elif not cont['reduzidas']:
            print(T['reduzir_nenhuma'])
            if cont['erros']:
                print(T['reduzir_erros'].format(n=cont['erros']))
        else:
            print(T['fim'])
            print(T['reduzir_resumo'].format(
                n=cont['reduzidas'],
                antes=cont['antes'] // (1024 * 1024),
                depois=cont['depois'] // (1024 * 1024)))
            if cont['erros']:
                print(T['reduzir_erros'].format(n=cont['erros']))
            print(T['reduzir_backup'])
        return
    if '--restaurar' in args:
        sistema_atual = [None]

        def progresso(sis, i, n, caminho):
            if sis and sis != sistema_atual[0]:
                sistema_atual[0] = sis
                print(T['sistema'].format(sis=sis, i=i, n=n))

        plano = planejar_restaurar_capas()
        if plano['status'] == 'sem_pil':
            print(T['restaurar_sem_pil'])
            return
        total_guardadas = (len(plano['restaurar']) + len(plano['grandes'])
                           + len(plano['sem_capa']) + len(plano['erros']))
        if not total_guardadas:
            print(T['restaurar_nenhuma'])
            return
        if not plano['restaurar']:
            print(T['restaurar_nada'].format(grandes=len(plano['grandes']),
                                             sem=len(plano['sem_capa'])))
            return
        cont = restaurar_capas(progresso=progresso, plano=plano)
        print(T['fim'])
        print(T['restaurar_resumo'].format(
            n=cont['restauradas'],
            puladas=cont['puladas_grandes'] + cont['sem_capa'],
            erros=cont['erros']))
        if cont['restauradas']:
            print(T['restaurar_reiniciar'])
        return
    if '--desfazer' in args:
        restaurados, removidos = desfazer()
        msg = T['desfeito'].format(n=restaurados)
        if removidos:
            msg += '\n' + T['desfeito_criados'].format(n=removidos)
        print(msg)
        if _GAMELISTS_ALTERADOS:
            print(T['reinicio_es'])
            reiniciar_es_gamelist()
        return
    chave = ler_chave()
    if not chave:
        print(T['sem_chave'], ARQ_CHAVE)
        return
    simular = '--simular' in args
    api = Api(chave, avisar=print)
    try:
        info = api.acesso()
        print(T['plano'].format(tier=(info.get('tier') or {}).get('name', '?')))
        cont, linhas, _ = processar(api, simular, lambda t, a, b, capa=None: print(f'\r{t}   ', end='', flush=True),
                                    lambda: False)
    except ErroChave:
        print(T['chave_invalida'])
        return
    except urllib.error.URLError:
        print(T['sem_rede'])
        return
    print()
    escrever_relatorio(cont, linhas, simular)
    print(T['fim_sim'] if simular else T['fim'])
    print(T['resumo'].format(**cont))
    print(T['resumo2'].format(**cont))
    print(ARQ_RELATORIO)
    if _GAMELISTS_ALTERADOS:
        print(T['reinicio_es'])
        reiniciar_es_gamelist()


def ler_botoes_voltar(caminho=None):
    """Joystick button numbers configured as 'back' in es_input.cfg.

    EmulationStation stores each controller there; the action that goes back
    is always called "b", but the physical button behind it is whatever the
    person configured (B on one controller, A on another). pygame reports
    the same button number (both use SDL), so the numbers read here are the
    ones to watch for. Returns a set, possibly empty: missing or unreadable
    file means the back button is unknown and any button cancels."""
    botoes = set()
    try:
        raiz = ET.parse(caminho or ARQ_ES_INPUT).getroot()
    except (OSError, ET.ParseError):
        return botoes
    for inp in raiz.iter('input'):
        if inp.get('name') == 'b' and inp.get('type') == 'button':
            try:
                botoes.add(int(inp.get('id')))
            except (TypeError, ValueError):
                continue
    return botoes


def ler_voltar_config(cfg=None):
    """The back button saved in config.json, or None if not set/invalid.

    Format: {"tipo": "botao", "id": 1} for a joystick button, or
    {"tipo": "tecla", "id": 98} for a keyboard key (pygame key code).
    It is set in Settings > Back button, by pressing the button once."""
    cfg = CONFIG if cfg is None else cfg
    v = cfg.get('voltar')
    if not isinstance(v, dict) or v.get('tipo') not in ('botao', 'tecla'):
        return None
    try:
        ident = int(v.get('id'))
    except (TypeError, ValueError):
        return None
    return {'tipo': v['tipo'], 'id': ident}


# ---------------------------------------------------------------- screen mode (pygame)
class Tela:
    """Full screen, any controller. D-pad / stick up and down move, the
    confirm button (A) selects and the back button (B) goes back: in menus
    B picks the last option (Voltar, Não or Sair), in a download it stops,
    and on message screens it goes back. The back button comes from Settings
    (captured once, saved in config.json) or, when not set there, from the
    action "b" in es_input.cfg. Without either, any button cancels (old
    behaviour)."""

    def __init__(self, pg):
        self.pg = pg
        pg.init()
        pg.joystick.init()
        self.controles = [pg.joystick.Joystick(i) for i in range(pg.joystick.get_count())]
        self.botoes_voltar = set()
        self.tecla_voltar = None
        self.voltar_config = None
        self.aplicar_voltar()
        info = pg.display.Info()
        tam = (info.current_w, info.current_h) if info.current_w > 0 else (1280, 720)
        janela = os.environ.get('CAPAS_JANELA')
        self.tela = pg.display.set_mode((1280, 720) if janela else tam, 0 if janela else pg.FULLSCREEN)
        pg.mouse.set_visible(False)
        self.w, self.h = self.tela.get_size()
        self._fontes = {}
        self.f_titulo = self.fonte(int(self.h * 0.07), negrito=True)
        self.f_sub = self.fonte(int(self.h * 0.045), negrito=True)
        self.f = self.fonte(int(self.h * 0.05))
        self.f_peq = self.fonte(int(self.h * 0.04))
        self.f_peq_b = self.fonte(int(self.h * 0.04), negrito=True)
        self.eixo_livre = True
        self.eixo_livre_h = True
        self._previa_cache = (None, None, None)   # (path, mtime, surface) of the thumbnail
        self.logo = self._carregar_logo()

    def fonte(self, tamanho, negrito=False):
        """Cached font: DejaVu (or Liberation) when present, else default."""
        chave = (tamanho, negrito)
        if chave not in self._fontes:
            self._fontes[chave] = _carregar_fonte(self.pg, tamanho, negrito)
        return self._fontes[chave]

    def _carregar_logo(self):
        """The CoverSwap cover for the menu side panel, when the app was
        installed with the tools images (roms/tools/images/). The old
        Ports path is kept as a fallback, for an install that has not
        been moved to Tools yet."""
        for caminho in (os.path.join(ROMS, 'tools', 'images', 'CoverSwap-thumb.png'),
                        os.path.join(ROMS, 'ports', 'images', 'CoverSwap-thumb.png'),
                        os.path.join(PASTA, 'CoverSwap-thumb.png')):
            try:
                if os.path.isfile(caminho):
                    return self.pg.image.load(caminho)
            except Exception:  # noqa: BLE001 - no side panel, menu still works
                continue
        return None

    def aplicar_voltar(self):
        """(Re-)reads the back button: config.json wins, then es_input.cfg.
        A captured key sets tecla_voltar; a captured button (or the file)
        sets botoes_voltar. Neither means the back button is unknown."""
        self.voltar_config = ler_voltar_config()
        if self.voltar_config is not None:
            if self.voltar_config['tipo'] == 'botao':
                self.botoes_voltar = {self.voltar_config['id']}
                self.tecla_voltar = None
            else:
                self.botoes_voltar = set()
                self.tecla_voltar = self.voltar_config['id']
        else:
            self.botoes_voltar = ler_botoes_voltar()
            self.tecla_voltar = None

    def tem_botao_voltar(self):
        return self.tecla_voltar is not None or bool(self.botoes_voltar)

    def capturar_voltar(self):
        """Waits for one press of the back button and returns it as
        {'tipo': 'botao'|'tecla', 'id': int}, or None if cancelled (Esc).
        D-pad / stick moves and the arrow keys are ignored here."""
        pg = self.pg
        pg.event.clear()
        while True:
            y = self.fundo(False)
            y = self.texto(T['voltar_capturar'], y)
            self.texto(T['voltar_capturar_esc'], y, self.f_peq, (160, 160, 160))
            pg.display.flip()
            for e in pg.event.get():
                if e.type == pg.QUIT:
                    return None
                if e.type == pg.KEYDOWN:
                    if e.key == pg.K_ESCAPE:
                        return None
                    if e.key in (pg.K_UP, pg.K_DOWN):
                        continue
                    return {'tipo': 'tecla', 'id': int(e.key)}
                if e.type == pg.JOYBUTTONDOWN:
                    return {'tipo': 'botao', 'id': int(e.button)}
            pg.time.wait(30)

    def eventos(self):
        """'cima', 'baixo', 'esquerda', 'direita', 'ok', 'voltar' or 'sair',
        for each event waiting. 'voltar' is the back button: the key
        captured in Settings, the joystick button captured there, or the
        action "b" in es_input.cfg. Every other controller button or key
        is 'ok'."""
        pg = self.pg
        saida = []
        for e in pg.event.get():
            if e.type == pg.QUIT:
                saida.append('sair')
            elif e.type == pg.KEYDOWN:
                if e.key == self.tecla_voltar:
                    saida.append('voltar')
                else:
                    saida.append({pg.K_UP: 'cima', pg.K_DOWN: 'baixo', pg.K_LEFT: 'esquerda',
                                  pg.K_RIGHT: 'direita', pg.K_ESCAPE: 'sair'}.get(e.key, 'ok'))
            elif e.type == pg.JOYBUTTONDOWN:
                saida.append('voltar' if e.button in self.botoes_voltar else 'ok')
            elif e.type == pg.JOYHATMOTION:
                if e.value[1]:
                    saida.append('cima' if e.value[1] > 0 else 'baixo')
                if e.value[0]:
                    saida.append('esquerda' if e.value[0] < 0 else 'direita')
            elif e.type == pg.JOYAXISMOTION and e.axis in (0, 2):
                if abs(e.value) < 0.3:
                    self.eixo_livre_h = True
                elif abs(e.value) > 0.7 and self.eixo_livre_h:
                    self.eixo_livre_h = False
                    saida.append('esquerda' if e.value < 0 else 'direita')
            elif e.type == pg.JOYAXISMOTION and e.axis in (1, 3):
                if abs(e.value) < 0.3:
                    self.eixo_livre = True
                elif abs(e.value) > 0.7 and self.eixo_livre:
                    self.eixo_livre = False
                    saida.append('baixo' if e.value > 0 else 'cima')
            elif e.type == pg.JOYDEVICEADDED:
                self.controles.append(pg.joystick.Joystick(e.device_index))
        return saida

    def texto(self, t, y, fonte=None, cor=COR_TEXTO, centro=True):
        s = (fonte or self.f).render(t, True, cor)
        x = (self.w - s.get_width()) // 2 if centro else int(self.w * 0.05)
        self.tela.blit(s, (x, y))
        return y + s.get_height() + int(self.h * 0.015)

    def fundo(self, subtitulo=False):
        """Near-black background, compact title top-left, with a green
        subtitle underneath only when asked for — the main menu. The
        other screens keep the header short so the menu has room."""
        self.tela.fill(COR_FUNDO)
        y = int(self.h * 0.05)
        s = self.f_titulo.render(T['titulo'], True, COR_TITULO)
        self.tela.blit(s, (int(self.w * 0.05), y))
        y += s.get_height() + int(self.h * 0.005)
        if subtitulo:
            s = self.f_sub.render(T['sub'], True, COR_SUB)
            self.tela.blit(s, (int(self.w * 0.05), y))
            y += s.get_height()
        return y + int(self.h * 0.035)

    def _corta(self, t, fonte=None, limite=None):
        """Cuts a long option to the given width, with '...' at the end."""
        fonte = fonte or self.f
        limite = int(self.w * 0.92) if limite is None else limite
        if fonte.size(t)[0] <= limite:
            return t
        while t and fonte.size(t + '...')[0] > limite:
            t = t[:-1]
        return t + '...'

    def _quebra(self, t, fonte, largura):
        """Wraps a long line at word boundaries so it fits the width."""
        palavras = t.split(' ')
        linhas, atual = [], ''
        for p in palavras:
            teste = (atual + ' ' + p).strip()
            if fonte.size(teste)[0] <= largura or not atual:
                atual = teste
            else:
                linhas.append(atual)
                atual = p
        if atual:
            linhas.append(atual)
        return linhas or ['']

    def _icone(self, tipo, x, y, s, cor):
        """A simple geometric icon, drawn with pygame primitives — no
        external images. (x, y) is the top-left corner, s the size."""
        pg = self.pg
        g = max(2, s // 12)   # line width
        if tipo == 'trocar':
            pg.draw.rect(self.tela, cor, (x, y + s // 5, s * 3 // 5, s * 11 // 20), 2,
                         border_radius=3)
            pg.draw.rect(self.tela, cor, (x + s * 2 // 5, y + s * 3 // 10, s * 3 // 5, s * 11 // 20),
                         border_radius=3)
        elif tipo == 'simular':
            pg.draw.polygon(self.tela, cor, [(x, y), (x, y + s), (x + s // 2, y + s // 2)])
            pg.draw.polygon(self.tela, cor, [(x + s // 2, y), (x + s // 2, y + s),
                                             (x + s, y + s // 2)])
        elif tipo == 'desfazer':
            # undo: arrowhead pointing left on top, shaft curving
            # down the right side and under, open at the top-left.
            # The old arc + detached triangle read as a cut "C" at
            # menu size; the polyline arc keeps the gap and the
            # arrowhead exactly where they are drawn.
            cx, cy, r = x + s // 2, y + s * 0.54, s * 0.40
            pontos = [(cx + r * math.cos(math.radians(a)),
                       cy + r * math.sin(math.radians(a)))
                      for a in range(-90, 181, 6)]
            pg.draw.lines(self.tela, cor, False, pontos, g)
            topo = cy - r
            pg.draw.line(self.tela, cor, (x + s * 0.22, topo),
                         (cx, topo), g)
            pg.draw.polygon(self.tela, cor, [(x, topo),
                                             (x + s * 0.34, topo - s * 0.14),
                                             (x + s * 0.34, topo + s * 0.14)])
        elif tipo == 'sistemas':
            pg.draw.rect(self.tela, cor, (x, y + s // 4, s, s * 5 // 8), border_radius=s // 5)
            pg.draw.rect(self.tela, cor, (x + s // 8, y + s * 7 // 16, s // 4, s // 8))
            pg.draw.rect(self.tela, cor, (x + s * 3 // 16, y + s * 3 // 8, s // 8, s // 4))
            pg.draw.circle(self.tela, cor, (x + s * 11 // 16, y + s * 7 // 16), s // 16)
            pg.draw.circle(self.tela, cor, (x + s * 13 // 16, y + s * 9 // 16), s // 16)
        elif tipo == 'moldura':
            pg.draw.rect(self.tela, cor, (x, y, s, s), 2, border_radius=3)
            pg.draw.rect(self.tela, cor, (x + s // 5, y + s // 5, s * 3 // 5, s * 3 // 5), 2,
                         border_radius=2)
        elif tipo == 'imagem':
            pg.draw.rect(self.tela, cor, (x, y, s, s), 2, border_radius=3)
            pg.draw.circle(self.tela, cor, (x + s // 4, y + s // 4), s // 8)
            pg.draw.polygon(self.tela, cor, [(x + s // 8, y + s * 7 // 8),
                                             (x + s * 7 // 16, y + s * 7 // 16),
                                             (x + s * 5 // 8, y + s * 7 // 8)])
        elif tipo == 'config':
            pg.draw.circle(self.tela, cor, (x + s // 2, y + s // 2), s * 3 // 8, 2)
            for k in range(8):
                ang = k * 3.14159 / 4
                # spokes: from the ring outwards
                cx, cy = x + s // 2, y + s // 2
                r1, r2 = s * 0.36, s * 0.5
                pg.draw.line(self.tela, cor,
                             (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                             (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)), g)
            pg.draw.circle(self.tela, cor, (x + s // 2, y + s // 2), s // 10)
        elif tipo == 'sair':
            pg.draw.rect(self.tela, cor, (x, y + s // 8, s * 5 // 8, s * 3 // 4), 2,
                         border_radius=2)
            pg.draw.line(self.tela, cor, (x + s * 3 // 8, y + s // 2),
                         (x + s * 7 // 8, y + s // 2), g)
            pg.draw.polygon(self.tela, cor, [(x + s * 7 // 8, y + s * 3 // 8),
                                             (x + s * 7 // 8, y + s * 5 // 8),
                                             (x + s, y + s // 2)])
        elif tipo == 'idioma':
            pg.draw.circle(self.tela, cor, (x + s // 2, y + s // 2), s // 2, 2)
            pg.draw.ellipse(self.tela, cor, (x + s * 5 // 16, y, s * 3 // 8, s), 2)
            pg.draw.line(self.tela, cor, (x, y + s // 2), (x + s, y + s // 2), 2)
        elif tipo == 'botao_voltar':
            pg.draw.circle(self.tela, cor, (x + s // 2, y + s // 2), s // 2, 2)
            b = self.f_peq_b.render('B', True, cor)
            self.tela.blit(b, (x + (s - b.get_width()) // 2, y + (s - b.get_height()) // 2))
        elif tipo == 'voltar':
            pg.draw.line(self.tela, cor, (x + s * 7 // 8, y + s // 2),
                         (x + s * 1 // 8, y + s // 2), g)
            pg.draw.polygon(self.tela, cor, [(x + s // 8, y + s // 2),
                                             (x + s * 3 // 8, y + s * 3 // 8),
                                             (x + s * 3 // 8, y + s * 5 // 8)])
        elif tipo == 'lista':
            # checklist: three rows, each a small box + a line
            for k in range(3):
                yy = y + s // 8 + k * s // 3
                pg.draw.rect(self.tela, cor, (x, yy, s // 5, s // 5), 2, border_radius=2)
                pg.draw.line(self.tela, cor, (x + s // 3, yy + s // 10),
                             (x + s, yy + s // 10), g)
        elif tipo == 'sim':
            pg.draw.lines(self.tela, cor, False,
                          [(x, y + s // 2), (x + s // 3, y + s * 3 // 4),
                           (x + s, y + s // 8)], g + 1)
        elif tipo == 'atualizar':
            # download: arrow down into a tray
            pg.draw.line(self.tela, cor, (x + s // 2, y + s // 8),
                         (x + s // 2, y + s * 5 // 8), g)
            pg.draw.polygon(self.tela, cor, [(x + s // 4, y + s * 7 // 16),
                                             (x + s * 3 // 4, y + s * 7 // 16),
                                             (x + s // 2, y + s * 11 // 16)])
            pg.draw.line(self.tela, cor, (x + s // 8, y + s * 3 // 4),
                         (x + s * 7 // 8, y + s * 3 // 4), g)
        elif tipo == 'reduzir':
            # shrink: big outline, small filled square in the corner
            pg.draw.rect(self.tela, cor, (x, y, s, s), 2, border_radius=3)
            pg.draw.rect(self.tela, cor, (x + s * 7 // 16, y + s * 7 // 16,
                                          s * 9 // 16, s * 9 // 16),
                         border_radius=3)
        elif tipo == 'aplicar':
            # apply: a cover with a check inside — actions on covers
            # already on the device (Aplicar submenu)
            pg.draw.rect(self.tela, cor, (x, y + s // 8, s, s * 3 // 4), 2,
                         border_radius=3)
            pg.draw.lines(self.tela, cor, False,
                          [(x + s * 0.28, y + s * 0.52),
                           (x + s * 0.44, y + s * 0.68),
                           (x + s * 0.74, y + s * 0.32)], g + 1)
        elif tipo == 'restaurar':
            # restore size: expand — two diagonal arrows pointing out
            pg.draw.line(self.tela, cor, (x + s * 0.42, y + s * 0.58),
                         (x + s * 0.16, y + s * 0.84), g)
            pg.draw.polygon(self.tela, cor, [(x + s * 0.08, y + s * 0.92),
                                             (x + s * 0.08, y + s * 0.62),
                                             (x + s * 0.38, y + s * 0.92)])
            pg.draw.line(self.tela, cor, (x + s * 0.58, y + s * 0.42),
                         (x + s * 0.84, y + s * 0.16), g)
            pg.draw.polygon(self.tela, cor, [(x + s * 0.92, y + s * 0.08),
                                             (x + s * 0.92, y + s * 0.38),
                                             (x + s * 0.62, y + s * 0.08)])
        elif tipo == 'emoldurar':
            # frame a cover: four corner brackets around a filled
            # cover — distinct from 'moldura' (double outline, the
            # frame pick) and 'reduzir' (outline + corner square)
            braco = s * 0.34
            for cx, cy, dx, dy in ((x, y, 1, 1), (x + s, y, -1, 1),
                                   (x, y + s, 1, -1), (x + s, y + s, -1, -1)):
                pg.draw.lines(self.tela, cor, False,
                              [(cx + dx * braco, cy), (cx, cy),
                               (cx, cy + dy * braco)], g)
            pg.draw.rect(self.tela, cor, (x + s * 0.30, y + s * 0.30,
                                          s * 0.40, s * 0.40),
                         border_radius=2)
        elif tipo == 'pasta':
            # folder, for the loose-file browser
            pg.draw.lines(self.tela, cor, True,
                          [(x, y + s // 4), (x + s * 2 // 5, y + s // 4),
                           (x + s // 2, y + s * 3 // 8), (x + s, y + s * 3 // 8),
                           (x + s, y + s * 7 // 8), (x, y + s * 7 // 8)], 2)
        else:
            pg.draw.circle(self.tela, cor, (x + s // 2, y + s // 2), s // 4)

    def _cartao(self, x, y, larg, alt, selecionado):
        """One rounded menu card: frosted dark when idle, soft blue
        when selected, like the mockup."""
        raio = max(8, int(self.h * 0.022))
        caixa = self.pg.Rect(x, y, larg, alt)
        if selecionado:
            self.pg.draw.rect(self.tela, COR_SELECIONADO, caixa, border_radius=raio)
        else:
            self.pg.draw.rect(self.tela, COR_CARTAO, caixa, border_radius=raio)
            self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 2, border_radius=raio)
        return caixa

    def _rodape(self, itens):
        """Bottom-right pills: [('A', 'confirm'), ('B', 'back')]."""
        alt = self.f_peq.get_height() + int(self.h * 0.018)
        x = self.w - int(self.w * 0.03)
        y = self.h - alt - int(self.h * 0.025)
        for letra, texto in reversed(itens):
            s_letra = self.f_peq_b.render(letra, True, COR_TITULO)
            s_texto = self.f_peq.render(texto, True, (205, 205, 210))
            larg = s_letra.get_width() + s_texto.get_width() + int(self.w * 0.03)
            x -= larg
            caixa = self.pg.Rect(x, y, larg, alt)
            self.pg.draw.rect(self.tela, COR_PILULA, caixa, border_radius=alt // 2)
            self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 1, border_radius=alt // 2)
            self.tela.blit(s_letra, (x + int(self.w * 0.012), y + (alt - s_letra.get_height()) // 2))
            self.tela.blit(s_texto, (x + int(self.w * 0.012) + s_letra.get_width() + int(self.w * 0.008),
                                     y + (alt - s_texto.get_height()) // 2))
            x -= int(self.w * 0.012)

    def _previa(self, capa):
        """(name, surface) of the cover file in capa=(name, path), cached
        by path; (name, None) when there is no file to show."""
        if not capa:
            return None, None
        nome, caminho = capa
        if not caminho or not os.path.isfile(caminho):
            return nome, None
        try:
            mtime = os.path.getmtime(caminho)
        except OSError:
            return nome, None
        if self._previa_cache[0] == caminho and self._previa_cache[1] == mtime:
            return nome, self._previa_cache[2]
        try:
            sup = self.pg.image.load(caminho)
        except Exception:  # noqa: BLE001 - no preview, progress still works
            return nome, None
        self._previa_cache = (caminho, mtime, sup)
        return nome, sup

    def _seta(self, x, y, cima=True):
        """Small scroll arrow (no text needed) at the top/bottom edge."""
        a = int(self.h * 0.015)
        if cima:
            pontos = [(x - a, y + a), (x + a, y + a), (x, y)]
        else:
            pontos = [(x - a, y), (x + a, y), (x, y + a)]
        self.pg.draw.polygon(self.tela, (160, 160, 160), pontos)

    def _seta_lado(self, x, y, esquerda=True, a=None):
        """Side arrow for the galleries: a filled triangle pointing
        left/right, same grey as the scroll arrows. (x, y) is the tip's
        centre; `a` is the half-size."""
        if a is None:
            a = int(self.h * 0.03)
        if esquerda:
            pontos = [(x - a, y), (x + a, y - a), (x + a, y + a)]
        else:
            pontos = [(x + a, y), (x - a, y - a), (x - a, y + a)]
        self.pg.draw.polygon(self.tela, COR_TEXTO_FRACO, pontos)

    def _setas_galeria(self, x_img, alt_img, y_img, n):
        """Side arrows of a gallery, shown only when there is more than
        one image. Navigation wraps, so both sides always show. They are
        drawn in the free space beside the image card (the card starts
        12 px right of the image), never covering it."""
        if n <= 1:
            return
        margem = x_img - 12
        if margem < 12:
            return
        a = min(int(self.h * 0.03), margem // 2 - 2)
        cy = y_img + alt_img // 2
        self._seta_lado(margem // 2, cy, esquerda=True, a=a)
        self._seta_lado(self.w - margem // 2, cy, esquerda=False, a=a)

    def menu(self, opcoes, linhas_extra=(), icones=None, painel=False,
             subtitulo=False, painel_info=None, sel_inicial=0):
        """Up/down moves, A selects, B/Esc picks the last option. Long
        lists scroll: only the rows that fit on screen are drawn, with
        arrows at the top/bottom when there is more to see, and long
        names are cut to fit the card. Cards are rounded, the selected
        one in soft blue, with a simple icon when `icones` names one
        per option. With `painel`, the CoverSwap cover shows on the
        right, like the mockup. With `painel_info`, the lines move to
        a panel on the right and the menu takes the left column, so
        more rows fit on a small screen; the panel ends on the same
        line as the last menu card, above the footer pills, and text
        that does not fit is cut inside it. `subtitulo` shows the
        green subtitle under the title (main menu only). `sel_inicial`
        starts the cursor on a row other than the first (1.2.7): the
        callers keep the last row they were on and pass it back when
        the menu is shown again, so going back to a long list lands
        on the item that was picked, not on the first one. The scroll
        follows the cursor, so no separate scroll position is kept."""
        sel = max(0, min(sel_inicial, len(opcoes) - 1)) if opcoes else 0
        inicio = 0
        relogio = self.pg.time.Clock()
        x0 = int(self.w * 0.05)
        larg = int(self.w * 0.52) if painel_info is not None else int(self.w * 0.68)
        pad = int(self.h * 0.016)
        tam_icone = int(self.f.get_height() * 0.85)
        while True:
            y0 = self.fundo(subtitulo=subtitulo)
            passo = self.f.get_height() + 2 * pad + int(self.h * 0.01)
            if painel_info is None:
                for t in linhas_extra:
                    y0 = self.texto(t, y0, self.f_peq, COR_TEXTO_FRACO, centro=False)
                y0 += int(self.h * 0.02)
            max_vis = max(1, (self.h - y0 - int(self.h * 0.09)) // passo)
            if sel < inicio:
                inicio = sel
            elif sel >= inicio + max_vis:
                inicio = sel - max_vis + 1
            if painel_info is not None:
                # The panel is as tall as the menu: it ends on the
                # same line as the last card drawn in this frame,
                # above the footer pills. Text that does not fit is
                # cut inside the panel, never into the footer.
                n_vis = min(len(opcoes) - inicio, max_vis)
                fim_menu = y0 + n_vis * passo - int(self.h * 0.01)
                self._painel_info(painel_info, y0, fim_menu)
            for k, i in enumerate(range(inicio, min(len(opcoes), inicio + max_vis))):
                y = y0 + k * passo
                alt = self.f.get_height() + 2 * pad
                self._cartao(x0, y, larg, alt, i == sel)
                tem_icone = bool(icones) and i < len(icones) and icones[i]
                tx = x0 + pad
                if tem_icone:
                    self._icone(icones[i], tx, y + (alt - tam_icone) // 2, tam_icone,
                               COR_TITULO if i == sel else (200, 200, 205))
                    tx += tam_icone + pad
                limite = x0 + larg - pad - tx
                s = self.f.render(self._corta(opcoes[i], self.f, limite), True,
                                  COR_TITULO if i == sel else (210, 210, 215))
                self.tela.blit(s, (tx, y + (alt - s.get_height()) // 2))
            if inicio > 0:
                self._seta(x0 + larg // 2, y0 - int(self.h * 0.028), cima=True)
            if inicio + max_vis < len(opcoes):
                self._seta(x0 + larg // 2, self.h - int(self.h * 0.075), cima=False)
            if painel and self.logo is not None:
                self._painel_logo(y0)
            self._rodape([('A', T['rodape_confirmar']), ('B', T['rodape_voltar'])])
            self.pg.display.flip()
            for ev in self.eventos():
                if ev == 'cima':
                    sel = (sel - 1) % len(opcoes)
                elif ev == 'baixo':
                    sel = (sel + 1) % len(opcoes)
                elif ev == 'ok':
                    return sel
                elif ev in ('voltar', 'sair'):
                    # B goes back, like Esc: every menu's last option is the
                    # back / cancel / exit action (Voltar, Não, Sair).
                    return len(opcoes) - 1
            relogio.tick(30)

    def _painel_logo(self, y0):
        """The CoverSwap cover in a rounded card on the right, like the
        mockup's preview panel."""
        px = int(self.w * 0.76)
        pw = int(self.w * 0.19)
        ph = int(self.h * 0.52)
        caixa = self.pg.Rect(px, y0, pw, ph)
        self.pg.draw.rect(self.tela, COR_CARTAO, caixa, border_radius=18)
        self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 2, border_radius=18)
        w, h = self.logo.get_size()
        f = min((pw - 24) / w, (ph - 24) / h)
        novo = (max(1, round(w * f)), max(1, round(h * f)))
        try:
            sup = self.pg.transform.smoothscale(self.logo, novo)
        except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
            sup = self.pg.transform.scale(self.logo, novo)
        self.tela.blit(sup, (px + (pw - novo[0]) // 2, y0 + (ph - novo[1]) // 2))

    def _painel_info(self, linhas, y0, fim=None):
        """Info panel on the right: the current values (Settings) or
        the wizard steps, in a frosted card — always visible while
        the menu on the left scrolls. Long lines wrap to the panel.
        The panel ends at `fim` (same line as the last menu card),
        so it never reaches the footer pills; text that does not fit
        is cut inside the panel."""
        px = int(self.w * 0.60)
        pw = int(self.w * 0.35)
        if fim is None:
            fim = self.h - int(self.h * 0.09)
        ph = fim - y0
        caixa = self.pg.Rect(px, y0, pw, ph)
        self.pg.draw.rect(self.tela, COR_CARTAO, caixa, border_radius=18)
        self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 2, border_radius=18)
        x = px + int(self.w * 0.015)
        largura = pw - int(self.w * 0.03)
        y = y0 + int(self.h * 0.02)
        for t in linhas:
            for pedaco in self._quebra(t, self.f_peq, largura):
                if y + self.f_peq.get_height() > y0 + ph - int(self.h * 0.02):
                    return
                s = self.f_peq.render(pedaco, True, COR_TEXTO_FRACO)
                self.tela.blit(s, (x, y))
                y += s.get_height() + int(self.h * 0.01)

    def lista_marcacao(self, opcoes, marcadas, linhas_extra=(), sel_inicial=0,
                       acoes_todos=False):
        """Checklist: up/down moves, A toggles the checkbox, B goes back.
        Returns the set of selected indices. Long lists scroll, like
        menu(): only the rows that fit on screen are drawn, with
        arrows at the top/bottom when there is more to see. With
        `acoes_todos`, the last two options are action rows ("Mark
        all" / "Unmark all"): they have no checkbox, A on one of them
        checks or unchecks every real row at once, and they never
        enter the returned set. `sel_inicial` starts the cursor on a
        row other than the first."""
        if not opcoes:
            return set()
        sel = max(0, min(sel_inicial, len(opcoes) - 1))
        inicio = 0
        marcadas = set(marcadas)
        n_reais = len(opcoes) - 2 if acoes_todos else len(opcoes)
        relogio = self.pg.time.Clock()
        x0 = int(self.w * 0.05)
        larg = int(self.w * 0.68)
        pad = int(self.h * 0.016)
        lado = int(self.f.get_height() * 0.7)
        while True:
            y0 = self.fundo(False)
            for t in linhas_extra:
                y0 = self.texto(t, y0, self.f_peq, COR_TEXTO_FRACO, centro=False)
            y0 += int(self.h * 0.02)
            passo = self.f.get_height() + 2 * pad + int(self.h * 0.01)
            max_vis = max(1, (self.h - y0 - int(self.h * 0.09)) // passo)
            if sel < inicio:
                inicio = sel
            elif sel >= inicio + max_vis:
                inicio = sel - max_vis + 1
            for k, i in enumerate(range(inicio, min(len(opcoes), inicio + max_vis))):
                y = y0 + k * passo
                alt = self.f.get_height() + 2 * pad
                self._cartao(x0, y, larg, alt, i == sel)
                cx, cy = x0 + pad, y + (alt - lado) // 2
                acao = acoes_todos and i >= n_reais
                if not acao:
                    self.pg.draw.rect(self.tela, COR_TITULO if i == sel else (170, 170, 175),
                                      (cx, cy, lado, lado), 2, border_radius=5)
                    if i in marcadas:
                        self.pg.draw.lines(self.tela, COR_TITULO if i == sel else (170, 170, 175),
                                           False, [(cx + 2, cy + lado // 2),
                                                   (cx + lado // 3, cy + lado - 3),
                                                   (cx + lado - 2, cy + 2)], 3)
                limite = larg - lado - 3 * pad if not acao else larg - 2 * pad
                s = self.f.render(self._corta(opcoes[i], self.f, limite), True,
                                  COR_TITULO if i == sel else (210, 210, 215))
                self.tela.blit(s, (cx + (lado + pad if not acao else 0),
                                   y + (alt - s.get_height()) // 2))
            if inicio > 0:
                self._seta(x0 + larg // 2, y0 - int(self.h * 0.028), cima=True)
            if inicio + max_vis < len(opcoes):
                self._seta(x0 + larg // 2, self.h - int(self.h * 0.075), cima=False)
            self._rodape([('A', T['rodape_confirmar']), ('B', T['rodape_voltar'])])
            self.pg.display.flip()
            for ev in self.eventos():
                if ev == 'cima':
                    sel = (sel - 1) % len(opcoes)
                elif ev == 'baixo':
                    sel = (sel + 1) % len(opcoes)
                elif ev == 'ok':
                    if acoes_todos and sel >= n_reais:
                        if sel == n_reais:
                            marcadas = set(range(n_reais))
                        else:
                            marcadas = set()
                    elif sel in marcadas:
                        marcadas.discard(sel)
                    else:
                        marcadas.add(sel)
                elif ev in ('voltar', 'sair'):
                    return {i for i in marcadas if i < n_reais}
            relogio.tick(30)

    def galeria_moldura(self, candidatos, atual_id):
        """Shows one frame at a time, large: left/right changes it, A
        confirms, B cancels. candidatos is [(artwork dict, surface)].
        Returns the chosen artwork dict, or None. The frame is shown
        over a grey square, like a cover, so its shape can be seen."""
        pg = self.pg
        atual = 0
        if atual_id is not None:
            for i, (arte, _) in enumerate(candidatos):
                if str(arte.get('id')) == str(atual_id):
                    atual = i
                    break
        idx = atual
        relogio = pg.time.Clock()
        while True:
            arte, sup = candidatos[idx]
            y = self.fundo(False)
            w, h = sup.get_size()
            maxw, maxh = int(self.w * 0.85), int(self.h * 0.5)
            f = min(maxw / w, maxh / h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                sup = pg.transform.smoothscale(sup, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                sup = pg.transform.scale(sup, novo)
            x = (self.w - novo[0]) // 2
            fundo_img = self.pg.Rect(x - 12, y - 12, novo[0] + 24, novo[1] + 24)
            self.pg.draw.rect(self.tela, COR_CARTAO, fundo_img, border_radius=18)
            self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, fundo_img, 2, border_radius=18)
            self.tela.blit(sup, (x, y))
            self._setas_galeria(x, novo[1], y, len(candidatos))
            legenda = T['moldura_n_de'].format(i=idx + 1, n=len(candidatos))
            if idx == atual:
                legenda += ' ' + T['moldura_atual']
            y = self.texto(legenda, y + novo[1] + int(self.h * 0.02))
            self.texto(T['moldura_ajuda'], y, self.f_peq, COR_TEXTO_FRACO)
            pg.display.flip()
            for ev in self.eventos():
                if ev == 'esquerda':
                    idx = (idx - 1) % len(candidatos)
                elif ev == 'direita':
                    idx = (idx + 1) % len(candidatos)
                elif ev == 'ok':
                    return arte
                elif ev in ('voltar', 'sair'):
                    return None
            relogio.tick(30)

    def galeria_imagem(self, candidatos, atual_marca):
        """Shows one cover at a time, large: left/right changes it, A
        confirms, B cancels. candidatos is [(artwork dict, surface)]
        or [(artwork dict, surface, source)] ('iiddb'/'sgdb'); the
        legend shows the source of each image, like relatorio.txt
        does. Returns the chosen artwork dict, or None. The gallery
        starts on the current image (the saved pick, or the one
        applied)."""
        pg = self.pg
        atual = 0
        if atual_marca is not None:
            for i, item in enumerate(candidatos):
                fonte = item[2] if len(item) > 2 else 'iiddb'
                if _marca_arte(item[0], fonte) == str(atual_marca):
                    atual = i
                    break
        idx = atual
        relogio = pg.time.Clock()
        while True:
            item = candidatos[idx]
            arte, sup = item[0], item[1]
            fonte = item[2] if len(item) > 2 else 'iiddb'
            y = self.fundo(False)
            w, h = sup.get_size()
            maxw, maxh = int(self.w * 0.85), int(self.h * 0.5)
            f = min(maxw / w, maxh / h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                sup = pg.transform.smoothscale(sup, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                sup = pg.transform.scale(sup, novo)
            x = (self.w - novo[0]) // 2
            fundo_img = self.pg.Rect(x - 12, y - 12, novo[0] + 24, novo[1] + 24)
            self.pg.draw.rect(self.tela, COR_CARTAO, fundo_img, border_radius=18)
            self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, fundo_img, 2, border_radius=18)
            self.tela.blit(sup, (x, y))
            self._setas_galeria(x, novo[1], y, len(candidatos))
            legenda = T['imagem_n_de'].format(i=idx + 1, n=len(candidatos))
            legenda += f" ({FONTE_NOME[fonte]})"
            if idx == atual:
                legenda += ' ' + T['moldura_atual']
            y = self.texto(legenda, y + novo[1] + int(self.h * 0.02))
            self.texto(T['moldura_ajuda'], y, self.f_peq, COR_TEXTO_FRACO)
            pg.display.flip()
            for ev in self.eventos():
                if ev == 'esquerda':
                    idx = (idx - 1) % len(candidatos)
                elif ev == 'direita':
                    idx = (idx + 1) % len(candidatos)
                elif ev == 'ok':
                    return arte
                elif ev in ('voltar', 'sair'):
                    return None
            relogio.tick(30)

    def mensagem(self, linhas):
        self.pg.event.clear()
        while True:
            y = self.fundo(False)
            for t in linhas:
                fonte = self.f_peq if len(t) > 60 else self.f
                for pedaco in self._quebra(t, fonte, int(self.w * 0.9)):
                    y = self.texto(pedaco, y, fonte, centro=False)
            if self.tem_botao_voltar():
                self._rodape([('B', T['rodape_voltar'])])
                avancar = ('voltar', 'sair')
            else:
                self._rodape([('A', T['rodape_confirmar']), ('B', T['rodape_voltar'])])
                avancar = ('ok', 'voltar', 'sair')
            self.pg.display.flip()
            if any(ev in avancar for ev in self.eventos()):
                return
            self.pg.time.wait(30)

    def progresso(self, titulo, feitos, total, aviso='', capa=None):
        """Progress bar on the left, the cover of the game being
        processed in a card on the right (capa is (name, path))."""
        y = self.fundo(False)
        y = self.texto(titulo, y, centro=False)
        y += int(self.h * 0.02)
        x0, larg, alt = int(self.w * 0.05), int(self.w * 0.55), int(self.h * 0.03)
        self.pg.draw.rect(self.tela, COR_TRILHO, (x0, y, larg, alt), border_radius=alt // 2)
        if total:
            self.pg.draw.rect(self.tela, COR_SELECIONADO,
                              (x0, y, max(alt, larg * feitos // total), alt), border_radius=alt // 2)
        if aviso:
            self.texto(aviso, y + alt + int(self.h * 0.01), self.f_peq, COR_AVISO, centro=False)
        nome, sup = self._previa(capa)
        px, pw = int(self.w * 0.66), int(self.w * 0.29)
        py = y - int(self.h * 0.01)
        ph = int(self.h * 0.52)
        caixa = self.pg.Rect(px, py, pw, ph)
        self.pg.draw.rect(self.tela, COR_CARTAO, caixa, border_radius=18)
        self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 2, border_radius=18)
        if sup is not None:
            w, h = sup.get_size()
            f = min((pw - 24) / w, (ph - 24 - self.f_peq.get_height()) / h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                sup = self.pg.transform.smoothscale(sup, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                sup = self.pg.transform.scale(sup, novo)
            self.tela.blit(sup, (px + (pw - novo[0]) // 2, py + 12))
            if nome:
                s = self.f_peq.render(self._corta(nome, self.f_peq, pw - 24), True, COR_TEXTO_FRACO)
                self.tela.blit(s, (px + (pw - s.get_width()) // 2, py + ph - s.get_height() - 12))
        else:
            self._icone('imagem', px + (pw - 48) // 2, py + (ph - 48) // 2, 48, COR_TEXTO_FRACO)
        if self.tem_botao_voltar():
            self._rodape([('B', T['rodape_parar'])])
        else:
            self.texto(T['cancelar_qualquer'], int(self.h * 0.88), self.f_peq, COR_TEXTO_FRACO)
        self.pg.display.flip()

    def confirmar_previa(self, linhas, capa, rotulo_sim):
        """Confirmation with the image on show: the lines and the
        Sim/Não cards on the left (the menu pattern, B picks Não),
        the cover preview card on the right (the progresso pattern).
        capa is (name, path). Returns True only on Sim."""
        sel = 0
        relogio = self.pg.time.Clock()
        x0 = int(self.w * 0.05)
        larg = int(self.w * 0.52)
        pad = int(self.h * 0.016)
        tam_icone = int(self.f.get_height() * 0.85)
        opcoes = [rotulo_sim, T['nao']]
        icones = ['emoldurar', 'voltar']
        while True:
            y0 = self.fundo(False)
            y = y0
            for t in linhas:
                for pedaco in self._quebra(t, self.f_peq, larg):
                    s = self.f_peq.render(pedaco, True, COR_TEXTO_FRACO)
                    self.tela.blit(s, (x0, y))
                    y += s.get_height() + int(self.h * 0.01)
            y += int(self.h * 0.03)
            passo = self.f.get_height() + 2 * pad + int(self.h * 0.01)
            for i, opcao in enumerate(opcoes):
                alt = self.f.get_height() + 2 * pad
                self._cartao(x0, y + i * passo, larg, alt, i == sel)
                self._icone(icones[i], x0 + pad,
                            y + i * passo + (alt - tam_icone) // 2, tam_icone,
                            COR_TITULO if i == sel else (200, 200, 205))
                tx = x0 + pad + tam_icone + pad
                s = self.f.render(self._corta(opcao, self.f, x0 + larg - pad - tx),
                                  True, COR_TITULO if i == sel else (210, 210, 215))
                self.tela.blit(s, (tx, y + i * passo + (alt - s.get_height()) // 2))
            nome, sup = self._previa(capa)
            px, pw = int(self.w * 0.66), int(self.w * 0.29)
            py = y0 - int(self.h * 0.01)
            ph = int(self.h * 0.52)
            caixa = self.pg.Rect(px, py, pw, ph)
            self.pg.draw.rect(self.tela, COR_CARTAO, caixa, border_radius=18)
            self.pg.draw.rect(self.tela, COR_BORDA_CARTAO, caixa, 2, border_radius=18)
            if sup is not None:
                w, h = sup.get_size()
                f = min((pw - 24) / w, (ph - 24 - self.f_peq.get_height()) / h)
                novo = (max(1, round(w * f)), max(1, round(h * f)))
                try:
                    sup = self.pg.transform.smoothscale(sup, novo)
                except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                    sup = self.pg.transform.scale(sup, novo)
                self.tela.blit(sup, (px + (pw - novo[0]) // 2, py + 12))
                if nome:
                    s = self.f_peq.render(self._corta(nome, self.f_peq, pw - 24),
                                          True, COR_TEXTO_FRACO)
                    self.tela.blit(s, (px + (pw - s.get_width()) // 2,
                                       py + ph - s.get_height() - 12))
            else:
                self._icone('imagem', px + (pw - 48) // 2, py + (ph - 48) // 2,
                            48, COR_TEXTO_FRACO)
            self._rodape([('A', T['rodape_confirmar']), ('B', T['rodape_voltar'])])
            self.pg.display.flip()
            for ev in self.eventos():
                if ev in ('cima', 'baixo'):
                    sel = 1 - sel
                elif ev == 'ok':
                    return sel == 0
                elif ev in ('voltar', 'sair'):
                    return False
            relogio.tick(30)


def descricao_voltar(tela):
    """Text for the settings screen: which back button is in use, if any."""
    if tela.tecla_voltar is not None:
        return T['voltar_tecla_n'].format(nome=tela.pg.key.name(tela.tecla_voltar))
    if tela.botoes_voltar:
        ids = sorted(tela.botoes_voltar)
        if len(ids) == 1:
            return T['voltar_botao_n'].format(id=ids[0])
        return T['voltar_botoes_n'].format(ids=', '.join(str(i) for i in ids))
    return T['voltar_nao_definido']


def configuracoes(tela):
    """Settings screen: language, back button, frames, the CoverSwap
    image, the image sources (primary/secondary), the SteamGridDB
    filters and the app update (1.2.12, moved from the main menu),
    saved in config.json."""
    sel_cfg = 0  # the settings menu reopens on the last option used
    while True:
        nome_idioma = dict(IDIOMAS).get(IDIOMA_ATUAL, IDIOMA_ATUAL)
        estado_moldura = T['ligado'] if molduras_ligadas() else T['desligado']
        formato = T[imagem_coverswap()]
        cfg = sgdb_cfg()
        nome_primaria = T['fonte_iiddb'] if cfg['primaria'] == 'iiddb' else T['fonte_sgdb']
        nome_secundaria = {'iiddb': T['fonte_iiddb'], 'sgdb': T['fonte_sgdb'],
                           'nenhuma': T['fonte_nenhuma']}[cfg['secundaria']]
        estado_chave_sgdb = T['sgdb_chave_ok'] if ler_chave_sgdb() else T['sgdb_chave_falta']
        escolha = tela.menu([T['idioma'], T['botao_voltar'], T['molduras'],
                             T['imagem_coverswap'], T['fonte_primaria'],
                             T['fonte_secundaria'], T['sgdb'], T['atualizar'],
                             T['voltar']],
                            painel_info=[T['idioma_atual'].format(idioma=nome_idioma),
                                         T['voltar_atual'].format(botao=descricao_voltar(tela)),
                                         T['molduras_atual'].format(estado=estado_moldura),
                                         T['imagem_coverswap_atual'].format(formato=formato),
                                         T['fonte_primaria_atual'].format(fonte=nome_primaria),
                                         T['fonte_secundaria_atual'].format(fonte=nome_secundaria),
                                         T['sgdb_chave_atual'].format(estado=estado_chave_sgdb),
                                         T['versao_atual'].format(versao=VERSAO)],
                            icones=['idioma', 'botao_voltar', 'molduras', 'imagem',
                                    'trocar', 'trocar', 'imagem', 'atualizar',
                                    'voltar'],
                            sel_inicial=sel_cfg)
        if escolha == 8:
            return
        sel_cfg = escolha
        if escolha == 0:
            opcoes = [(nome + (' ✓' if codigo == IDIOMA_ATUAL else ''))
                      for codigo, nome in IDIOMAS]
            opcoes.append(T['voltar'])
            sel = tela.menu(opcoes, icones=[None] * len(IDIOMAS) + ['voltar'])
            if sel < len(IDIOMAS):
                CONFIG['idioma'] = IDIOMAS[sel][0]
                gravar_config(CONFIG)
                definir_idioma(IDIOMAS[sel][0])
            continue
        if escolha == 2:
            CONFIG['molduras'] = not molduras_ligadas()
            gravar_config(CONFIG)
            continue
        if escolha == 3:
            opcoes = [(T[codigo] + (' ✓' if codigo == imagem_coverswap() else ''))
                      for codigo in (IMAGEM_RETANGULAR, IMAGEM_QUADRADA)]
            opcoes.append(T['voltar'])
            sel = tela.menu(opcoes, icones=[None, None, 'voltar'])
            if sel < 2:
                escolha_img = (IMAGEM_RETANGULAR, IMAGEM_QUADRADA)[sel]
                resultado = aplicar_imagem_coverswap(escolha_img)
                if resultado == 'ok':
                    CONFIG['imagem_coverswap'] = escolha_img
                    gravar_config(CONFIG)
                    tela.mensagem([T['imagem_coverswap_ok'].format(formato=T[escolha_img]),
                                   T['imagem_coverswap_atualizar']])
                elif resultado == 'sem_arquivos':
                    tela.mensagem([T['imagem_coverswap_sem_arquivos']])
                else:
                    tela.mensagem([T['imagem_coverswap_erro']])
            continue
        if escolha == 4:
            opcoes = [(T['fonte_iiddb'] + (' ✓' if cfg['primaria'] == 'iiddb' else '')),
                      (T['fonte_sgdb'] + (' ✓' if cfg['primaria'] == 'sgdb' else '')),
                      T['voltar']]
            sel = tela.menu(opcoes, icones=[None, None, 'voltar'])
            if sel < 2:
                _sgdb_config_set('primaria', ('iiddb', 'sgdb')[sel])
            continue
        if escolha == 5:
            opcoes = [(T['fonte_iiddb'] + (' ✓' if cfg['secundaria'] == 'iiddb' else '')),
                      (T['fonte_sgdb'] + (' ✓' if cfg['secundaria'] == 'sgdb' else '')),
                      (T['fonte_nenhuma'] + (' ✓' if cfg['secundaria'] == 'nenhuma' else '')),
                      T['voltar']]
            sel = tela.menu(opcoes, icones=[None, None, None, 'voltar'])
            if sel < 3:
                _sgdb_config_set('secundaria', ('iiddb', 'sgdb', 'nenhuma')[sel])
            continue
        if escolha == 6:
            config_sgdb(tela)
            continue
        if escolha == 7:
            atualizar(tela)
            continue
        capturado = tela.capturar_voltar()
        if capturado is not None:
            CONFIG['voltar'] = capturado
            gravar_config(CONFIG)
            tela.aplicar_voltar()


def config_sgdb(tela):
    """SteamGridDB filters (Settings > SteamGridDB), saved in
    config.json: cover size, style, file type and tags. Animated and
    epilepsy are never requested; the API has no sort or language
    parameter, so it answers by score. The style applies to covers
    and backgrounds (logos and icons have their own style sets)."""
    sel_sgdb = 0  # the SteamGridDB menu reopens on the last option used
    while True:
        cfg = sgdb_cfg()
        estado = lambda v: T['ligado'] if v else T['desligado']
        nome_mime = {'todos': T['sgdb_mime_todos'], 'png': 'PNG',
                     'jpg': 'JPG', 'webp': 'WebP'}[cfg['mime']]
        escolha = tela.menu([T['sgdb_dimensao'], T['sgdb_estilo'], T['sgdb_mime'],
                             T['sgdb_humor'], T['sgdb_nsfw'], T['sgdb_untagged'],
                             T['voltar']],
                            painel_info=[T['sgdb_dimensao_atual'].format(tamanho=_rotulo_dimensao(cfg['grid_dimensao'])),
                                         T['sgdb_estilo_atual'].format(estilo=T['sgdb_estilo_' + cfg['estilo']]),
                                         T['sgdb_mime_atual'].format(tipo=nome_mime),
                                         T['sgdb_humor_atual'].format(estado=estado(cfg['humor'])),
                                         T['sgdb_nsfw_atual'].format(estado=estado(cfg['nsfw'])),
                                         T['sgdb_untagged_atual'].format(estado=estado(cfg['untagged']))],
                            icones=[None, None, None, None, None, None, 'voltar'],
                            sel_inicial=sel_sgdb)
        if escolha == 6:
            return
        sel_sgdb = escolha
        if escolha == 0:
            opcoes = [(_rotulo_dimensao(d) + (' ✓' if d == cfg['grid_dimensao'] else ''))
                      for d in SGDB_DIMENSOES]
            opcoes.append(T['voltar'])
            sel = tela.menu(opcoes, icones=[None] * len(SGDB_DIMENSOES) + ['voltar'])
            if sel < len(SGDB_DIMENSOES):
                _sgdb_config_set('grid_dimensao', SGDB_DIMENSOES[sel])
            continue
        if escolha == 1:
            opcoes = [(T['sgdb_estilo_' + e] + (' ✓' if e == cfg['estilo'] else ''))
                      for e in SGDB_ESTILOS]
            opcoes.append(T['voltar'])
            sel = tela.menu(opcoes, icones=[None] * len(SGDB_ESTILOS) + ['voltar'])
            if sel < len(SGDB_ESTILOS):
                _sgdb_config_set('estilo', SGDB_ESTILOS[sel])
            continue
        if escolha == 2:
            opcoes = [(T['sgdb_mime_todos'] + (' ✓' if cfg['mime'] == 'todos' else '')),
                      ('PNG' + (' ✓' if cfg['mime'] == 'png' else '')),
                      ('JPG' + (' ✓' if cfg['mime'] == 'jpg' else '')),
                      ('WebP' + (' ✓' if cfg['mime'] == 'webp' else '')),
                      T['voltar']]
            sel = tela.menu(opcoes, icones=[None, None, None, None, 'voltar'])
            if sel < 4:
                _sgdb_config_set('mime', ('todos', 'png', 'jpg', 'webp')[sel])
            continue
        # Toggles: Humor (3), Adult content (4), Untagged (5).
        chave = ('humor', 'nsfw', 'untagged')[escolha - 3]
        _sgdb_config_set(chave, not cfg[chave])


def escolher_sistemas(tela):
    """Checklist of the systems with games: A toggles, B goes back saving.
    Saved in config.json; nothing saved means all systems are processed."""
    sistemas = sistemas_com_jogos()
    if not sistemas:
        tela.mensagem([T['sem_sistemas']])
        return
    nomes = [s for s, _ in sistemas]
    opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
    opcoes += [T['marcar_todos'], T['desmarcar_todos']]
    if 'sistemas' in CONFIG:
        salvos = CONFIG.get('sistemas')
        marcadas = {i for i, s in enumerate(nomes)
                    if isinstance(salvos, list) and s in salvos}
    else:
        marcadas = set(range(len(nomes)))
    escolhidas = tela.lista_marcacao(
        opcoes, marcadas,
        [T['sistemas_titulo'].format(n=len(nomes)), T['sistemas_ajuda']],
        acoes_todos=True)
    # The two action rows never enter the config: only real systems.
    CONFIG['sistemas'] = [nomes[i] for i in sorted(escolhidas) if i < len(nomes)]
    gravar_config(CONFIG)


def escolher_moldura(tela):
    """Frame picker: pick a system, then one of its iiDB frames (A
    confirms, B cancels without changing anything). One frame per
    system, saved in config.json; without a pick, the recommended
    frame is used. Run "Trocar todas as capas" afterwards to apply it."""
    sel_sis = 0  # the system list reopens on the last system used
    while True:
        sistemas = sistemas_com_jogos()
        if not sistemas:
            tela.mensagem([T['sem_sistemas']])
            return
        nomes = [s for s, _ in sistemas]
        opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
        opcoes.append(T['voltar'])
        sel = tela.menu(opcoes, [T['moldura_sistema']],
                        icones=[None] * len(nomes) + ['voltar'],
                        sel_inicial=sel_sis)
        if sel == len(opcoes) - 1:
            return
        sel_sis = sel
        sistema = nomes[sel]
        chave = ler_chave()
        if not chave:
            tela.mensagem([T['sem_chave'], ARQ_CHAVE])
            continue
        api = Api(chave, avisar=lambda msg: None)
        tela.progresso(T['carregando'], 0, 0)
        try:
            resultados = api.resolver_plataformas([sistema], candidatos=6)
            bordas = (resultados[0].get('artwork') or {}).get('platform_border') or []
        except ErroChave:
            tela.mensagem([T['chave_invalida']])
            continue
        except urllib.error.URLError:
            tela.mensagem([T['sem_rede']])
            continue
        except Exception as e:  # noqa: BLE001 - show it and go back to the list
            tela.mensagem([f"{T['rel_erro']}  {e}"])
            continue
        if not bordas:
            tela.mensagem([T['moldura_sem']])
            continue
        candidatos = []
        for arte in bordas:
            try:
                dados = baixar(arte['url'])
                sup = tela.pg.image.load(io.BytesIO(dados), 'moldura.png')
                candidatos.append((arte, sup))
            except Exception:  # noqa: BLE001 - this candidate is skipped
                continue
        if not candidatos:
            tela.mensagem([T['moldura_erro']])
            continue
        escolhidas = CONFIG.get('molduras_escolhidas')
        atual = escolhidas.get(sistema) if isinstance(escolhidas, dict) else None
        escolhida = tela.galeria_moldura(candidatos, atual)
        if escolhida is None:
            continue
        novas = dict(escolhidas) if isinstance(escolhidas, dict) else {}
        novas[sistema] = escolhida.get('id')
        CONFIG['molduras_escolhidas'] = novas
        gravar_config(CONFIG)


def escolher_imagem(tela):
    """Game image picker: pick a system, then a game, then one of its
    covers (A confirms, B cancels without changing anything). The
    covers come from the configured sources, primary first, then
    secondary (Settings > Primary/Secondary source) — the gallery
    shows the source of each one. The pick is applied at once (frame
    on top when frames are on) and saved in cache.json, by game;
    batch runs use the pick, and fall back to the recommended cover
    if it is gone."""
    sel_sis = 0  # the system list reopens on the last system used
    while True:
        sistemas = sistemas_com_jogos()
        if not sistemas:
            tela.mensagem([T['sem_sistemas']])
            return
        nomes = [s for s, _ in sistemas]
        opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
        opcoes.append(T['voltar'])
        sel = tela.menu(opcoes, [T['moldura_sistema']],
                        icones=[None] * len(nomes) + ['voltar'],
                        sel_inicial=sel_sis)
        if sel == len(opcoes) - 1:
            return
        sel_sis = sel
        sistema = nomes[sel]
        jogos = [j for s, _, j in ler_jogos() if s == sistema and j.get('capa')]
        jogos.sort(key=lambda j: (j['nome'] or j['md5'] or '').lower())
        selj_guardado = 0  # the game list reopens on the last game used
        while True:
            cache = ler_cache()
            opcoes_j = []
            for j in jogos:
                chave_j = f"{sistema}/{j['md5'] or j['nome']}"
                nome = j['nome'] or j['md5'] or '?'
                if cache.get(chave_j, {}).get('imagem'):
                    nome += ' ✓'
                if capa_existente(j) is None:
                    nome += f" ({T['jogo_sem_capa']})"
                opcoes_j.append(nome)
            opcoes_j.append(T['voltar'])
            extra = f"{T['imagem_jogo']} ({len(jogos)} {T['jogos_n']})"
            selj = tela.menu(opcoes_j, [extra], icones=[None] * len(jogos) + ['voltar'],
                             sel_inicial=selj_guardado)
            if selj == len(opcoes_j) - 1:
                break
            selj_guardado = selj
            jogo = jogos[selj]
            chave_j = f"{sistema}/{jogo['md5'] or jogo['nome']}"
            chave = ler_chave()
            if not chave:
                tela.mensagem([T['sem_chave'], ARQ_CHAVE])
                continue
            api = Api(chave, avisar=lambda msg: None)
            sgdb = Sgdb(ler_chave_sgdb(), avisar=lambda msg: None) if ler_chave_sgdb() else None
            tela.progresso(T['carregando'], 0, 0)
            # The candidates come from the configured sources, in
            # order (Settings > Primary/Secondary source): the first
            # source with covers for this game wins, like the batch.
            candidatos = []  # (artwork dict, surface, source)
            achou_alguma = False
            incerto = False
            abortar = False
            for fonte in ordem_fontes('boxart', sgdb is not None):
                if fonte == 'iiddb':
                    try:
                        resultados = api.resolver([pedido_para(sistema, jogo, candidatos=6)])
                        res = resultados[0]
                    except ErroChave:
                        tela.mensagem([T['chave_invalida']])
                        abortar = True
                        break
                    except urllib.error.URLError:
                        tela.mensagem([T['sem_rede']])
                        abortar = True
                        break
                    except Exception as e:  # noqa: BLE001 - show it and go back to the list
                        tela.mensagem([f"{T['rel_erro']}  {e}"])
                        abortar = True
                        break
                    status = (res.get('match') or {}).get('status', res.get('status'))
                    if status == 'needs_choice':
                        incerto = True
                        continue
                    if status != 'matched':
                        if status == 'not_found':
                            continue
                        tela.mensagem([f"{T['rel_erro']}  {json.dumps(res)[:200]}"])
                        abortar = True
                        break
                    capas = (res.get('artwork') or {}).get('boxart') or []
                    if capas:
                        achou_alguma = True
                    for arte in capas:
                        try:
                            dados = baixar(arte['url'])
                            sup = tela.pg.image.load(io.BytesIO(dados), 'capa.png')
                            candidatos.append((arte, sup, 'iiddb'))
                        except Exception:  # noqa: BLE001 - this candidate is skipped
                            continue
                else:
                    try:
                        lista = listar_sgdb(sgdb, 'boxart', sistema, jogo, cache)
                    except ErroChaveSgdb:
                        tela.mensagem([T['sgdb_chave_invalida']])
                        abortar = True
                        break
                    except ErroLimiteSgdb:
                        tela.mensagem([T['sgdb_limite']])
                        abortar = True
                        break
                    if lista:
                        achou_alguma = True
                    for arte in lista:
                        try:
                            dados = baixar(arte['url'])
                            dica = os.path.splitext(arte['url'].split('?')[0])[1] or '.png'
                            sup = tela.pg.image.load(io.BytesIO(dados), 'capa' + dica)
                            candidatos.append((arte, sup, 'sgdb'))
                        except Exception:  # noqa: BLE001 - this candidate is skipped
                            continue
                if candidatos:
                    break
            if abortar:
                continue
            if not candidatos:
                # Nothing anywhere: the 'could not load' message when
                # candidates existed but none loaded, the iiDB 'not
                # sure' message when it was unsure, else the plain
                # 'no images' one.
                if achou_alguma:
                    tela.mensagem([T['imagem_erro']])
                elif incerto:
                    tela.mensagem([T['imagem_incerto']])
                else:
                    tela.mensagem([T['imagem_sem']])
                continue
            # The SteamGridDB game id found above is kept for the
            # next run (and the next batch), even when the user
            # cancels the gallery without picking anything.
            gravar_cache(cache)
            atual = (cache.get(chave_j, {}).get('imagem')
                     or cache.get(chave_j, {}).get('arte'))
            escolhida = tela.galeria_imagem(candidatos, atual)
            if escolhida is None:
                continue
            fonte_escolhida = 'iiddb'
            for arte, _sup, fonte in candidatos:
                if arte is escolhida:
                    fonte_escolhida = fonte
                    break
            marca = _marca_arte(escolhida, fonte_escolhida)
            capa_tipo = 'sgdb' if fonte_escolhida == 'sgdb' else 'boxart'
            try:
                dados = baixar(escolhida['url'])
            except urllib.error.URLError:
                tela.mensagem([T['sem_rede']])
                continue
            except Exception as e:  # noqa: BLE001
                tela.mensagem([f"{T['rel_erro']}  {e}"])
                continue
            linhas = []
            cache2 = ler_cache()
            superficies, _tem, marcas = {}, set(), {}
            if molduras_ligadas():
                superficies, _tem, marcas = buscar_molduras(api, [sistema], cache2, False, linhas)
            if 'capa' in jogo.get('campos_novos', ()):
                # No <thumbnail> in the gamelist yet: write the field
                # first (with backup), so the downloaded cover has
                # somewhere to be found; a failed write changes nothing.
                if not _escrever_campo_gamelist(jogo, 'thumbnail'):
                    tela.mensagem([T['erro_gamelist']])
                    continue
            try:
                guardar_original(jogo['capa'])
                gravar_capa(dados, jogo['capa'], escolhida['url'], superficies.get(sistema))
            except Exception as e:  # noqa: BLE001
                tela.mensagem([f"{T['rel_erro']}  {e}"])
                continue
            if 'capa' in jogo.get('campos_novos', ()):
                # Record the file+field this run created, so Undo
                # can remove them later (there was no original to
                # restore).
                _registrar_criado(cache2, sistema, jogo, 'thumbnail', jogo['capa'])
            marca_moldura = marcas.get(sistema) if superficies.get(sistema) is not None else None
            entrada = {'status': 'matched', 'arte': marca,
                       'moldura': marca_moldura, 'imagem': marca,
                       'capa_tipo': capa_tipo}
            if cache2.get(chave_j, {}).get('tipos'):
                entrada['tipos'] = cache2[chave_j]['tipos']
            _preservar_sgdb(cache2, chave_j, entrada)
            cache2[chave_j] = entrada
            # The cover mark is also recorded per type, so the
            # per-type batch knows this cover is already applied.
            _guardar_tipo(cache2, chave_j, 'boxart', marca)
            gravar_cache(cache2)
            tela.mensagem([T['imagem_aplicada'].format(jogo=jogo['nome'] or jogo['md5'])])


def assistente(tela):
    """First-run wizard: shows only when there is no key-iidb.txt yet.
    Three steps — welcome, test connection, done — in the new visual.
    The key is never typed on the controller: step 1 explains where to
    create it (accounts.iisu.network) and where to put the key-iidb.txt
    file, step 2 tests the connection. B skips the wizard anywhere;
    the app keeps working without a key (downloads just report the
    missing key, as before)."""
    passo = 1
    info = None
    while True:
        if passo == 1:
            sel = tela.menu([T['ast_continuar'], T['ast_pular']],
                            painel_info=[T['ast_passo'].format(i=1), T['ast_bemvindo'],
                                         T['ast_oque'], T['ast_chave1'], T['ast_chave2'],
                                         T['ast_chave3'], T['ast_chave4']],
                            icones=['sim', 'voltar'])
            if sel == 0:
                passo = 2
            else:
                return
        elif passo == 2:
            sel = tela.menu([T['ast_testar'], T['voltar'], T['ast_pular']],
                            painel_info=[T['ast_passo'].format(i=2), T['ast_chave1'],
                                         T['ast_chave2'], T['ast_chave3'], T['ast_chave4']],
                            icones=['sim', 'voltar', 'voltar'])
            if sel == 2:
                return
            if sel == 1:
                passo = 1
                continue
            chave = ler_chave()
            if not chave:
                tela.mensagem([T['sem_chave'], ARQ_CHAVE])
                continue
            tela.progresso(T['conectando'], 0, 0)
            try:
                info = Api(chave).acesso()
            except ErroChave:
                tela.mensagem([T['chave_invalida']])
                continue
            except urllib.error.URLError:
                tela.mensagem([T['sem_rede']])
                continue
            passo = 3
        else:
            linhas = [T['ast_pronto']]
            if info:
                linhas.append(T['plano'].format(tier=(info.get('tier') or {}).get('name', '?')))
            tela.mensagem(linhas)
            return


def baixar_tipo(tela, tipo):
    """Downloads one image type (from Baixar imagens): confirm, run,
    report. tipo is a TIPOS key; 'boxart' is the cover flow, with
    frames and the per-game pick, as before."""
    rotulo = T[TIPOS[tipo]['rotulo']]
    if tela.menu([T['sim'], T['nao']], [T['confirma_tipo'].format(tipo=rotulo)],
                 icones=['sim', 'voltar']) != 0:
        return
    chave = ler_chave()
    if not chave:
        tela.mensagem([T['sem_chave'], ARQ_CHAVE])
        return
    estado = {'parar': False, 'aviso': ''}

    def parar():
        if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
            estado['parar'] = True
        return estado['parar']

    def avisar(msg):
        estado['aviso'] = msg

    api = Api(chave, avisar=avisar)
    sgdb = Sgdb(ler_chave_sgdb(), avisar=avisar) if ler_chave_sgdb() else None
    tela.progresso(T['conectando'], 0, 0)
    estado['parar'] = False
    try:
        info = api.acesso()
        plano = T['plano'].format(tier=(info.get('tier') or {}).get('name', '?'))
        tela.progresso(T['lendo'], 0, 0, plano)
        if tipo == 'boxart':
            cont, linhas, parado = processar(
                api, False, lambda t, a, b, capa=None: tela.progresso(t, a, b, estado['aviso'] or plano, capa=capa), parar, sgdb=sgdb)
        else:
            cont, linhas, parado = processar_tipo(
                api, tipo, lambda t, a, b, capa=None: tela.progresso(t, a, b, estado['aviso'] or plano, capa=capa), parar, sgdb=sgdb)
    except ErroChave:
        tela.mensagem([T['chave_invalida']])
        return
    except urllib.error.URLError:
        tela.mensagem([T['sem_rede']])
        return
    if sgdb is None and sgdb_configurado():
        linhas.append(T['sgdb_sem_chave'])
    if not tela.tem_botao_voltar():
        linhas.append(T['aviso_sem_botao'])
    escrever_relatorio(cont, linhas, False, tipo=None if tipo == 'boxart' else tipo)
    topo = T['cancelado'] if parado else T['fim']
    if tipo == 'boxart':
        resumo = T['resumo'].format(**cont)
    else:
        resumo = T['resumo_tipo'].format(tipo=rotulo, **cont)
    linhas_msg = [topo, resumo, T['resumo2'].format(**cont)]
    if cont.get('pulados'):
        linhas_msg.append(T['resumo_pulados'].format(n=cont['pulados'],
                                                     campo=TIPOS[tipo]['campo']))
    linhas_msg.append(T['relatorio'])
    tela.mensagem(linhas_msg)


def reduzir_capas_tela(tela):
    """Shrink cover size (Aplicar submenu): confirm, run with progress and
    cancel on the back button, report — the same pattern as
    baixar_tipo, without needing a key or the network."""
    if tela.menu([T['reduzir_sim'], T['nao']],
                 [T['reduzir_confirma1'], T['reduzir_confirma2'],
                  T['reduzir_confirma3']],
                 icones=['reduzir', 'voltar']) != 0:
        return
    estado = {'parar': False}

    def parar():
        if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
            estado['parar'] = True
        return estado['parar']

    tela.progresso(T['reduzir_lendo'], 0, 0)
    cont = reduzir_capas(
        progresso=lambda sis, i, n, caminho: tela.progresso(
            T['sistema'].format(sis=sis, i=i, n=n), i, n,
            capa=(os.path.basename(caminho), caminho)),
        parar=parar)
    if cont['status'] == 'sem_pil':
        tela.mensagem([T['reduzir_sem_pil']])
        return
    if cont['status'] == 'sem_espaco':
        tela.mensagem([T['reduzir_sem_espaco']])
        return
    if not cont['reduzidas'] and not cont['parado']:
        linhas_msg = [T['reduzir_nenhuma']]
        if cont['erros']:
            linhas_msg.append(T['reduzir_erros'].format(n=cont['erros']))
        tela.mensagem(linhas_msg)
        return
    linhas_msg = [T['reduzir_cancelado'] if cont['parado'] else T['fim'],
                  T['reduzir_resumo'].format(
                      n=cont['reduzidas'],
                      antes=cont['antes'] // (1024 * 1024),
                      depois=cont['depois'] // (1024 * 1024))]
    if cont['erros']:
        linhas_msg.append(T['reduzir_erros'].format(n=cont['erros']))
    linhas_msg.append(T['reduzir_backup'])
    tela.mensagem(linhas_msg)


def restaurar_capas_tela(tela):
    """Restore original cover size (Aplicar submenu): plan first —
    no kept originals, or none restorable, says so with the counts —
    then confirm with counts and size, run cover by cover with
    preview and cancel on the back button, report. The
    reduzir_capas_tela pattern, without needing a key or network."""
    tela.progresso(T['restaurar_lendo'], 0, 0)
    plano = planejar_restaurar_capas()
    if plano['status'] == 'sem_pil':
        tela.mensagem([T['restaurar_sem_pil']])
        return
    total_guardadas = (len(plano['restaurar']) + len(plano['grandes'])
                       + len(plano['sem_capa']) + len(plano['erros']))
    if not total_guardadas:
        tela.mensagem([T['restaurar_nenhuma']])
        return
    if not plano['restaurar']:
        tela.mensagem([T['restaurar_nada'].format(
            grandes=len(plano['grandes']), sem=len(plano['sem_capa']))])
        return
    linhas = [T['restaurar_confirma'],
              T['restaurar_contagem'].format(
                  n=len(plano['restaurar']),
                  mb=plano['bytes'] // (1024 * 1024),
                  grandes=len(plano['grandes']),
                  sem=len(plano['sem_capa'])),
              T['restaurar_aviso']]
    if tela.menu([T['restaurar_sim'], T['nao']], linhas,
                 icones=['restaurar', 'voltar']) != 0:
        return
    estado = {'parar': False, 'ultima': None}

    def parar():
        if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
            estado['parar'] = True
        return estado['parar']

    def progresso(sis, feitos, total, caminho):
        if caminho is not None:
            estado['ultima'] = (os.path.basename(caminho), caminho)
        tela.progresso(
            T['sistema'].format(sis=sis, i=min(feitos + 1, total), n=total)
            if sis else T['restaurar_lendo'],
            feitos, total, capa=estado['ultima'])

    cont = restaurar_capas(progresso=progresso, parar=parar, plano=plano)
    linhas_msg = [T['restaurar_cancelado'] if cont['parado'] else T['fim'],
                  T['restaurar_resumo'].format(
                      n=cont['restauradas'],
                      puladas=cont['puladas_grandes'] + cont['sem_capa'],
                      erros=cont['erros'])]
    if cont['restauradas']:
        linhas_msg.append(T['restaurar_reiniciar'])
    tela.mensagem(linhas_msg)


def _escolher_sistema(tela, sel_inicial=0):
    """System picker shared by the framing flows, the same list
    Escolher moldura/imagem show. Returns (sistema, sel) or
    (None, sel) when the user goes back (or there are no systems)."""
    sistemas = sistemas_com_jogos()
    if not sistemas:
        tela.mensagem([T['sem_sistemas']])
        return None, sel_inicial
    nomes = [s for s, _ in sistemas]
    opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
    opcoes.append(T['voltar'])
    sel = tela.menu(opcoes, [T['moldura_sistema']],
                    icones=[None] * len(nomes) + ['voltar'],
                    sel_inicial=sel_inicial)
    if sel == len(opcoes) - 1:
        return None, sel_inicial
    return nomes[sel], sel


def _moldura_para_tela(tela, sistema, cache):
    """(surface, marca) of the system's frame for a framing flow,
    or (None, None) after showing why not — no iiDB key, rejected
    key, or no frame available for the system. Nothing is changed
    in those cases. The cache is saved when the frame was fetched,
    so its mark stays current."""
    chave = ler_chave()
    if not chave:
        tela.mensagem([T['sem_chave'], ARQ_CHAVE])
        return None, None
    api = Api(chave, avisar=lambda msg: None)
    tela.progresso(T['carregando'], 0, 0)
    try:
        sup, marca = obter_moldura(api, sistema, cache)
    except ErroChave:
        tela.mensagem([T['chave_invalida']])
        return None, None
    if sup is None:
        tela.mensagem([T['emoldurar_sem_moldura'].format(sistema=sistema)])
        return None, None
    gravar_cache(cache)
    return sup, marca


def emoldurar_um_jogo(tela):
    """Frame one game's current cover (Emoldurar capas): pick the
    system, then the game, confirm with the cover on show, apply in
    place. A cover the app already framed warns that framing again
    pastes a second frame; a game with no cover file says so."""
    sel_sis = 0  # the system list reopens on the last system used
    while True:
        sistema, sel_sis = _escolher_sistema(tela, sel_sis)
        if sistema is None:
            return
        jogos = [j for s, _, j in ler_jogos() if s == sistema and j.get('capa')]
        jogos.sort(key=lambda j: (j['nome'] or j['md5'] or '').lower())
        selj_guardado = 0  # the game list reopens on the last game used
        while True:
            opcoes_j = []
            for j in jogos:
                nome = j['nome'] or j['md5'] or '?'
                if capa_existente(j) is None:
                    nome += f" ({T['jogo_sem_capa']})"
                opcoes_j.append(nome)
            opcoes_j.append(T['voltar'])
            extra = f"{T['imagem_jogo']} ({len(jogos)} {T['jogos_n']})"
            selj = tela.menu(opcoes_j, [extra],
                             icones=[None] * len(jogos) + ['voltar'],
                             sel_inicial=selj_guardado)
            if selj == len(opcoes_j) - 1:
                break
            selj_guardado = selj
            jogo = jogos[selj]
            nome = jogo['nome'] or jogo['md5'] or '?'
            caminho_capa = capa_existente(jogo)
            if caminho_capa is None:
                tela.mensagem([T['emoldurar_sem_capa_arquivo']])
                continue
            cache = ler_cache()
            sup, marca = _moldura_para_tela(tela, sistema, cache)
            if sup is None:
                continue
            linhas = [T['emoldurar_confirma_jogo'].format(jogo=nome,
                                                          sistema=sistema),
                      T['emoldurar_original_guardado']]
            if capa_ja_emoldurada(cache, sistema, jogo):
                linhas.append(T['emoldurar_ja_tem'])
            if not tela.confirmar_previa(linhas, (nome, caminho_capa),
                                         T['emoldurar_sim']):
                continue
            try:
                emoldurar_capa_jogo(sistema, jogo, sup, marca, cache)
            except Exception as e:  # noqa: BLE001 - show it, nothing changed
                tela.mensagem([f"{T['rel_erro']}  {e}"])
                continue
            gravar_cache(cache)
            _relatorio_emoldurar(sistema, [nome])
            tela.mensagem([T['emoldurar_ok'].format(jogo=nome)])


def emoldurar_sistema_tela(tela):
    """Frame every cover of a system (Emoldurar capas): pick the
    system, confirm with the counts (framed / already framed / no
    cover file) and the outside-the-app warning, run cover by cover
    with preview and cancel on the back button, report — the
    reduzir_capas_tela pattern."""
    sel_sis = 0  # the system list reopens on the last system used
    while True:
        sistema, sel_sis = _escolher_sistema(tela, sel_sis)
        if sistema is None:
            return
        cache = ler_cache()
        plano = planejar_emoldurar_sistema(sistema, cache)
        if not plano['emoldurar']:
            tela.mensagem([T['emoldurar_nenhuma'].format(
                sistema=sistema, ja=len(plano['ja']),
                sem=len(plano['sem_arquivo']))])
            continue
        sup, marca = _moldura_para_tela(tela, sistema, cache)
        if sup is None:
            continue
        linhas = [T['emoldurar_sistema_confirma'].format(sistema=sistema),
                  T['emoldurar_sistema_contagem'].format(
                      n=len(plano['emoldurar']), ja=len(plano['ja']),
                      sem=len(plano['sem_arquivo'])),
                  T['emoldurar_sistema_aviso'],
                  T['emoldurar_original_guardado']]
        if tela.menu([T['emoldurar_sim'], T['nao']], linhas,
                     icones=['emoldurar', 'voltar']) != 0:
            continue
        estado = {'parar': False, 'ultima': None}

        def parar():
            if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
                estado['parar'] = True
            return estado['parar']

        def progresso(sis, feitos, total, jogo):
            if jogo is not None:
                estado['ultima'] = (jogo['nome'] or jogo['md5'] or '?',
                                    capa_existente(jogo) or jogo['capa'])
            tela.progresso(
                T['sistema'].format(sis=sis, i=min(feitos + 1, total),
                                    n=total),
                feitos, total, capa=estado['ultima'])

        cont = emoldurar_sistema(sistema, sup, marca, cache,
                                 progresso=progresso, parar=parar,
                                 plano=plano)
        gravar_cache(cache)
        _relatorio_emoldurar(sistema, cont['nomes'])
        linhas_msg = [T['emoldurar_cancelado'] if cont['parado'] else T['fim'],
                      T['emoldurar_resumo'].format(
                          n=cont['emolduradas'],
                          puladas=cont['puladas_ja'] + cont['sem_arquivo'],
                          erros=cont['erros'])]
        if cont['emolduradas']:
            linhas_msg.append(T['emoldurar_reiniciar'])
        tela.mensagem(linhas_msg)


def _escolher_arquivo_solto(tela, raiz=None):
    """Folder browser for a loose image file: starts at ROMS,
    folders first, only .jpg/.jpeg/.png files selectable, B goes up
    a level and exits at the top. Returns the file path or None.
    Each folder reopens on the item last picked in it."""
    raiz = os.path.normpath(raiz or ROMS)
    pasta = raiz
    sel_por_pasta = {}
    while True:
        itens = listar_pasta_imagens(pasta)
        rel = os.path.relpath(pasta, raiz)
        titulo = T['emoldurar_pasta'] if rel == '.' \
            else f"{T['emoldurar_pasta']}  {rel}"
        opcoes = [nome + ('/' if eh_pasta else '')
                  for nome, _caminho, eh_pasta in itens]
        opcoes.append(T['voltar'])
        icones = ['pasta' if eh_pasta else 'imagem'
                  for _nome, _caminho, eh_pasta in itens] + ['voltar']
        linhas = [titulo] if itens else [titulo, T['emoldurar_pasta_vazia']]
        sel = tela.menu(opcoes, linhas, icones=icones,
                        sel_inicial=sel_por_pasta.get(pasta, 0))
        if sel == len(opcoes) - 1:
            if pasta == raiz:
                return None
            pasta = os.path.dirname(pasta)
            continue
        sel_por_pasta[pasta] = sel
        _nome, caminho, eh_pasta = itens[sel]
        if eh_pasta:
            pasta = os.path.normpath(caminho)
            continue
        return caminho


def emoldurar_arquivo_tela(tela):
    """Frame a loose image file (Emoldurar capas): pick the file in
    the folder browser, pick the system whose frame to apply,
    confirm with the image on show, apply in place. When the file
    is a game's cover the app already framed, the confirmation
    warns about the second frame, like the single-game flow."""
    caminho = _escolher_arquivo_solto(tela)
    if caminho is None:
        return
    sistema, _sel = _escolher_sistema(tela)
    if sistema is None:
        return
    cache = ler_cache()
    sup, marca = _moldura_para_tela(tela, sistema, cache)
    if sup is None:
        return
    nome = os.path.basename(caminho)
    linhas = [T['emoldurar_confirma_arquivo'].format(arquivo=nome,
                                                     sistema=sistema),
              T['emoldurar_original_guardado']]
    achado = _jogo_da_capa(caminho)
    if achado is not None and capa_ja_emoldurada(cache, achado[0], achado[1]):
        linhas.append(T['emoldurar_ja_tem'])
    if not tela.confirmar_previa(linhas, (nome, caminho), T['emoldurar_sim']):
        return
    try:
        emoldurar_arquivo_solto(caminho, sup, marca, cache)
    except Exception as e:  # noqa: BLE001 - show it, nothing changed
        tela.mensagem([f"{T['rel_erro']}  {e}"])
        return
    gravar_cache(cache)
    _relatorio_emoldurar(sistema, [nome])
    tela.mensagem([T['emoldurar_ok_arquivo'].format(arquivo=nome)])


def emoldurar_capas(tela):
    """Apply frame to covers submenu (1.2.12): one game cover, all
    covers of a system, or a loose image file — B back to the main
    menu. The submenu reopens on the last way used."""
    sel_emoldurar = 0
    while True:
        sel = tela.menu([T['emoldurar_um_jogo'],
                         T['emoldurar_sistema_opcao'],
                         T['emoldurar_arquivo_opcao'], T['voltar']],
                        [T['emoldurar_ajuda']],
                        icones=['imagem', 'lista', 'pasta', 'voltar'],
                        sel_inicial=sel_emoldurar)
        if sel == 3:
            return
        sel_emoldurar = sel
        if sel == 0:
            emoldurar_um_jogo(tela)
        elif sel == 1:
            emoldurar_sistema_tela(tela)
        else:
            emoldurar_arquivo_tela(tela)


def aplicar(tela):
    """Apply submenu (1.2.12): actions on covers already on the
    device — shrink cover size, restore the original cover size and
    apply frame to covers — B back to the main menu. The submenu
    reopens on the last option used."""
    sel_aplicar = 0
    while True:
        sel = tela.menu([T['reduzir_capas'], T['restaurar_capas'],
                         T['emoldurar_capas'], T['voltar']],
                        [T['aplicar_ajuda']],
                        icones=['reduzir', 'restaurar', 'emoldurar', 'voltar'],
                        sel_inicial=sel_aplicar)
        if sel == 3:
            return
        sel_aplicar = sel
        if sel == 0:
            reduzir_capas_tela(tela)
        elif sel == 1:
            restaurar_capas_tela(tela)
        else:
            emoldurar_capas(tela)


def baixar_imagens(tela):
    """Download images submenu: one option per image type, B back to
    the main menu. Each option downloads that type for the chosen
    systems, with progress and cancel on the back button."""
    opcoes = [T[TIPOS[t]['rotulo']] for t in ORDEM_TIPOS] + [T['voltar']]
    icones = [TIPOS[t]['icone'] for t in ORDEM_TIPOS] + ['voltar']
    sel_baixar = 0  # the submenu reopens on the last type used
    while True:
        sel = tela.menu(opcoes, icones=icones, sel_inicial=sel_baixar)
        if sel == len(opcoes) - 1:
            return
        sel_baixar = sel
        baixar_tipo(tela, ORDEM_TIPOS[sel])


def escolher(tela):
    """Choose submenu: systems, frame and game image, B back to the
    main menu. The frame and game image picks still apply only to
    the covers (boxart)."""
    sel_esc = 0  # the submenu reopens on the last option used
    while True:
        sel = tela.menu([T['escolher_sistemas'], T['escolher_moldura'],
                         T['escolher_imagem'], T['voltar']],
                        icones=['sistemas', 'moldura', 'imagem', 'voltar'],
                        sel_inicial=sel_esc)
        if sel == 3:
            return
        sel_esc = sel
        if sel == 0:
            escolher_sistemas(tela)
        elif sel == 1:
            escolher_moldura(tela)
        else:
            escolher_imagem(tela)


def modo_tela(pg, migrou=False):
    tela = Tela(pg)
    estado = {'parar': False, 'aviso': ''}

    if not ler_chave():
        assistente(tela)

    if migrou:
        tela.mensagem([T['migrou_tools']])

    def parar():
        if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
            estado['parar'] = True
        return estado['parar']

    sel_menu = 0  # the main menu reopens on the last option used
    while True:
        escolha = tela.menu([T['baixar_imagens'], T['aplicar'], T['escolher'],
                             T['simular'], T['desfazer'], T['config'],
                             T['sair']],
                            [T['versao_atual'].format(versao=VERSAO)],
                            icones=['atualizar', 'aplicar', 'lista', 'simular',
                                    'desfazer', 'config', 'sair'],
                            painel=True, subtitulo=True, sel_inicial=sel_menu)
        if escolha == 6:
            break
        sel_menu = escolha
        if escolha == 5:
            configuracoes(tela)
            continue
        if escolha == 4:
            restaurados, removidos = desfazer()
            linhas_msg = [T['desfeito'].format(n=restaurados)]
            if removidos:
                linhas_msg.append(T['desfeito_criados'].format(n=removidos))
            tela.mensagem(linhas_msg)
            continue
        if escolha == 2:
            escolher(tela)
            continue
        if escolha == 1:
            aplicar(tela)
            continue
        if escolha == 0:
            baixar_imagens(tela)
            continue
        # Simular (escolha == 3): covers only, as before, no confirm.
        chave = ler_chave()
        if not chave:
            tela.mensagem([T['sem_chave'], ARQ_CHAVE])
            continue

        def avisar(msg):
            estado['aviso'] = msg

        api = Api(chave, avisar=avisar)
        sgdb = Sgdb(ler_chave_sgdb(), avisar=avisar) if ler_chave_sgdb() else None
        tela.progresso(T['conectando'], 0, 0)
        estado['parar'] = False
        try:
            info = api.acesso()
            plano = T['plano'].format(tier=(info.get('tier') or {}).get('name', '?'))
            tela.progresso(T['lendo'], 0, 0, plano)
            cont, linhas, parado = processar(
                api, True, lambda t, a, b, capa=None: tela.progresso(t, a, b, estado['aviso'] or plano, capa=capa), parar, sgdb=sgdb)
        except ErroChave:
            tela.mensagem([T['chave_invalida']])
            continue
        except urllib.error.URLError:
            tela.mensagem([T['sem_rede']])
            continue
        if sgdb is None and sgdb_configurado():
            linhas.append(T['sgdb_sem_chave'])
        if not tela.tem_botao_voltar():
            linhas.append(T['aviso_sem_botao'])
        escrever_relatorio(cont, linhas, True)
        topo = T['cancelado'] if parado else T['fim_sim']
        tela.mensagem([topo, T['resumo'].format(**cont), T['resumo2'].format(**cont), T['relatorio']])
    if _GAMELISTS_ALTERADOS:
        # Fields were created or removed in this session: restart ES
        # (killed, so it cannot rewrite the gamelist on exit) so the
        # change is picked up — see reiniciar_es_gamelist (1.2.8).
        tela.mensagem([T['reinicio_es']])
        reiniciar_es_gamelist()
    pg.quit()


if __name__ == '__main__':
    argumentos = sys.argv[1:]
    # One-time move from Ports to Tools (1.2.6): best-effort, never
    # raises; the user is told once, on the launch where it happened.
    migrou = migrar_para_tools()
    pygame_ok = _pg()
    if '--texto' in argumentos or not pygame_ok:
        if migrou:
            print(T['migrou_tools'])
        modo_texto(argumentos)
    else:
        modo_tela(pygame_ok, migrou)

