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
    format), so gamelist.xml is never touched: EmulationStation rewrites that
    file itself and could undo any change made to it.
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
  - Choosing: main menu > Escolher sistemas lists the systems with
    games, to pick which ones to process (saved in config.json; all
    of them when nothing is saved). Main menu > Escolher moldura
    shows the iiDB frames of a system, to pick one per system (also
    saved in config.json); without a pick, the recommended frame is used.
  - Choosing a cover: main menu > Escolher imagem do jogo picks a
    system, then a game, and shows the game's iiDB cover options, to
    pick one. The pick is applied at once (frame on top when frames
    are on) and saved in cache.json, by game; batch runs use the pick,
    and fall back to the recommended cover if it is gone.
  - Games iiDB is not sure about ("needs_choice") or does not know
    ("not_found") are left alone and listed in relatorio.txt.

Usage
  On the device: Ports > CoverSwap (screen and controller, pygame).
  Over SSH:      python3 coverswap.py --texto [--simular | --desfazer]
  Testing:       CAPAS_ROMS=/path/to/roms python3 coverswap.py --texto --simular

The key goes in chave.txt, next to this file (one line). It is only sent to
the iiDB API, never to the image server, and never written anywhere else.

iiDB terms (iisu.network/terms, section 8): API access with the user's own
key, within the published limits; downloaded artwork may be kept for an
offline personal library. Artwork belongs to its respective owners.
"""
import io
import json
import os

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import shutil
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

VERSAO = '1.0'
PASTA = os.path.dirname(os.path.abspath(__file__))
ROMS = os.environ.get('CAPAS_ROMS', '/userdata/roms')
ARQ_CHAVE = os.path.join(PASTA, 'chave.txt')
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
ORIGINAIS = '.originais-coverswap'
NAO_ACHADO_DIAS = 30      # "not_found" games are not asked again for this long
IGNORAR = {'ports', 'pygame', 'imageviewer', 'recordings', 'library', 'tools', 'emulators', 'mpv'}


# ---------------------------------------------------------------- texts
# Every string the user sees lives here, in each language. `T` always holds
# the active language; `definir_idioma()` switches it. New languages only
# need a new entry in TRADUCOES and in IDIOMAS.
TRADUCOES = {
    'pt-BR': {
        'titulo': 'CoverSwap',
        'sub': 'Troca as capas dos jogos pelas do iiDB (iisu.network)',
        'trocar': 'Trocar todas as capas',
        'simular': 'Simular (mostra o que mudaria, sem trocar)',
        'desfazer': 'Desfazer (voltar as capas originais)',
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
        'imagem_n_de': 'Imagem {i} de {n}',
        'imagem_sem': 'Nenhuma imagem no iiDB para este jogo.',
        'imagem_incerto': 'O iiDB não tem certeza de qual é este jogo.',
        'imagem_erro': 'Não foi possível carregar as imagens. Confira o Wi-Fi.',
        'imagem_aplicada': 'Imagem aplicada a {jogo}.',
        'imagem_escolhida_falta': 'a imagem escolhida não está mais no iiDB; usando a recomendada',
        'idioma_atual': 'Idioma atual: {idioma}',
        'sair': 'Sair',
        'sem_chave': 'Chave do iiDB não encontrada. Coloque sua chave no arquivo:',
        'chave_invalida': 'A chave do iiDB foi recusada. Confira o arquivo chave.txt.',
        'conectando': 'Conectando ao iiDB...',
        'sem_rede': 'Sem conexão com o iiDB. Confira o Wi-Fi.',
        'plano': 'Conta iiDB: plano {tier}',
        'lendo': 'Lendo as listas de jogos...',
        'jogos': '{n} jogos com capa em {s} sistemas',
        'sistema': '{sis}: {i} de {n}',
        'fim': 'Pronto!',
        'fim_sim': 'Simulação concluída: nada foi trocado.',
        'resumo': 'Trocadas: {trocadas}   Iguais: {iguais}   Sem capa no iiDB: {sem_capa}',
        'resumo2': 'Não encontrados: {nao_achados}   Incertos: {incertos}   Erros: {erros}',
        'relatorio': 'Detalhes em relatorio.txt. Reinicie o EmulationStation para ver as capas novas.',
        'desfeito': 'Capas originais de volta: {n}',
        'cancelar': 'Aperte B para parar',
        'cancelar_qualquer': 'Aperte qualquer botão para parar',
        'cancelado': 'Parado. O que já foi trocado continua trocado.',
        'aguarde_limite': 'Limite de pedidos do iiDB: aguardando {s} s...',
        'botao': 'Aperte qualquer botão para voltar',
        'voltar_msg': 'Aperte B para voltar',
        'confirma': 'Trocar todas as capas? (as originais ficam guardadas)',
        'sim': 'Sim, trocar',
        'nao': 'Não, voltar',
        'rel_erro': 'ERRO',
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
    },
    'en': {
        'titulo': 'CoverSwap',
        'sub': 'Swaps your game covers for the iiDB ones (iisu.network)',
        'trocar': 'Replace all covers',
        'simular': 'Simulate (shows what would change, without replacing)',
        'desfazer': 'Undo (restore the original covers)',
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
        'imagem_n_de': 'Image {i} of {n}',
        'imagem_sem': 'No image on iiDB for this game.',
        'imagem_incerto': 'iiDB is not sure which game this is.',
        'imagem_erro': 'Could not load the images. Check the Wi-Fi.',
        'imagem_aplicada': 'Image applied to {jogo}.',
        'imagem_escolhida_falta': 'the chosen image is no longer on iiDB; using the recommended one',
        'idioma_atual': 'Current language: {idioma}',
        'sair': 'Exit',
        'sem_chave': 'iiDB key not found. Put your key in the file:',
        'chave_invalida': 'The iiDB key was rejected. Check the chave.txt file.',
        'conectando': 'Connecting to iiDB...',
        'sem_rede': 'No connection to iiDB. Check the Wi-Fi.',
        'plano': 'iiDB account: {tier} plan',
        'lendo': 'Reading the game lists...',
        'jogos': '{n} games with covers in {s} systems',
        'sistema': '{sis}: {i} of {n}',
        'fim': 'Done!',
        'fim_sim': 'Simulation finished: nothing was replaced.',
        'resumo': 'Replaced: {trocadas}   Unchanged: {iguais}   No cover on iiDB: {sem_capa}',
        'resumo2': 'Not found: {nao_achados}   Uncertain: {incertos}   Errors: {erros}',
        'relatorio': 'Details in relatorio.txt. Restart EmulationStation to see the new covers.',
        'desfeito': 'Original covers restored: {n}',
        'cancelar': 'Press B to stop',
        'cancelar_qualquer': 'Press any button to stop',
        'cancelado': 'Stopped. Covers already replaced stay replaced.',
        'aguarde_limite': 'iiDB request limit: waiting {s} s...',
        'botao': 'Press any button to go back',
        'voltar_msg': 'Press B to go back',
        'confirma': 'Replace all covers? (the originals are kept safe)',
        'sim': 'Yes, replace',
        'nao': 'No, go back',
        'rel_erro': 'ERROR',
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


def baixar(url):
    """Artwork comes from a public URL: no key is sent there (iiDB's rule)."""
    req = urllib.request.Request(url, headers={'User-Agent': AGENTE})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


# ---------------------------------------------------------------- gamelists
def ler_jogos():
    """[(system, rom folder, game dict)] for every game that has a <thumbnail>."""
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
            capa = (g.findtext('thumbnail') or '').strip()
            if not capa:
                continue
            caminho = os.path.normpath(os.path.join(pasta, capa)) if not os.path.isabs(capa) else capa
            jogos.append((sistema, pasta, {
                'nome': (g.findtext('name') or '').strip(),
                'md5': (g.findtext('md5') or '').strip().lower(),
                'regiao': (g.findtext('region') or '').strip().lower(),
                'capa': caminho,
            }))
    return jogos


def pedido_para(sistema, jogo, candidatos=1):
    p = {'artwork': 'recommended', 'slots': ['boxart'], 'candidates_per_slot': candidatos,
         'preferred_console': sistema, 'preferred_artwork_console': sistema}
    if len(jogo['md5']) == 32:
        p['identity'] = {'kind': 'md5', 'value': jogo['md5']}
    if jogo['nome']:
        p['title'] = jogo['nome'][:500]
    if jogo['regiao']:
        p['preferred_region'] = jogo['regiao'][:64]
    return p


def sistemas_com_jogos():
    """[(system, game count)] for the folders that have a gamelist with
    at least one game with a thumbnail — the systems the app can work on."""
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


def gravar_capa(dados, destino, url, moldura=None):
    """Saves the downloaded image over destino, in destino's format (png/jpg).
    Uses pygame to convert and scale down; without it, only same-format files.
    With moldura (a pygame surface), the platform border is pasted over the
    cover first; without pygame the cover is saved without a frame."""
    ext = os.path.splitext(destino)[1].lower()
    temp = destino + '.novo'
    pg = _pg()
    if pg:
        dica = os.path.splitext(url.split('?')[0])[1] or '.png'
        img = pg.image.load(io.BytesIO(dados), 'capa' + dica)
        w, h = img.get_size()
        if max(w, h) > LADO_MAX:
            f = LADO_MAX / max(w, h)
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


def guardar_original(caminho):
    """Moves the original cover to images/.originais-coverswap/ (only the first time)."""
    pasta = os.path.join(os.path.dirname(caminho), ORIGINAIS)
    copia = os.path.join(pasta, os.path.basename(caminho))
    if os.path.exists(caminho) and not os.path.exists(copia):
        os.makedirs(pasta, exist_ok=True)
        shutil.copy2(caminho, copia)


def desfazer():
    n = 0
    if not os.path.isdir(ROMS):
        return n
    for raiz, pastas, arquivos in os.walk(ROMS):
        if os.path.basename(raiz) != ORIGINAIS:
            continue
        for a in arquivos:
            shutil.copy2(os.path.join(raiz, a), os.path.join(os.path.dirname(raiz), a))
            n += 1
        shutil.rmtree(raiz)
    if os.path.exists(ARQ_CACHE):
        os.remove(ARQ_CACHE)
    return n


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


def processar(api, simular, progresso, parar):
    """progresso(texto, feitos, total); parar() -> True to stop. Returns the counters."""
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
    pendentes = []
    for sistema, pasta, jogo in jogos:
        chave = f"{sistema}/{jogo['md5'] or jogo['nome']}"
        c = cache.get(chave, {})
        if c.get('status') == 'not_found' and agora - c.get('quando', 0) < NAO_ACHADO_DIAS * 86400:
            cont['nao_achados'] += 1
            continue
        pendentes.append((chave, sistema, jogo))
    total = len(pendentes)
    feitos = 0
    superficies, tem_moldura, aplicadas, marcas_moldura = {}, set(), set(), {}
    if molduras_ligadas() and pendentes:
        sistemas = sorted({s for _, s, _ in pendentes})
        superficies, tem_moldura, marcas_moldura = buscar_molduras(api, sistemas, cache, simular, linhas)
        aplicadas = tem_moldura if simular else set(superficies)
        for s in sistemas:
            linhas.append(f"{T['rel_moldura'] if s in aplicadas else T['rel_sem_moldura']}  {s}")
        linhas.append(T['resumo_moldura'].format(com=len(aplicadas),
                                                 sem=len(sistemas) - len(aplicadas)))
    for i in range(0, total, LOTE):
        if parar():
            return cont, linhas, True
        lote = pendentes[i:i + LOTE]
        progresso(T['sistema'].format(sis=lote[0][1], i=feitos + 1, n=total), feitos, total)
        pedidos = []
        for _, s, j in lote:
            chave_pedido = f"{s}/{j['md5'] or j['nome']}"
            n_cand = 6 if cache.get(chave_pedido, {}).get('imagem') else 1
            pedidos.append(pedido_para(s, j, candidatos=n_cand))
        try:
            resultados = api.resolver(pedidos)
        except ErroChave:
            raise
        except Exception as e:  # noqa: BLE001 - network/server: report and go on
            cont['erros'] += len(lote)
            linhas += [f"{T['rel_erro']}  {s}  {j['nome']}: {e}" for _, s, j in lote]
            feitos += len(lote)
            continue
        for (chave, sistema, jogo), res in zip(lote, resultados):
            feitos += 1
            if parar():
                break
            status = (res.get('match') or {}).get('status', res.get('status'))
            if status == 'not_found':
                cont['nao_achados'] += 1
                novo = {'status': 'not_found', 'quando': agora}
                if cache.get(chave, {}).get('imagem'):
                    novo['imagem'] = cache[chave]['imagem']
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
            com_moldura = sistema in aplicadas
            marca_moldura = marcas_moldura.get(sistema) if com_moldura else None
            if cache.get(chave, {}).get('arte') == marca and os.path.exists(jogo['capa']) \
                    and cache.get(chave, {}).get('moldura') == marca_moldura:
                cont['iguais'] += 1
                continue
            if simular:
                cont['trocadas'] += 1
                linhas.append(f"{T['rel_trocaria']}  {sistema}  {jogo['nome']}  <- {arte['url']}"
                             f"{T['com_moldura'] if com_moldura else ''}")
                continue
            try:
                dados = baixar(arte['url'])
                guardar_original(jogo['capa'])
                gravar_capa(dados, jogo['capa'], arte['url'], superficies.get(sistema))
                cont['trocadas'] += 1
                novo = {'status': 'matched', 'arte': marca, 'moldura': marca_moldura}
                if cache.get(chave, {}).get('imagem'):
                    novo['imagem'] = cache[chave]['imagem']
                cache[chave] = novo
                linhas.append(f"{T['rel_trocada']}  {sistema}  {jogo['nome']}"
                             f"{T['com_moldura'] if com_moldura else ''}")
            except Exception as e:  # noqa: BLE001
                cont['erros'] += 1
                linhas.append(f"{T['rel_erro']}  {sistema}  {jogo['nome']}: {e}")
        if not simular:
            gravar_cache(cache)
        progresso(T['sistema'].format(sis=lote[-1][1], i=feitos, n=total), feitos, total)
        time.sleep(PAUSA)
    return cont, linhas, False


def escrever_relatorio(cont, linhas, simular):
    with open(ARQ_RELATORIO, 'w', encoding='utf-8') as f:
        f.write(f"CoverSwap {VERSAO} - {time.strftime('%Y-%m-%d %H:%M')}"
                f"{T['simulacao'] if simular else ''}\n")
        f.write(T['resumo'].format(**cont) + '\n' + T['resumo2'].format(**cont) + '\n\n')
        f.write('\n'.join(sorted(linhas)) + '\n')
        f.write('\n' + T['relatorio_rodape'] + '\n')


def ler_chave():
    try:
        with open(ARQ_CHAVE, encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


# ---------------------------------------------------------------- text mode (SSH)
def modo_texto(args):
    if '--desfazer' in args:
        print(T['desfeito'].format(n=desfazer()))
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
        cont, linhas, _ = processar(api, simular, lambda t, a, b: print(f'\r{t}   ', end='', flush=True),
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
        self.f_titulo = pg.font.Font(None, int(self.h * 0.09))
        self.f = pg.font.Font(None, int(self.h * 0.055))
        self.f_peq = pg.font.Font(None, int(self.h * 0.042))
        self.eixo_livre = True
        self.eixo_livre_h = True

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

    def texto(self, t, y, fonte=None, cor=(235, 235, 235), centro=True):
        s = (fonte or self.f).render(t, True, cor)
        x = (self.w - s.get_width()) // 2 if centro else int(self.w * 0.08)
        self.tela.blit(s, (x, y))
        return y + s.get_height() + int(self.h * 0.015)

    def fundo(self, subtitulo=True):
        self.tela.fill((20, 20, 20))
        self.pg.draw.rect(self.tela, (29, 79, 160), (0, 0, self.w, int(self.h * 0.012)))
        y = self.texto(T['titulo'], int(self.h * 0.06), self.f_titulo)
        if subtitulo:
            y = self.texto(T['sub'], y, self.f_peq, (160, 160, 160))
        return y + int(self.h * 0.04)

    def _corta(self, t):
        """Cuts a long option to the screen width, with '...' at the end."""
        limite = int(self.w * 0.92)
        if self.f.size(t)[0] <= limite:
            return t
        while t and self.f.size(t + '...')[0] > limite:
            t = t[:-1]
        return t + '...'

    def _seta(self, x, y, cima=True):
        """Small scroll arrow (no text needed) at the top/bottom edge."""
        a = int(self.h * 0.015)
        if cima:
            pontos = [(x - a, y + a), (x + a, y + a), (x, y)]
        else:
            pontos = [(x - a, y), (x + a, y), (x, y + a)]
        self.pg.draw.polygon(self.tela, (160, 160, 160), pontos)

    def menu(self, opcoes, linhas_extra=()):
        """Up/down moves, A selects, B/Esc picks the last option. Long
        lists scroll: only the rows that fit on screen are drawn, with
        arrows at the top/bottom when there is more to see, and long
        names are cut to fit the screen width."""
        sel = 0
        inicio = 0
        relogio = self.pg.time.Clock()
        while True:
            y0 = self.fundo()
            for t in linhas_extra:
                y0 = self.texto(t, y0, self.f_peq, (200, 200, 120))
            y0 += int(self.h * 0.02)
            passo = self.f.get_height() + int(self.h * 0.015) + int(self.h * 0.01)
            max_vis = max(1, (self.h - y0 - int(self.h * 0.05)) // passo)
            if sel < inicio:
                inicio = sel
            elif sel >= inicio + max_vis:
                inicio = sel - max_vis + 1
            for k, i in enumerate(range(inicio, min(len(opcoes), inicio + max_vis))):
                t = self._corta(opcoes[i])
                y = y0 + k * passo
                if i == sel:
                    s = self.f.render(t, True, (255, 255, 255))
                    caixa = self.pg.Rect(0, 0, s.get_width() + 40, s.get_height() + 16)
                    caixa.center = (self.w // 2, y + s.get_height() // 2)
                    self.pg.draw.rect(self.tela, (29, 79, 160), caixa, border_radius=12)
                self.texto(t, y, cor=(255, 255, 255) if i == sel else (150, 150, 150))
            if inicio > 0:
                self._seta(self.w // 2, int(self.h * 0.02), cima=True)
            if inicio + max_vis < len(opcoes):
                self._seta(self.w // 2, self.h - int(self.h * 0.03), cima=False)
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

    def lista_marcacao(self, opcoes, marcadas, linhas_extra=()):
        """Checklist: up/down moves, A toggles the [x], B goes back.
        Returns the set of selected indices. Long lists scroll, like
        menu(): only the rows that fit on screen are drawn, with
        arrows at the top/bottom when there is more to see."""
        if not opcoes:
            return set()
        sel = 0
        inicio = 0
        marcadas = set(marcadas)
        relogio = self.pg.time.Clock()
        while True:
            y0 = self.fundo()
            for t in linhas_extra:
                y0 = self.texto(t, y0, self.f_peq, (200, 200, 120))
            y0 += int(self.h * 0.02)
            passo = self.f.get_height() + int(self.h * 0.015) + int(self.h * 0.01)
            max_vis = max(1, (self.h - y0 - int(self.h * 0.05)) // passo)
            if sel < inicio:
                inicio = sel
            elif sel >= inicio + max_vis:
                inicio = sel - max_vis + 1
            for k, i in enumerate(range(inicio, min(len(opcoes), inicio + max_vis))):
                texto = self._corta(('[x] ' if i in marcadas else '[ ] ') + opcoes[i])
                y = y0 + k * passo
                if i == sel:
                    s = self.f.render(texto, True, (255, 255, 255))
                    caixa = self.pg.Rect(0, 0, s.get_width() + 40, s.get_height() + 16)
                    caixa.center = (self.w // 2, y + s.get_height() // 2)
                    self.pg.draw.rect(self.tela, (29, 79, 160), caixa, border_radius=12)
                self.texto(texto, y, cor=(255, 255, 255) if i == sel else (150, 150, 150))
            if inicio > 0:
                self._seta(self.w // 2, int(self.h * 0.02), cima=True)
            if inicio + max_vis < len(opcoes):
                self._seta(self.w // 2, self.h - int(self.h * 0.03), cima=False)
            self.pg.display.flip()
            for ev in self.eventos():
                if ev == 'cima':
                    sel = (sel - 1) % len(opcoes)
                elif ev == 'baixo':
                    sel = (sel + 1) % len(opcoes)
                elif ev == 'ok':
                    if sel in marcadas:
                        marcadas.discard(sel)
                    else:
                        marcadas.add(sel)
                elif ev in ('voltar', 'sair'):
                    return marcadas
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
            y = self.fundo()
            w, h = sup.get_size()
            maxw, maxh = int(self.w * 0.85), int(self.h * 0.5)
            f = min(maxw / w, maxh / h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                sup = pg.transform.smoothscale(sup, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                sup = pg.transform.scale(sup, novo)
            x = (self.w - novo[0]) // 2
            pg.draw.rect(self.tela, (200, 200, 200), (x, y, novo[0], novo[1]))
            self.tela.blit(sup, (x, y))
            legenda = T['moldura_n_de'].format(i=idx + 1, n=len(candidatos))
            if idx == atual:
                legenda += ' ' + T['moldura_atual']
            y = self.texto(legenda, y + novo[1] + int(self.h * 0.02))
            self.texto(T['moldura_ajuda'], y, self.f_peq, (160, 160, 160))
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
        confirms, B cancels. candidatos is [(artwork dict, surface)].
        Returns the chosen artwork dict, or None. The gallery starts
        on the current image (the saved pick, or the one applied)."""
        pg = self.pg
        atual = 0
        if atual_marca is not None:
            for i, (arte, _) in enumerate(candidatos):
                if f"{arte.get('id')}:{arte.get('revision')}" == str(atual_marca):
                    atual = i
                    break
        idx = atual
        relogio = pg.time.Clock()
        while True:
            arte, sup = candidatos[idx]
            y = self.fundo()
            w, h = sup.get_size()
            maxw, maxh = int(self.w * 0.85), int(self.h * 0.5)
            f = min(maxw / w, maxh / h)
            novo = (max(1, round(w * f)), max(1, round(h * f)))
            try:
                sup = pg.transform.smoothscale(sup, novo)
            except ValueError:          # 8-bit images: smoothscale needs 24/32 bits
                sup = pg.transform.scale(sup, novo)
            x = (self.w - novo[0]) // 2
            self.tela.blit(sup, (x, y))
            legenda = T['imagem_n_de'].format(i=idx + 1, n=len(candidatos))
            if idx == atual:
                legenda += ' ' + T['moldura_atual']
            y = self.texto(legenda, y + novo[1] + int(self.h * 0.02))
            self.texto(T['moldura_ajuda'], y, self.f_peq, (160, 160, 160))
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
                y = self.texto(t, y, self.f_peq if len(t) > 60 else self.f)
            if self.tem_botao_voltar():
                self.texto(T['voltar_msg'], int(self.h * 0.88), self.f_peq, (130, 130, 130))
                avancar = ('voltar', 'sair')
            else:
                self.texto(T['botao'], int(self.h * 0.88), self.f_peq, (130, 130, 130))
                avancar = ('ok', 'voltar', 'sair')
            self.pg.display.flip()
            if any(ev in avancar for ev in self.eventos()):
                return
            self.pg.time.wait(30)

    def progresso(self, titulo, feitos, total, aviso=''):
        y = self.fundo(False)
        y = self.texto(titulo, y)
        x0, larg, alt = int(self.w * 0.15), int(self.w * 0.7), int(self.h * 0.03)
        self.pg.draw.rect(self.tela, (60, 60, 60), (x0, y + 20, larg, alt), border_radius=alt // 2)
        if total:
            self.pg.draw.rect(self.tela, (29, 79, 160),
                              (x0, y + 20, max(alt, larg * feitos // total), alt), border_radius=alt // 2)
        if aviso:
            self.texto(aviso, y + 40 + alt, self.f_peq, (220, 180, 90))
        self.texto(T['cancelar'] if self.tem_botao_voltar() else T['cancelar_qualquer'],
                   int(self.h * 0.88), self.f_peq, (130, 130, 130))
        self.pg.display.flip()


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
    """Settings screen: language, back button and frames, saved in config.json."""
    while True:
        nome_idioma = dict(IDIOMAS).get(IDIOMA_ATUAL, IDIOMA_ATUAL)
        estado_moldura = T['ligado'] if molduras_ligadas() else T['desligado']
        escolha = tela.menu([T['idioma'], T['botao_voltar'], T['molduras'], T['voltar']],
                            [T['idioma_atual'].format(idioma=nome_idioma),
                             T['voltar_atual'].format(botao=descricao_voltar(tela)),
                             T['molduras_atual'].format(estado=estado_moldura)])
        if escolha == 3:
            return
        if escolha == 0:
            opcoes = [(nome + (' ✓' if codigo == IDIOMA_ATUAL else ''))
                      for codigo, nome in IDIOMAS]
            opcoes.append(T['voltar'])
            sel = tela.menu(opcoes)
            if sel < len(IDIOMAS):
                CONFIG['idioma'] = IDIOMAS[sel][0]
                gravar_config(CONFIG)
                definir_idioma(IDIOMAS[sel][0])
            continue
        if escolha == 2:
            CONFIG['molduras'] = not molduras_ligadas()
            gravar_config(CONFIG)
            continue
        capturado = tela.capturar_voltar()
        if capturado is not None:
            CONFIG['voltar'] = capturado
            gravar_config(CONFIG)
            tela.aplicar_voltar()


def escolher_sistemas(tela):
    """Checklist of the systems with games: A toggles, B goes back saving.
    Saved in config.json; nothing saved means all systems are processed."""
    sistemas = sistemas_com_jogos()
    if not sistemas:
        tela.mensagem([T['sem_sistemas']])
        return
    nomes = [s for s, _ in sistemas]
    opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
    if 'sistemas' in CONFIG:
        salvos = CONFIG.get('sistemas')
        marcadas = {i for i, s in enumerate(nomes)
                    if isinstance(salvos, list) and s in salvos}
    else:
        marcadas = set(range(len(nomes)))
    escolhidas = tela.lista_marcacao(
        opcoes, marcadas,
        [T['sistemas_titulo'].format(n=len(nomes)), T['sistemas_ajuda']])
    CONFIG['sistemas'] = [nomes[i] for i in sorted(escolhidas)]
    gravar_config(CONFIG)


def escolher_moldura(tela):
    """Frame picker: pick a system, then one of its iiDB frames (A
    confirms, B cancels without changing anything). One frame per
    system, saved in config.json; without a pick, the recommended
    frame is used. Run "Trocar todas as capas" afterwards to apply it."""
    while True:
        sistemas = sistemas_com_jogos()
        if not sistemas:
            tela.mensagem([T['sem_sistemas']])
            return
        nomes = [s for s, _ in sistemas]
        opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
        opcoes.append(T['voltar'])
        sel = tela.menu(opcoes, [T['moldura_sistema']])
        if sel == len(opcoes) - 1:
            return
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
    iiDB covers (A confirms, B cancels without changing anything).
    The pick is applied at once (frame on top when frames are on) and
    saved in cache.json, by game; batch runs use the pick, and fall
    back to the recommended cover if it is gone."""
    while True:
        sistemas = sistemas_com_jogos()
        if not sistemas:
            tela.mensagem([T['sem_sistemas']])
            return
        nomes = [s for s, _ in sistemas]
        opcoes = [f"{s} ({n} {T['jogos_n']})" for s, n in sistemas]
        opcoes.append(T['voltar'])
        sel = tela.menu(opcoes, [T['moldura_sistema']])
        if sel == len(opcoes) - 1:
            return
        sistema = nomes[sel]
        jogos = [j for s, _, j in ler_jogos() if s == sistema]
        jogos.sort(key=lambda j: (j['nome'] or j['md5'] or '').lower())
        while True:
            cache = ler_cache()
            opcoes_j = []
            for j in jogos:
                chave_j = f"{sistema}/{j['md5'] or j['nome']}"
                nome = j['nome'] or j['md5'] or '?'
                if cache.get(chave_j, {}).get('imagem'):
                    nome += ' ✓'
                opcoes_j.append(nome)
            opcoes_j.append(T['voltar'])
            extra = f"{T['imagem_jogo']} ({len(jogos)} {T['jogos_n']})"
            selj = tela.menu(opcoes_j, [extra])
            if selj == len(opcoes_j) - 1:
                break
            jogo = jogos[selj]
            chave_j = f"{sistema}/{jogo['md5'] or jogo['nome']}"
            chave = ler_chave()
            if not chave:
                tela.mensagem([T['sem_chave'], ARQ_CHAVE])
                continue
            api = Api(chave, avisar=lambda msg: None)
            tela.progresso(T['carregando'], 0, 0)
            try:
                resultados = api.resolver([pedido_para(sistema, jogo, candidatos=6)])
                res = resultados[0]
            except ErroChave:
                tela.mensagem([T['chave_invalida']])
                continue
            except urllib.error.URLError:
                tela.mensagem([T['sem_rede']])
                continue
            except Exception as e:  # noqa: BLE001 - show it and go back to the list
                tela.mensagem([f"{T['rel_erro']}  {e}"])
                continue
            status = (res.get('match') or {}).get('status', res.get('status'))
            if status == 'not_found':
                tela.mensagem([T['imagem_sem']])
                continue
            if status == 'needs_choice':
                tela.mensagem([T['imagem_incerto']])
                continue
            if status != 'matched':
                tela.mensagem([f"{T['rel_erro']}  {json.dumps(res)[:200]}"])
                continue
            capas = (res.get('artwork') or {}).get('boxart') or []
            if not capas:
                tela.mensagem([T['imagem_sem']])
                continue
            candidatos = []
            for arte in capas:
                try:
                    dados = baixar(arte['url'])
                    sup = tela.pg.image.load(io.BytesIO(dados), 'capa.png')
                    candidatos.append((arte, sup))
                except Exception:  # noqa: BLE001 - this candidate is skipped
                    continue
            if not candidatos:
                tela.mensagem([T['imagem_erro']])
                continue
            atual = (cache.get(chave_j, {}).get('imagem')
                     or cache.get(chave_j, {}).get('arte'))
            escolhida = tela.galeria_imagem(candidatos, atual)
            if escolhida is None:
                continue
            marca = f"{escolhida['id']}:{escolhida.get('revision')}"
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
            try:
                guardar_original(jogo['capa'])
                gravar_capa(dados, jogo['capa'], escolhida['url'], superficies.get(sistema))
            except Exception as e:  # noqa: BLE001
                tela.mensagem([f"{T['rel_erro']}  {e}"])
                continue
            marca_moldura = marcas.get(sistema) if superficies.get(sistema) is not None else None
            cache2[chave_j] = {'status': 'matched', 'arte': marca,
                               'moldura': marca_moldura, 'imagem': marca}
            gravar_cache(cache2)
            tela.mensagem([T['imagem_aplicada'].format(jogo=jogo['nome'] or jogo['md5'])])


def modo_tela(pg):
    tela = Tela(pg)
    estado = {'parar': False, 'aviso': ''}

    def parar():
        if any(ev in ('voltar', 'sair') for ev in tela.eventos()):
            estado['parar'] = True
        return estado['parar']

    while True:
        escolha = tela.menu([T['trocar'], T['simular'], T['desfazer'], T['escolher_sistemas'],
                             T['escolher_moldura'], T['escolher_imagem'], T['config'], T['sair']])
        if escolha == 7:
            break
        if escolha == 6:
            configuracoes(tela)
            continue
        if escolha == 5:
            escolher_imagem(tela)
            continue
        if escolha == 4:
            escolher_moldura(tela)
            continue
        if escolha == 3:
            escolher_sistemas(tela)
            continue
        if escolha == 2:
            tela.mensagem([T['desfeito'].format(n=desfazer())])
            continue
        simular = escolha == 1
        if not simular and tela.menu([T['sim'], T['nao']], [T['confirma']]) != 0:
            continue
        chave = ler_chave()
        if not chave:
            tela.mensagem([T['sem_chave'], ARQ_CHAVE])
            continue

        def avisar(msg):
            estado['aviso'] = msg

        api = Api(chave, avisar=avisar)
        tela.progresso(T['conectando'], 0, 0)
        estado['parar'] = False
        try:
            info = api.acesso()
            plano = T['plano'].format(tier=(info.get('tier') or {}).get('name', '?'))
            tela.progresso(T['lendo'], 0, 0, plano)
            cont, linhas, parado = processar(
                api, simular, lambda t, a, b: tela.progresso(t, a, b, estado['aviso'] or plano), parar)
        except ErroChave:
            tela.mensagem([T['chave_invalida']])
            continue
        except urllib.error.URLError:
            tela.mensagem([T['sem_rede']])
            continue
        if not tela.tem_botao_voltar():
            linhas.append(T['aviso_sem_botao'])
        escrever_relatorio(cont, linhas, simular)
        topo = T['cancelado'] if parado else (T['fim_sim'] if simular else T['fim'])
        tela.mensagem([topo, T['resumo'].format(**cont), T['resumo2'].format(**cont), T['relatorio']])
    pg.quit()


if __name__ == '__main__':
    argumentos = sys.argv[1:]
    pygame_ok = _pg()
    if '--texto' in argumentos or not pygame_ok:
        modo_texto(argumentos)
    else:
        modo_tela(pygame_ok)

