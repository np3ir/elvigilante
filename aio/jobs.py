"""Download queue: one to MAX_PARALLEL `abq` runs at a time, progress read from their output."""
import json
import os
import re
import signal
import subprocess
import threading
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from utils import tidal_videos

from . import settingsfile

QUALITIES = {'best', 'max', 'hires', '24', 'hifi', 'lossless', '16'}
VIDEOS = 'video'       # TIDAL videos: `orpheus videos` instead of abq
MAX_PARALLEL = 4
CANCEL_WAIT = 60       # seconds abq has to deliver the finished songs before it is killed
RESULT_MARKS = ('To download:', '✔', '⚠', '•', 'Done.', 'Nothing to download.', '[lyrics]')


@dataclass
class Job:
    id: str
    url: str
    quality: str
    state: str = 'queued'          # queued | running | cancelling | cancelled | done | failed
    progress: str = ''
    summary: str = ''
    cancelled: bool = False
    fmt: str = 'flac'              # flac | mp3 | aac | atmos
    any_quality: bool = False      # take what there is when no service has a FLAC
    _tail: deque = field(default_factory=lambda: deque(maxlen=12), repr=False)


FORMATS = ('flac', 'mp3', 'aac', 'atmos')


def same(job) -> tuple:
    """What makes two jobs one download: only the options that job uses."""
    if job.quality == VIDEOS:
        return job.url, VIDEOS
    if job.fmt == 'atmos':
        return job.url, 'atmos'
    return job.url, job.quality, job.fmt, job.any_quality


def check_url(url: str) -> str:
    url = (url or '').strip()
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.netloc or any(c.isspace() for c in url):
        raise ValueError('not an http(s) link')
    return url


def extract_links(text: str) -> list[str]:
    """Every link of a pasted list, in order and once: "abq", ";" and the like are left out."""
    found = re.findall(r'https?://(?:(?!,\s*https?://)[^\s;"\'<>])+', text or '')
    return list(dict.fromkeys(link.rstrip(',.)') for link in found))


def _default_recover(staging_dir, final_root, config_dir, **kw):
    from utils.stage_publish import recover_leftovers
    return recover_leftovers(staging_dir, final_root, config_dir, **kw)


class JobQueue:
    def __init__(self, abq_cmd, music_dir, log_dir, stage_dir, config_dir,
                 recover=_default_recover, prepare_cmd=None, services=None, videos_cmd=('orpheus',), parallel=None,
                 timezone=None):
        self.abq_cmd, self.videos_cmd = list(abq_cmd), list(videos_cmd)
        self.music_dir, self.log_dir = Path(music_dir), Path(log_dir)
        self.stage_dir, self.config_dir = Path(stage_dir), Path(config_dir)
        self.services = services          # callable -> comma list or None (Task 5)
        self.preparing = False
        self._jobs: dict[str, Job] = {}
        self._pending: deque[str] = deque()
        self._cv = threading.Condition()
        self._closed = False
        self._procs = {}                  # job id -> running process
        self._busy = 0
        self.parallel = parallel          # callable -> how many at once
        self.timezone = timezone          # callable -> the owner's, so files are dated as they see it
        self._ready = threading.Event()   # leftovers delivered and index prepared
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.queue_file = self.config_dir / 'queue.json'
        self._load()
        self._threads = [threading.Thread(target=self._worker, args=(n, recover, prepare_cmd), daemon=True)
                         for n in range(MAX_PARALLEL)]
        for thread in self._threads:
            thread.start()

    # -- public ---------------------------------------------------------------
    def submit(self, url: str, quality: str) -> str:
        return self.submit_many([url], quality)[0]

    def submit_many(self, urls, quality: str, first: bool = False, fmt: str = 'flac',
                    any_quality: bool = False) -> list[str]:
        """One id per different link; a link already waiting or running keeps its job."""
        urls = [check_url(url) for url in urls]
        if quality not in QUALITIES and quality != VIDEOS:
            raise ValueError('unknown quality')
        if fmt not in FORMATS:
            raise ValueError('unknown format')
        jobs = [Job(uuid.uuid4().hex[:12], url,   # a single video, like `orpheus <link>`
                    VIDEOS if (tidal_videos.parse(url) or ('',))[0] == 'video' else quality,
                    fmt=fmt, any_quality=any_quality) for url in urls]
        with self._cv:
            if not any(j.state in ('queued', 'running', 'cancelling') for j in self._jobs.values()):
                # a new list starts a new count; single links keep the last 20
                self._jobs = {} if len(jobs) > 1 else dict(list(self._jobs.items())[-20:])
            active = {same(j): j.id for j in self._jobs.values() if j.state in ('queued', 'running')}
            ids = []
            for job in jobs:
                job_id = active.setdefault(same(job), job.id)
                if job_id == job.id:
                    self._jobs[job.id] = job
                    self._pending.append(job.id)
                if job_id not in ids:
                    ids.append(job_id)
            if first:
                for job_id in reversed(ids):
                    self._to_front(job_id)
            self._save()
            self._cv.notify_all()
        return ids

    def _to_front(self, job_id: str) -> bool:
        if job_id not in self._pending:
            return False
        self._pending.remove(job_id)
        self._pending.appendleft(job_id)
        return True

    def first(self, job_id: str) -> bool:
        """A waiting one goes next."""
        with self._cv:
            moved = self._to_front(job_id)
            if moved:
                self._save()
        return moved

    def cancel_all(self):
        with self._cv:
            for job_id in self._pending:        # all at once: one save, not one per link
                job = self._jobs[job_id]
                job.cancelled, job.state = True, 'cancelled'
            self._pending.clear()
            self._save()
            for job in list(self._jobs.values()):
                self.cancel(job.id)             # the running ones

    def remove(self, job_id: str) -> bool:
        """Takes a finished one off the list. No file is touched."""
        with self._cv:
            job = self._jobs.get(job_id)
            if job is None or job.state not in ('done', 'failed', 'cancelled'):
                return False
            del self._jobs[job_id]
            self._save()
        return True

    def clear_done(self) -> int:
        """Failed ones stay, so they can be retried."""
        with self._cv:
            gone = [j.id for j in self._jobs.values() if j.state in ('done', 'cancelled')]
            for job_id in gone:
                del self._jobs[job_id]
            self._save()
        return len(gone)

    def retry_failed(self) -> int:
        with self._cv:
            active = {same(j) for j in self._jobs.values() if j.state in ('queued', 'running')}
            failed = []
            for job in [j for j in self._jobs.values() if j.state == 'failed']:
                if same(job) in active:        # another copy is already going
                    continue
                active.add(same(job))
                failed.append(job)
            for job in failed:
                job.state, job.progress, job.summary, job.cancelled = 'queued', '', '', False
                job._tail.clear()
                self._pending.append(job.id)
            self._save()
            self._cv.notify_all()
        return len(failed)

    # -- on disk: a long list must survive a restart --------------------------
    def _save(self):
        rows = [{'id': j.id, 'url': j.url, 'quality': j.quality, 'state': j.state, 'summary': j.summary,
                 'fmt': j.fmt, 'any_quality': j.any_quality}
                for j in self._ordered()]
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            settingsfile.write_json(self.queue_file, {'jobs': rows})
        except OSError:
            pass                                  # the downloads go on without it

    def _ordered(self) -> list[Job]:
        """Waiting ones last, in the order they will run."""
        place = {job_id: n for n, job_id in enumerate(self._pending, 1)}
        return sorted(self._jobs.values(), key=lambda j: place.get(j.id, 0))

    def _load(self):
        waiting = set()
        try:
            for row in settingsfile.read(self.queue_file)['jobs']:
                job = Job(row['id'], row['url'], row['quality'], row['state'], summary=row.get('summary', ''),
                          fmt=row.get('fmt') if row.get('fmt') in FORMATS else 'flac',
                          any_quality=bool(row.get('any_quality')))
                if not (isinstance(job.url, str) and isinstance(job.quality, str)):
                    continue                             # a damaged row: the others still load
                if job.state == 'cancelling':
                    job.state = 'cancelled'
                if job.state in ('running', 'queued'):   # it was cut: again, abq skips what is there
                    if same(job) in waiting:
                        continue                         # a repeat saved by an earlier version
                    waiting.add(same(job))
                    job.state = 'queued'
                    self._pending.append(job.id)
                self._jobs[job.id] = job
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def list(self) -> list[Job]:
        with self._cv:
            return self._ordered()

    def cancel(self, job_id: str) -> bool:
        """False when there is nothing to cancel any more."""
        with self._cv:
            job = self._jobs.get(job_id)
            if job is None or job.state not in ('queued', 'running'):
                return False
            job.cancelled = True
            if job_id in self._pending:
                self._pending.remove(job_id)
                job.state = 'cancelled'
            else:
                job.state = 'cancelling'
                self._stop(job_id)
            self._save()
        return True

    def _stop(self, job_id):
        """Like Ctrl+C on abq and everything it started: it delivers the songs that are
        finished and ends. Half-downloaded ones are temporary files, never delivered."""
        proc = self._procs.get(job_id)
        if proc is None or proc.poll() is not None:
            return                       # not started yet: _run stops it as soon as it is
        self._signal(proc, 'SIGINT')
        late = threading.Timer(CANCEL_WAIT, self._signal, (proc, 'SIGKILL'))
        late.daemon = True
        late.start()

    @staticmethod
    def _signal(proc, name):
        if proc.poll() is not None:
            return
        if os.name != 'posix':           # only when developing on Windows
            proc.terminate()
            return
        try:
            os.killpg(proc.pid, getattr(signal, name))
        except ProcessLookupError:
            pass

    def close(self):
        with self._cv:
            self._closed = True
            self._cv.notify_all()
            running = list(self._procs.values())
        for proc in running:
            if proc.poll() is None:
                proc.terminate()
        self._ready.set()
        for thread in self._threads:
            thread.join(timeout=10)

    # -- worker ---------------------------------------------------------------
    def _limit(self) -> int:
        try:
            return max(1, min(MAX_PARALLEL, int(self.parallel() or 1))) if self.parallel else 1
        except (TypeError, ValueError):
            return 1

    def _worker(self, number, recover, prepare_cmd):
        if number == 0:                        # one of them gets things ready; the rest wait
            try:
                self._recover(recover)
                if prepare_cmd:
                    self.preparing = True
                    with open(self.log_dir / 'prepare.log', 'w', encoding='utf-8') as out:
                        subprocess.run(prepare_cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            finally:
                self.preparing = False
                self._ready.set()
        self._ready.wait()
        while True:
            with self._cv:
                while not self._closed and (not self._pending or self._busy >= self._limit()):
                    self._cv.wait(1)           # the limit can be changed in Settings meanwhile
                if self._closed:
                    return
                job = self._jobs[self._pending.popleft()]
                self._busy += 1
                job.state = 'running'
            try:
                self._run(job)
            except Exception as e:             # one bad job must not leave the queue without a worker
                job.state, job.summary = 'failed', f'could not start abq: {e}'
                with self._cv:
                    self._save()
            finally:
                with self._cv:
                    self._busy -= 1
                    self._cv.notify_all()

    def _recover(self, recover):
        """This queue is the only user of stage_dir and nothing runs yet, so every
        run left there is dead: drop stale run.pid files (after a container restart
        their PIDs can belong to new processes) and deliver what they left."""
        if self.stage_dir.is_dir():
            for pid in self.stage_dir.glob('*/run.pid'):
                pid.unlink(missing_ok=True)
        try:
            recover(str(self.stage_dir), str(self.music_dir), str(self.config_dir),
                    log=lambda *a, **k: None)
        except Exception as e:  # never block the queue on recovery
            with open(self.log_dir / 'recover.log', 'a', encoding='utf-8') as f:
                f.write(f'recover failed: {e}\n')

    def _run(self, job: Job):
        videos = job.quality == VIDEOS
        cmd = [*self.abq_cmd, job.url, '-q', job.quality, '--stage-dir', str(self.stage_dir)]
        if job.fmt != 'flac':
            cmd += ['--format', job.fmt]
        if job.any_quality:
            cmd += ['--any-if-no-flac']
        if videos:
            cmd = [*self.videos_cmd, 'videos', job.url]
        services = self.services() if self.services and not videos else None
        if services:
            cmd += ['--services', services]
        with self._cv:
            self._save()
        env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8')
        zone = self.timezone() if self.timezone else ''
        if zone:
            env['TZ'] = zone
        proc = None
        try:
            with open(self.log_dir / f'{job.id}.log', 'w', encoding='utf-8') as log:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, text=True, encoding='utf-8',
                                        errors='replace', env=env, start_new_session=True)
                with self._cv:
                    self._procs[job.id] = proc
                    if job.cancelled:
                        self._stop(job.id)
                results = []
                for line in proc.stdout:
                    log.write(line)
                    line = line.strip()
                    if not line:
                        continue
                    # "Track 5/48" stays while that song's own lines go by
                    if not job.progress.startswith('Track ') or line.startswith(('Track ', '[', '•', 'To download:', '=== TOTAL', 'Checked ', 'probed ')):
                        job.progress = line
                    job._tail.append(line)
                    if line.startswith('[' if videos else RESULT_MARKS):
                        results.append(line)
                code = proc.wait()
        except OSError as e:
            if proc is not None and proc.poll() is None:   # two downloads never share the staging folder
                proc.kill()
                proc.wait()
            job.state, job.summary = 'failed', f'could not start abq: {e}'
            with self._cv:
                self._save()
            return
        finally:
            with self._cv:                 # a retry may already have its own process under this id
                if self._procs.get(job.id) is proc:
                    del self._procs[job.id]
        if self._closed:                 # the program is stopping: it stays in the list for next time
            return
        if job.cancelled and 'Done.' not in results:
            job.state, job.summary = 'cancelled', '\n'.join(results)
        elif code == 0:
            job.state, job.summary = 'done', '\n'.join(results)
        else:
            job.state = 'failed'
            job.summary = '\n'.join(dict.fromkeys([*results[:1], *job._tail]))
        with self._cv:
            self._save()
