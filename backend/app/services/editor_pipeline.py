"""Cancellable FFmpeg assembly; local transcription runs in a child process."""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from app.core import config
from app.services.editor_models import EditorDraft, Subtitle, srt_text, timeline_key
from app.services.editor_filters import clip_duration, audio_filters, video_filters, output_size
from app.services.media_processor import _find_executable


def setting(key, default):
    return os.environ.get('H3_' + key.upper(), str(config._get(key, default))).strip()


class EditorPipeline:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.base = self.root / 'editor'
        self._caps = None
        self._caps_time = 0

    def executables(self):
        ffmpeg = _find_executable('ffmpeg')
        ffprobe = _find_executable('ffprobe')
        return ffmpeg, ffprobe

    def font(self):
        configured = setting('editor_font_path', '')
        if configured:
            return Path(configured), setting('editor_font_family', 'Noto Sans Thai')
        candidates = [
            (Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/LeelawUI.ttf', 'Leelawadee UI'),
            (Path('/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf'), 'Noto Sans Thai'),
            (Path('/usr/share/fonts/truetype/tlwg/Garuda.ttf'), 'Garuda'),
        ]
        return next(((p, n) for p, n in candidates if p.is_file()), (None, 'Noto Sans Thai'))

    def capabilities(self):
        if self._caps and time.monotonic() - self._caps_time < 15:
            return dict(self._caps)
        ffmpeg, ffprobe = self.executables()
        filters = ''
        if ffmpeg:
            try:
                filters = subprocess.run([ffmpeg, '-hide_banner', '-filters'], capture_output=True, timeout=8).stdout.decode(errors='replace')
            except (OSError, subprocess.TimeoutExpired):
                ffmpeg = None
        font, family = self.font()
        whisper = importlib.util.find_spec('faster_whisper') is not None
        libass = ' subtitles ' in filters
        render = bool(ffmpeg and ffprobe and ' loudnorm ' in filters and ' alimiter ' in filters)
        model = setting('editor_whisper_model', 'small')
        local = Path(model).is_dir()
        cache = self.base / 'models' / ('models--Systran--faster-whisper-' + model) / 'snapshots'
        cached = local or any(cache.glob('*/model.bin'))
        issues = []
        if not render:
            issues.append('ต้องมี FFmpeg/FFprobe พร้อมตัวกรอง loudnorm และ alimiter')
        if not whisper:
            issues.append('ติดตั้ง faster-whisper ใน Python ของ backend เพื่อสร้างซับ')
        if not libass:
            issues.append('FFmpeg ไม่มี libass สำหรับฝังซับ')
        if not font or not font.is_file():
            issues.append('ตั้งค่า editor_font_path เป็นฟอนต์ภาษาไทยเพื่อฝังซับ')
        from app.services.editor_layers import font_scale
        layer_fonts=[]
        for key in ('thai','sans'):
            path,name=self.layer_font(key)
            layer_fonts.append(dict(key=key,family=name,line_height=font_scale(path) if path and path.is_file() else 1.2))
        self._caps = dict(tools_version=6, render_ready=render, transcribe_ready=render and whisper,
                          burn_ready=render and libass and bool(font and font.is_file()),
                          model=model if not local else 'local model', model_cached=cached,
                          font_family=family, issues=issues, max_shots=100,
                          layer_fonts=layer_fonts,
                          layers_ready=render and libass and bool(font and font.is_file()))
        self._caps_time = time.monotonic()
        return dict(self._caps)

    def layer_font(self, key):
        if key == 'thai':
            return self.font()
        if key != 'sans':
            raise ValueError('ไม่พบฟอนต์นี้')
        candidates=[(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf','Arial'),
                    (Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),'DejaVu Sans')]
        return next(((p,n) for p,n in candidates if p.is_file()),self.font())

    def command(self, args, cancelled=lambda: False, cwd=None, timeout=7200, progress=None, env=None):
        if cancelled():
            raise InterruptedError()
        # Files avoid full pipes and unbounded in-memory FFmpeg stderr.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=err, cwd=cwd, env=env,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            started = time.monotonic()
            try:
                while proc.poll() is None:
                    if cancelled():
                        raise InterruptedError()
                    if time.monotonic() - started > timeout:
                        raise RuntimeError('ประมวลผลนานเกินกำหนด กรุณาลดจำนวน Shot')
                    if progress:
                        progress()
                    time.sleep(.1)
                if cancelled():
                    raise InterruptedError()
                if proc.returncode:
                    err.seek(0, 2)
                    err.seek(max(0, err.tell() - 1600))
                    raise RuntimeError('ประมวลผลไม่สำเร็จ: ' + err.read().decode('utf-8', errors='replace'))
                out.seek(0)
                return out.read(2 * 1024 * 1024)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()

    def probe(self, path, cancelled=lambda: False):
        _, ffprobe = self.executables()
        if not ffprobe:
            raise ValueError('ไม่พบ FFprobe')
        raw = self.command([ffprobe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], cancelled, timeout=30)
        data = json.loads(raw)
        video = next((s for s in data.get('streams', []) if s['codec_type'] == 'video'), {})
        duration = float(video.get('duration') or data.get('format', {}).get('duration') or 0)
        return dict(width=int(video.get('width', 0)), height=int(video.get('height', 0)), duration=duration,
                    audio=any(s['codec_type'] == 'audio' for s in data.get('streams', [])), video=bool(video))

    def source(self, relative):
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root / 'videos') or not path.is_file():
            raise ValueError('ไม่พบไฟล์ Shot ในคลังมีเดีย')
        return path

    def audio_source(self, relative):
        from app.services.editor_models import Music
        Music(path=relative)
        path = (self.root / relative).resolve()
        allowed = (self.base / 'audio').resolve() if relative.startswith('editor/audio/') else (self.root / 'videos').resolve()
        if not path.is_relative_to(allowed) or not path.is_file():
            raise ValueError('ไม่พบไฟล์เสียงในคลัง')
        return path

    def save_audio(self, filename, data):
        if Path(filename).suffix.lower() not in {'.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac', '.mp4', '.webm'} or not 0 < len(data) <= 100 * 1024 * 1024:
            raise ValueError('รองรับไฟล์เพลงหรือวิดีโอขนาดไม่เกิน 100 MB')
        directory = self.base / 'audio'
        directory.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex + '.m4a'
        ffmpeg, _ = self.executables()
        if not ffmpeg:
            raise ValueError('ไม่พบ FFmpeg')
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            original = Path(tmp) / ('input' + Path(filename).suffix.lower())
            original.write_bytes(data)
            try:
                info = self.probe(original)
            except (ValueError, RuntimeError) as exc:
                raise ValueError('อ่านไฟล์เสียงไม่ได้ กรุณาใช้ไฟล์เสียงหรือวิดีโอที่เล่นได้ตามปกติ') from exc
            if not info['audio'] or not 0 < info['duration'] <= 14400:
                raise ValueError('ไฟล์ต้องมีเสียงและยาวไม่เกิน 4 ชั่วโมง')
            normalized = Path(tmp) / name
            self.command([ffmpeg, '-nostdin', '-v', 'error', '-y', '-i', str(original), '-vn',
                          '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', str(normalized)], timeout=600)
            normalized.replace(directory / name)
        return {'path': 'editor/audio/' + name, 'label': Path(filename).name[:300], 'duration': info['duration']}

    def extract_audio(self, relative):
        path = self.source(relative)
        info = self.probe(path)
        if not info['audio']:
            raise ValueError('คลิปนี้ไม่มีแทร็กเสียงให้แยก')
        if not 0 < info['duration'] <= 14400:
            raise ValueError('คลิปต้องยาวไม่เกิน 4 ชั่วโมง')
        directory = self.base / 'audio'
        directory.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex + '.m4a'
        ffmpeg, _ = self.executables()
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            destination = Path(tmp) / name
            self.command([ffmpeg, '-nostdin', '-v', 'error', '-y', '-i', str(path), '-vn',
                          '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', str(destination)], timeout=600)
            destination.replace(directory / name)
        return {'path': 'editor/audio/' + name, 'label': path.stem[:300], 'duration': info['duration']}

    def save_end_card(self, filename, data):
        if Path(filename).suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp'} or not 0 < len(data) <= 10 * 1024 * 1024:
            raise ValueError('End Card ต้องเป็น PNG/JPEG/WebP ไม่เกิน 10 MB')
        magic = data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'\xff\xd8\xff') or (data[:4] == b'RIFF' and data[8:12] == b'WEBP')
        if not magic:
            raise ValueError('ไฟล์ End Card ไม่ใช่รูปภาพที่รองรับ')
        ffmpeg, _ = self.executables()
        if not ffmpeg:
            raise ValueError('ต้องติดตั้ง FFmpeg ก่อนอัปโหลด End Card')
        directory = self.base / 'end-cards'
        directory.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex + '.png'
        destination = directory / name
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            original = Path(tmp) / ('input' + Path(filename).suffix.lower())
            original.write_bytes(data)
            info = self.probe(original)
            if not info['video'] or info['width'] * info['height'] > 32000000 or max(info['width'], info['height']) > 12000:
                raise ValueError('ขนาดรูป End Card ไม่รองรับ (สูงสุด 32 ล้านพิกเซล)')
            normalized = Path(tmp) / 'card.png'
            self.command([ffmpeg, '-nostdin', '-v', 'error', '-y', '-i', str(original), '-frames:v', '1',
                          '-vf', 'scale=1920:1920:force_original_aspect_ratio=decrease', str(normalized)], timeout=30)
            normalized.replace(destination)
        return {'image': name}

    def transcribe(self, audio, language, stage, cancelled):
        model = setting('editor_whisper_model', 'small')
        stage('loading_model')
        output = audio.parent / 'segments.json'
        marker = audio.parent / 'transcription-stage.txt'
        reported = False
        def progress():
            nonlocal reported
            if not reported and marker.exists():
                stage('transcribing')
                reported = True
        # Child process also makes native model loading and VAD cancellable on shutdown.
        child_env = dict(os.environ)
        child_env['PYTHONPATH'] = str(Path(__file__).resolve().parents[2]) + os.pathsep + child_env.get('PYTHONPATH', '')
        self.command([sys.executable, '-m', 'app.services.editor_transcribe', str(audio), str(output),
                      str(marker), model, str(self.base / 'models'), language], cancelled,
                     timeout=14400, progress=progress, env=child_env)
        return json.loads(output.read_text(encoding='utf-8'))

    def discard(self, id):
        if len(id) != 32 or any(c not in '0123456789abcdef' for c in id):
            raise ValueError('Invalid job ID')
        for path in [self.root / f'videos/editor_{id}.mp4', self.root / f'thumbnails/editor_{id}.jpg',
                     self.base / f'subtitles/{id}.srt']:
            path.unlink(missing_ok=True)

    def recover_job(self, id):
        self.discard(id)
        work = self.base / 'tmp' / id
        if work.exists() and work.resolve().is_relative_to((self.base / 'tmp').resolve()):
            shutil.rmtree(work)

    def run(self, job, stage, cancelled):
        draft = EditorDraft.model_validate(job['snapshot'])
        if not draft.shots:
            raise ValueError('เลือกอย่างน้อย 1 Shot')
        id = job['id']
        # Validates identifiers even for direct service callers.
        if len(id) != 32 or any(c not in '0123456789abcdef' for c in id):
            raise ValueError('Invalid job ID')
        work = self.base / 'tmp' / id
        work.mkdir(parents=True, exist_ok=True)
        ffmpeg, ffprobe = self.executables()
        def run(*args):
            return self.command([ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', *args], cancelled, cwd=work)
        try:
            if not ffmpeg or not ffprobe:
                raise ValueError('ไม่พบ FFmpeg/FFprobe')
            stage('preparing')
            sources = [self.source(s.path) for s in draft.shots]
            infos = [self.probe(p, cancelled) for p in sources]
            if any(not i['video'] or not math.isfinite(i['duration']) or i['duration'] <= 0 for i in infos):
                raise ValueError('Shot ต้องมีภาพและระยะเวลาที่อ่านได้')
            durations = [max(1 / draft.fps, math.ceil(clip_duration(s, i['duration']) * draft.fps - .001) / draft.fps)
                         for s, i in zip(draft.shots, infos)]
            total = sum(durations)
            if total + (draft.end_card.duration if draft.end_card else 0) > 14400:
                raise ValueError('ความยาวรวมต้องไม่เกิน 4 ชั่วโมง')
            width, height = output_size(infos[0], draft.aspect_ratio, draft.output_resolution)
            if min(width, height) < 2 or max(width, height) > 4096 or width * height > 8500000:
                raise ValueError('ความละเอียด Shot แรกเกินขีดจำกัด 4096px / 8.5 MP')
            if job['kind'] == 'transcribe':
                stage('assembling_audio')
                for index, (path, info, duration, shot) in enumerate(zip(sources, infos, durations, draft.shots)):
                    inputs = ['-ss', str(shot.trim_start), '-i', str(path)] if info['audio'] else ['-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono']
                    run(*inputs, '-vn', '-af', audio_filters(shot, duration, 16000, volume=False), '-ac', '1', '-ar', '16000', '-t', str(duration),
                        '-c:a', 'pcm_s16le', f'{index}.wav')
                (work / 'audio.txt').write_text(''.join(f"file '{i}.wav'\n" for i in range(len(sources))), encoding='utf-8')
                run('-f', 'concat', '-safe', '1', '-i', 'audio.txt', '-c:a', 'pcm_s16le', 'speech.wav')
                segments = self.transcribe(work / 'speech.wav', draft.language, stage, cancelled) if any(i['audio'] for i in infos) else []
                cleaned = []
                previous = 0
                for item in segments:
                    start, end = max(previous, float(item['start'])), min(total, float(item['end']))
                    if start < end and item['text'].strip():
                        segment = Subtitle(start=start, end=end, text=item['text'].strip()).model_dump()
                        cleaned.append(segment)
                        previous = end
                return {'segments': cleaned, 'duration': total}

            stage('rendering')
            visual = f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={draft.fps},format=yuv420p'
            for index, (path, info, duration, shot) in enumerate(zip(sources, infos, durations, draft.shots)):
                inputs = ['-ss', str(shot.trim_start), '-i', str(path)]
                audio = '0:a:0'
                if not info['audio']:
                    inputs += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
                    audio = '1:a:0'
                run(*inputs, '-map', '0:v:0', '-map', audio, '-vf', video_filters(shot, width, height, draft.fps, duration) + ',tpad=stop_mode=clone:stop_duration=1',
                    '-af', audio_filters(shot, duration), '-ac', '2', '-ar', '48000',
                    '-t', str(duration), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-threads', '2',
                    '-c:a', 'pcm_s16le', f'{index}.mkv')
            count = len(sources)
            if draft.end_card:
                card = (self.base / 'end-cards' / draft.end_card.image).resolve()
                if not card.is_relative_to(self.base.resolve()) or not card.is_file():
                    raise ValueError('ไม่พบ End Card')
                run('-loop', '1', '-i', str(card), '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-vf', visual, '-t', str(draft.end_card.duration), '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '20', '-threads', '2', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', f'{count}.mkv')
                count += 1
            (work / 'clips.txt').write_text(''.join(f"file '{i}.mkv'\n" for i in range(count)), encoding='utf-8')
            from app.services.editor_layers import composite
            final_duration = total + (draft.end_card.duration if draft.end_card else 0)
            base_inputs, layer_audio = composite(self, draft, work, width, height, final_duration, run, cancelled)
            audio_filter = ('loudnorm=I=-16:TP=-1.5:LRA=11,' if draft.normalize_audio else '') + f'volume={draft.master_volume},alimiter=limit=0.95:level=false:latency=true'
            filters = []
            subtitles = draft.subtitle_key == timeline_key(draft)
            if subtitles:
                (work / 'captions.srt').write_text(srt_text([s.model_dump() for s in draft.subtitles]), encoding='utf-8')
            if draft.burn_subtitles and draft.subtitles:
                if not subtitles:
                    raise ValueError('ซับไม่ตรงกับ Shot ปัจจุบัน กรุณาสร้างใหม่')
                font, family = self.font()
                if not font or not font.is_file():
                    raise ValueError('ไม่พบฟอนต์ภาษาไทยสำหรับฝังซับ')
                (work / 'fonts').mkdir(exist_ok=True)
                shutil.copyfile(font, work / 'fonts' / ('thai' + font.suffix.lower()))
                # Font family is operator config; forbid filter syntax even there.
                if any(c in family for c in "'\\,:;[]"):
                    raise ValueError('ชื่อฟอนต์ไม่รองรับ')
                filters = ['-vf', f"subtitles=captions.srt:fontsdir=fonts:force_style='FontName={family},FontSize=20,MarginV=24'", '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-threads', '2']
            else:
                filters = ['-c:v', 'copy']
            music_inputs, mix = [], []
            final_duration = total + (draft.end_card.duration if draft.end_card else 0)
            for track in [*draft.music, *layer_audio]:
                if track.start >= final_duration:
                    continue
                path = self.audio_source(track.path)
                info = self.probe(path, cancelled)
                if not info['audio']:
                    raise ValueError('แทร็กที่เลือกไม่มีเสียง')
                length = clip_duration(track, info['duration'])
                available = final_duration - track.start
                length = available if track.loop else min(length, available)
                index = len(mix) + 1
                # Loop the trimmed segment, rather than the entire untrimmed source.
                without_fades = track.model_copy(update={'fade_in': 0, 'fade_out': 0})
                run('-ss', str(track.trim_start), '-i', str(path), '-vn', '-af', audio_filters(without_fades, length),
                    '-t', str(clip_duration(track, info['duration'])), '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', f'music{index}.wav')
                music_inputs += (['-stream_loop', '-1'] if track.loop else []) + ['-i', f'music{index}.wav']
                # Apply track fades to the final repeated duration, not each loop.
                track_fades = ''
                if track.fade_in:
                    track_fades += f',afade=t=in:st=0:d={min(length,track.fade_in)}'
                if track.fade_out:
                    track_fades += f',afade=t=out:st={max(0,length-track.fade_out)}:d={min(length,track.fade_out)}'
                mix.append(f'[{index}:a]atrim=duration={length},asetpts=PTS-STARTPTS{track_fades},adelay={round(track.start*1000)}:all=1[m{index}]')
            audio_args = ['-af', audio_filter]
            if mix:
                graph = ';'.join(mix) + ';[0:a]' + ''.join(f'[m{i}]' for i in range(1,len(mix)+1)) + f'amix=inputs={len(mix)+1}:duration=first:normalize=0,{audio_filter}[mixed]'
                audio_args = ['-filter_complex', graph, '-map', '0:v:0', '-map', '[mixed]']
            run(*base_inputs, *music_inputs, *filters, *audio_args, '-t', str(final_duration),
                '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', 'final.mp4')
            stage('finalizing')
            info = self.probe(work / 'final.mp4', cancelled)
            run('-i', 'final.mp4', '-frames:v', '1', '-q:v', '2', 'thumbnail.jpg')
            if cancelled():
                raise InterruptedError()
            video = self.root / f'videos/editor_{id}.mp4'
            thumbnail = self.root / f'thumbnails/editor_{id}.jpg'
            thumbnail.parent.mkdir(parents=True, exist_ok=True)
            result = dict(video_path=f'videos/{video.name}', thumbnail_path=f'thumbnails/{thumbnail.name}',
                          duration=info['duration'], width=width, height=height, subtitle_path=None)
            if subtitles:
                subtitle = self.base / 'subtitles' / f'{id}.srt'
                subtitle.parent.mkdir(parents=True, exist_ok=True)
                (work / 'captions.srt').replace(subtitle)
                result['subtitle_path'] = f'editor/subtitles/{id}.srt'
            (work / 'thumbnail.jpg').replace(thumbnail)
            (work / 'final.mp4').replace(video)
            return result
        except BaseException:
            self.discard(id)
            raise
        finally:
            # The target is constructed solely from validated generated IDs.
            shutil.rmtree(work)
