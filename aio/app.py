"""FastAPI app. Run: uvicorn --factory aio.app:app_from_env"""
import hashlib
import json
import os
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from utils import other_formats, tidal_videos

from . import i18n, messages, naming, settingsfile, update, watch
from .accounts import Accounts
from .apple import ALL_SERVICES, Apple
from .jobs import FORMATS, MAX_PARALLEL, QUALITIES, JobQueue, extract_links
from .qobuz_login import QobuzLoginError
from .security import LocalOnly

HERE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=HERE / 'templates')


def asset(name: str) -> str:
    """The address changes with the file: after an update the browser never runs the copy it kept."""
    return f'/static/{name}?v={hashlib.sha256((HERE / "static" / name).read_bytes()).hexdigest()[:12]}'


templates.env.globals['asset'] = asset


class SettingsIn(BaseModel):
    quality: str = 'best'
    format: str | None = None
    formats_folder: str | None = None       # '': in the library
    skip_owned: bool | None = None
    disabled_services: list[str] = []
    download_videos: bool = False
    parallel: int | None = Field(None, ge=1, le=MAX_PARALLEL)     # None: leave as it is


class VideosIn(BaseModel):
    folder: str = ''
    folders: str
    names: str


class NamingIn(BaseModel):
    folders: str = ''
    names: str = ''


ZONE = re.compile(r'[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}')      # e.g. America/Argentina/Salta


class ZoneIn(BaseModel):
    name: str


class WatchIn(BaseModel):
    url: str = ''
    name: str = ''
    paused: bool = False
    on: bool = False


class JobIn(BaseModel):
    url: str
    quality: str = 'best'
    first: bool = False             # ahead of everything that is waiting
    format: str | None = None       # None: the one chosen in Settings
    any_quality: bool = False


def _job_out(job, request):
    lang = i18n.pick_lang(request.query_params.get('lang'), request.headers.get('accept-language'))
    return {'id': job.id, 'url': job.url, 'quality': job.quality, 'state': job.state,
            'format': job.fmt, 'any_quality': job.any_quality,
            'progress': messages.progress(job.progress, lang), 'summary': messages.summary(job.summary, lang)}


def create_app(data_dir: Path, music_dir: Path, abq_cmd: list[str], orpheus_cmd: list[str] = ('orpheus',),
               videos_dir: Path | None = None,
               lyrics_dir: Path | None = None, check_cmd: list[str] | None = None, **queue_kwargs) -> FastAPI:
    data_dir, music_dir = Path(data_dir), Path(music_dir)
    config_dir = data_dir / 'config'
    videos_root = Path(videos_dir or music_dir)   # where the videos folder lives

    @asynccontextmanager
    async def lifespan(app):
        queue_kwargs.setdefault('services', lambda: app.state.apple.services())
        queue_kwargs.setdefault('videos_cmd', list(orpheus_cmd))
        queue_kwargs.setdefault('timezone', time_zone)
        queue_kwargs.setdefault('parallel', lambda: abq_settings().get('parallel_downloads', 1))
        app.state.queue = JobQueue(abq_cmd, music_dir=music_dir, log_dir=config_dir / 'logs',
                                   stage_dir=config_dir / 'staging', config_dir=config_dir,
                                   **queue_kwargs)
        here = Path(__file__).resolve().parents[1]
        app.state.watcher = watch.Watcher(
            watch.Store(config_dir / 'watch.db'), check_cmd or [sys.executable, '-u', str(here / 'watch_check.py')],
            app.state.queue, lambda: abq_settings().get('default_quality', 'best'),
            default_format,
            env=lambda: dict(os.environ, PYTHONIOENCODING='utf-8', **({'TZ': time_zone()} if time_zone() else {})),
            log=config_dir / 'logs' / 'watch.log')
        yield
        app.state.watcher.close()
        app.state.queue.close()

    app = FastAPI(title='elvigilante-aio', docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)
    app.state.data_dir, app.state.music_dir = data_dir, music_dir
    app.state.accounts = Accounts(data_dir, list(orpheus_cmd))
    app.state.apple = Apple(data_dir)
    app.add_middleware(LocalOnly)
    app.mount('/static', StaticFiles(directory=HERE / 'static'), name='static')
    settings_path = config_dir / 'settings.json'

    def settings_of(section: str) -> dict:
        try:
            return (settingsfile.read(settings_path).get('global') or {}).get(section) or {}
        except (OSError, ValueError):
            return {}

    def place_videos():
        """The videos folder follows the mounts: into its own one when there is one, back out when not."""
        saved = settings_of('general').get('video_download_path') or ''
        if videos_dir:
            wanted = saved if saved and Path(saved).is_relative_to(videos_root) else str(videos_root)
        else:
            wanted = '' if saved and Path(saved).is_relative_to('/videos') else saved
        if wanted != saved:
            settingsfile.update(settings_path, lambda s: s.setdefault('global', {}).setdefault('general', {})
                                .update(video_download_path=wanted))

    def place_lyrics():
        """Lyrics are saved only when they have their own folder."""
        saved = settings_of('artist_best_quality').get('lyrics_folder') or ''
        # Without its mount, only a folder that really is there is kept (and never the unused mount).
        keep = saved and Path(saved) != Path('/lyrics') and Path(saved).is_dir()
        wanted = str(lyrics_dir) if lyrics_dir else saved if keep else ''
        if wanted != saved:
            settingsfile.update(settings_path, lambda s: s.setdefault('global', {})
                                .setdefault('artist_best_quality', {}).update(lyrics_folder=wanted))

    if settings_path.exists():
        try:
            place_videos()
            place_lyrics()
        except (OSError, ValueError):
            pass                      # unreadable settings: the page must still open

    def abq_settings() -> dict:
        return settings_of('artist_best_quality')

    def render(request: Request, page: str, **extra):
        lang = i18n.pick_lang(request.query_params.get('lang'), request.headers.get('accept-language'))
        texts = i18n.TEXT[lang]
        cfg = abq_settings()
        ctx = {'lang': lang, 'other_lang': 'en' if lang == 'es' else 'es', 'page': page,
               't': texts.__getitem__, 'version': os.environ.get('AIO_VERSION', 'dev'),
               'texts_json': json.dumps(texts, ensure_ascii=False).replace('</', '<\\/'),
               'quality': cfg.get('default_quality', 'best'), 'format': default_format(),
               'parallel': cfg.get('parallel_downloads', 1), 'max_parallel': MAX_PARALLEL,
               'disabled': cfg.get('disabled_services') or [],
               'download_videos': bool(settings_of('artist_downloading').get('download_videos')), **extra}
        return templates.TemplateResponse(request, page + '.html', ctx)

    @app.get('/', response_class=HTMLResponse)
    def home(request: Request):
        # Qobuz sends the browser back here with a one-time code; the redirect takes it out of the address.
        code = request.query_params.get('code_autorisation') or request.query_params.get('code')
        if code:
            return RedirectResponse(f'/cuentas?qobuz={app.state.accounts.qobuz_finish(code) or "ok"}', 303)
        st = app.state.accounts.status()
        any_account = any(st[s] == 'ok' for s in ('tidal', 'qobuz', 'deezer')) or \
            app.state.apple.status() == 'logged_in'
        return render(request, 'inicio', any_account=any_account)

    @app.get('/cuentas', response_class=HTMLResponse)
    def accounts_page(request: Request):
        result = request.query_params.get('qobuz', '')
        reason = result if result in ('qobuz_expired', 'qobuz_refused', 'qobuz_no_subscription') else ''
        return render(request, 'cuentas', qobuz_ok=result == 'ok', qobuz_reason=reason)

    @app.get('/apple', response_class=HTMLResponse)
    def apple_page(request: Request):
        return render(request, 'apple')

    @app.get('/ajustes', response_class=HTMLResponse)
    def settings_page(request: Request):
        folders, names = naming.split(settings_of('formatting').get(naming.SETTING))
        v_folders, v_names = naming.video_split(settings_of('formatting').get(naming.VIDEO_SETTING))
        chosen = settings_of('general').get('video_download_path') or ''
        inside = Path(chosen).relative_to(videos_root).as_posix() if chosen and Path(chosen).is_relative_to(videos_root) else ''
        inside = '' if inside == '.' else inside
        return render(request, 'ajustes', naming=naming, video_folder=inside, apart=other_formats.FOLDER,
                      formats_folder=abq_settings().get('other_formats_folder') or '',
                      skip_owned=abq_settings().get('other_formats_skip_owned', False), own_videos=bool(videos_dir), video_groups=[
            ('folders', tidal_videos.FOLDERS, v_folders, naming.VIDEO_FOLDER_PIECES),
            ('names', tidal_videos.NAMES, v_names, tidal_videos.PIECES)], groups=[
            ('folders', naming.FOLDERS, folders, naming.FOLDER_PIECES), ('names', naming.NAMES, names, naming.NAME_PIECES)])

    @app.get('/vigilados', response_class=HTMLResponse)
    def watched_page(request: Request):
        return render(request, 'vigilados')

    @app.get('/api/watch')
    def watched(kind: str = 'playlist', search: str = '', offset: int = 0):
        w = app.state.watcher
        return {**w.store.page(kind, search, offset), 'daily': w.store.get('daily') == '1',
                'running': w.running, 'done': w.done_now, 'total': w.total, 'error': w.store.get('last_error')}

    @app.post('/api/watch')
    def watch_add(body: WatchIn):
        urls, bad = [], 0
        for link in extract_links(body.url):        # one link, or a whole pasted list
            try:
                urls.append(app.state.watcher.store.add(link, body.name))
            except ValueError:
                bad += 1
        if not urls:
            raise HTTPException(400, 'not a playlist or artist link')
        app.state.watcher.start(urls)               # the first look only takes note of what is there
        return {'urls': urls, 'bad': bad}

    @app.post('/api/watch/artists')
    def watch_artists(body: WatchIn):
        try:
            return {'artists': app.state.watcher.artists_of(body.url)}
        except ValueError as e:
            raise HTTPException(400, str(e))
        except RuntimeError as e:
            raise HTTPException(502, str(e)[:300])

    @app.get('/api/watch/export')
    def watch_export(kind: str = 'artist'):
        kind = 'playlist' if kind == 'playlist' else 'artist'
        text = ''.join(url + '\n' for url in app.state.watcher.store.links(kind))
        return PlainTextResponse(text, headers={'Content-Disposition': f'attachment; filename="{kind}s.txt"'})

    @app.post('/api/watch/remove')
    def watch_remove(body: WatchIn):
        app.state.watcher.store.remove(body.url)
        return {'ok': True}

    @app.post('/api/watch/pause')
    def watch_pause(body: WatchIn):
        app.state.watcher.store.pause(body.url, body.paused)
        return {'ok': True}

    @app.post('/api/watch/daily')
    def watch_daily(body: WatchIn):
        app.state.watcher.store.set('daily', '1' if body.on else '')
        if body.on:
            app.state.watcher.daily()
        return {'ok': True}

    @app.post('/api/watch/check')
    def watch_now():
        return {'started': app.state.watcher.start()}

    @app.get('/api/settings')
    def get_settings():
        cfg = abq_settings()
        return {'quality': cfg.get('default_quality', 'best'), 'format': default_format(),
                'disabled_services': cfg.get('disabled_services') or []}

    @app.post('/api/settings')
    def save_settings(body: SettingsIn):
        if body.quality not in QUALITIES:
            raise HTTPException(400, 'unknown quality')
        if body.format is not None and body.format not in FORMATS:
            raise HTTPException(400, 'unknown format')
        try:
            inside = None if body.formats_folder is None else naming.video_folder(body.formats_folder)
        except ValueError as e:
            raise HTTPException(400, str(e))
        off = [s for s in ALL_SERVICES if s in body.disabled_services]
        if len(off) == len(ALL_SERVICES):
            raise HTTPException(400, 'at least one service must stay on')

        def change(s):
            cfg = s.setdefault('global', {}).setdefault('artist_best_quality', {})
            cfg['default_quality'], cfg['disabled_services'] = body.quality, off
            if inside is not None:
                cfg['other_formats_folder'] = inside
            if body.skip_owned is not None:
                cfg['other_formats_skip_owned'] = body.skip_owned
            if body.parallel is not None:
                cfg['parallel_downloads'] = body.parallel
            s['global'].setdefault('artist_downloading', {})['download_videos'] = body.download_videos
        settingsfile.update(settings_path, change)
        if body.format is not None:
            write_small(format_file, body.format)
        return {'ok': True}

    @app.post('/api/naming')
    def save_naming(body: NamingIn):
        try:
            template = naming.join(body.folders, body.names)
        except ValueError as e:
            raise HTTPException(400, str(e))
        settingsfile.update(settings_path, lambda s: s.setdefault('global', {}).setdefault('formatting', {})
                            .update({naming.SETTING: template}))
        return {'ok': True}

    @app.post('/api/videos')
    def save_videos(body: VideosIn):
        try:
            inside = naming.video_folder(body.folder)
            template = naming.video_join(body.folders, body.names)
        except ValueError as e:
            raise HTTPException(400, str(e))

        def change(s):
            g = s.setdefault('global', {})
            g.setdefault('general', {})['video_download_path'] = (
                str(videos_root / inside) if inside else str(videos_root) if videos_dir else '')
            g.setdefault('formatting', {})[naming.VIDEO_SETTING] = template
        settingsfile.update(settings_path, change)
        return {'ok': True}

    checker = update.Checker(os.environ.get('AIO_VERSION', 'dev'))

    @app.get('/api/update')
    def newer_version():
        return {'version': checker.newer()}

    def write_small(path: Path, text: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix('.tmp')                   # never leave half of it behind
        part.write_text(text, encoding='utf-8')
        part.replace(path)

    # Apart from settings.json: the downloader rewrites that one and drops what it does not know.
    format_file = config_dir / 'format.txt'

    def default_format() -> str:
        try:
            chosen = format_file.read_text(encoding='utf-8').strip()
        except OSError:
            return 'flac'
        return chosen if chosen in FORMATS else 'flac'

    zone_file = config_dir / 'timezone.txt'

    def time_zone() -> str:
        try:
            return zone_file.read_text(encoding='utf-8').strip()
        except OSError:
            return ''

    @app.post('/api/timezone')
    def save_time_zone(body: ZoneIn):          # sent by the page: the container itself runs on UTC
        if not ZONE.fullmatch(body.name):
            raise HTTPException(400, 'unknown time zone')
        if body.name != time_zone():
            write_small(zone_file, body.name)
        return {'ok': True}

    @app.get('/health')
    def health():
        return {'ok': True}

    @app.post('/api/jobs')
    def submit(body: JobIn):
        try:
            links = extract_links(body.url)          # one link, or a whole list
            if not links:
                raise ValueError('not an http(s) link')
            before = {j.id for j in app.state.queue.list()}
            ids = app.state.queue.submit_many(links, body.quality, first=body.first, fmt=body.format or default_format(),
                                              any_quality=body.any_quality)
            return {'id': ids[0], 'ids': ids, 'repeated': sum(i in before for i in ids)}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post('/api/jobs/cancel-all')
    def cancel_all():
        app.state.queue.cancel_all()
        return {'ok': True}

    @app.post('/api/jobs/clear-done')
    def clear_done():
        return {'removed': app.state.queue.clear_done()}

    @app.post('/api/jobs/{job_id}/remove')
    def remove(job_id: str):
        if not app.state.queue.remove(job_id):
            raise HTTPException(409, 'not finished')
        return {'ok': True}

    @app.post('/api/jobs/retry-failed')
    def retry_failed():
        return {'retried': app.state.queue.retry_failed()}

    @app.get('/api/jobs')
    def jobs(request: Request):
        q = app.state.queue
        return {'preparing': q.preparing, 'jobs': [_job_out(j, request) for j in q.list()]}

    @app.get('/api/jobs/{job_id}')
    def job(job_id: str, request: Request):
        j = app.state.queue.get(job_id)
        if j is None:
            raise HTTPException(404, 'no such job')
        return _job_out(j, request)

    @app.post('/api/jobs/{job_id}/first')
    def move_first(job_id: str):
        if not app.state.queue.first(job_id):
            raise HTTPException(409, 'not waiting')
        return {'ok': True}

    @app.post('/api/jobs/{job_id}/cancel')
    def cancel(job_id: str):
        if not app.state.queue.cancel(job_id):
            raise HTTPException(409, 'nothing to cancel')
        return {'ok': True}

    @app.get('/api/accounts')
    def accounts_status():
        return app.state.accounts.status()

    @app.post('/api/accounts/tidal/start')
    def tidal_start():
        try:
            return app.state.accounts.tidal_start()
        except RuntimeError as e:
            raise HTTPException(502, str(e))

    @app.get('/api/accounts/tidal/poll')
    def tidal_poll():
        return {'state': app.state.accounts.tidal_poll()}

    @app.post('/api/accounts/qobuz/start')
    def qobuz_start(request: Request):
        try:
            page = (f'{request.url.scheme}://{request.url.netloc}' if os.environ.get('AIO_PASSWORD')
                    else f'http://localhost:{request.url.port or 80}')
            return {'url': app.state.accounts.qobuz_start(page)}
        except QobuzLoginError as e:
            raise HTTPException(502, str(e))

    @app.post('/api/accounts/{service}')
    def save_account(service: str, body: dict):
        a = app.state.accounts
        if service not in ('deezer', 'spotify'):
            raise HTTPException(404, 'unknown service')
        fields = {'deezer': ('email', 'password', 'arl'),
                  'spotify': ('username', 'client_id', 'client_secret')}[service]
        values = {k: str(body.get(k) or '') for k in fields}
        getattr(a, f'save_{service}')(**values)
        ok, message = a.check(service)
        return {'state': 'ok' if ok else 'error', 'message': '' if ok else message}

    @app.get('/api/apple')
    def apple_status():
        return {'state': app.state.apple.status()}

    def apple_answer(state: str) -> dict:
        reason = app.state.apple.reason if state == 'error' else ''
        return {'state': state, 'detail': reason} if reason else {'state': state}

    @app.post('/api/apple/login')
    def apple_login(body: dict):
        return apple_answer(app.state.apple.login(str(body.get('apple_id') or ''), str(body.get('password') or '')))

    @app.post('/api/apple/challenge')
    def apple_challenge(body: dict):
        return apple_answer(app.state.apple.challenge(str(body.get('code') or '')))

    return app


def _prepare_cmd(music_dir: Path):
    """First start: build the library ISRC index if it does not exist yet."""
    try:
        from orpheus.isrc_library_index import IsrcLibraryIndex
        idx = IsrcLibraryIndex(str(music_dir), 'config', print_fn=lambda *a, **k: None)
        built = idx.is_built()
        idx.close()
    except Exception:
        built = False
    if built:
        return None
    return [sys.executable, '/app/isrc_index_tool.py', '--dir', str(music_dir), '--build']


def app_from_env() -> FastAPI:
    music = Path(os.environ.get('AIO_MUSIC', '/music'))
    videos = Path('/videos') if os.environ.get('AIO_VIDEO_DIR') else None
    return create_app(Path(os.environ.get('AIO_DATA', '/data')), music,
                      os.environ.get('ABQ_CMD', 'abq').split(), videos_dir=videos,
                      lyrics_dir=Path('/lyrics') if os.environ.get('AIO_LYRICS_DIR') else None, prepare_cmd=_prepare_cmd(music))
