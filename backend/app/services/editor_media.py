"""Independent imported media library and bounded waveform previews."""
from __future__ import annotations

import array
import hashlib
import json
import math
import tempfile
import uuid
from pathlib import Path

from app.services.editor_models import Music, timeline_key
from app.services.editor_filters import clip_duration, output_size


class EditorMedia:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.root = pipeline.root
        self.base = self.root / 'editor'

    def list_media(self):
        records = []
        paths = sorted((self.base / 'imports').glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for path in paths[:500]:
            try:
                if path.stat().st_size > 8192:
                    continue
                record = json.loads(path.read_text(encoding='utf-8'))
                self.pipeline.source(record['path'])
                records.append(record)
            except (OSError, ValueError, KeyError):
                continue
        return records

    def import_file(self, filename, stream, image_seconds=5):
        extension = Path(filename).suffix.lower()
        image = extension in {'.png', '.jpg', '.jpeg', '.webp'}
        if not image and extension not in {'.mp4', '.mov', '.mkv', '.webm', '.avi'}:
            raise ValueError('รองรับ MP4, MOV, MKV, WebM, AVI, PNG, JPEG และ WebP')
        if not math.isfinite(image_seconds) or not 1 <= image_seconds <= 30:
            raise ValueError('ภาพนิ่งต้องยาว 1–30 วินาที')
        ffmpeg, ffprobe = self.pipeline.executables()
        if not ffmpeg or not ffprobe:
            raise ValueError('ต้องมี FFmpeg และ FFprobe เพื่อนำเข้ามีเดีย')
        limit = (10 if image else 500) * 1024 * 1024
        self.base.mkdir(parents=True, exist_ok=True)
        ident = uuid.uuid4().hex
        video = self.root / 'videos' / ('import_' + ident + '.mp4')
        thumbnail = self.root / 'thumbnails' / ('import_' + ident + '.jpg')
        metadata = self.base / 'imports' / (ident + '.json')
        for directory in (video.parent, thumbnail.parent, metadata.parent):
            directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.base) as tmp:
            tmp = Path(tmp)
            original = tmp / ('input' + extension)
            total = 0
            with original.open('wb') as target:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise ValueError(f'ไฟล์ใหญ่เกิน {limit // (1024 * 1024)} MB')
                    target.write(chunk)
            if not total:
                raise ValueError('ไฟล์ว่างเปล่า')
            try:
                # Force the expected demuxer: a renamed playlist cannot resolve
                # remote URLs or other local files during probing/decoding.
                formats = {'.mp4': 'mov', '.mov': 'mov', '.mkv': 'matroska', '.webm': 'matroska',
                           '.avi': 'avi', '.png': 'png_pipe', '.jpg': 'jpeg_pipe',
                           '.jpeg': 'jpeg_pipe', '.webp': 'webp_pipe'}
                raw = self.pipeline.command([ffprobe, '-v', 'error', '-protocol_whitelist', 'file,pipe',
                                             '-probesize', '5000000', '-analyzeduration', '5000000',
                                             '-max_alloc', '268435456', '-f', formats[extension],
                                             '-show_streams', '-show_format', '-of', 'json', str(original)], timeout=30)
                probed = json.loads(raw)
                stream_info = next((s for s in probed.get('streams', []) if s.get('codec_type') == 'video'), {})
                info = dict(video=bool(stream_info), width=int(stream_info.get('width', 0)), height=int(stream_info.get('height', 0)),
                            duration=float(stream_info.get('duration') or probed.get('format', {}).get('duration') or 0))
                width, height = info['width'], info['height']
                if not info['video'] or min(width, height) < 2 or width * height > 32_000_000:
                    raise ValueError('มีเดียต้องมีภาพขนาดไม่เกิน 32 ล้านพิกเซล')
                if not image and (not math.isfinite(info['duration']) or not 0 < info['duration'] <= 14400):
                    raise ValueError('วิดีโอต้องยาวไม่เกิน 4 ชั่วโมง')
                normalized = tmp / 'normalized.mp4'
                cmd = [ffmpeg, '-nostdin', '-v', 'error', '-y', '-threads', '2',
                       '-protocol_whitelist', 'file,pipe', '-max_alloc', '268435456']
                if image:
                    cmd += ['-loop', '1']
                cmd += ['-f', formats[extension], '-i', str(original), '-map', '0:v:0', '-map', '0:a:0?',
                        '-t', str(image_seconds if image else info['duration']),
                        '-vf', "scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
                        '-r', '30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                        '-pix_fmt', 'yuv420p', '-threads', '2', '-c:a', 'aac', '-ar', '48000',
                        '-ac', '2', '-movflags', '+faststart', str(normalized)]
                self.pipeline.command(cmd, timeout=600)
                final_info = self.pipeline.probe(normalized)
                thumb = tmp / 'thumbnail.jpg'
                self.pipeline.command([ffmpeg, '-nostdin', '-v', 'error', '-y', '-i', str(normalized),
                                       '-frames:v', '1', '-vf', 'scale=320:-2', str(thumb)], timeout=30)
                record = dict(path=video.relative_to(self.root).as_posix(), label=Path(filename.replace('\\', '/')).name[:300],
                              duration=final_info['duration'], width=final_info['width'], height=final_info['height'],
                              thumbnail_path=thumbnail.relative_to(self.root).as_posix(), has_audio=final_info['audio'])
                pending = tmp / 'record.json'
                pending.write_text(json.dumps(record, ensure_ascii=False, allow_nan=False), encoding='utf-8')
                try:
                    normalized.replace(video)
                    thumb.replace(thumbnail)
                    pending.replace(metadata)
                except OSError:
                    video.unlink(missing_ok=True)
                    thumbnail.unlink(missing_ok=True)
                    raise
                return record
            except (RuntimeError, OSError, KeyError, OverflowError) as exc:
                raise ValueError('อ่านหรือนำเข้ามีเดียไม่ได้ กรุณาใช้ไฟล์ที่เล่นได้ตามปกติ') from exc

    def waveform(self, relative):
        Music(path=relative)
        source = self.pipeline.audio_source(relative)
        stat = source.stat()
        key = hashlib.sha256(f'{relative}:{stat.st_size}:{stat.st_mtime_ns}'.encode()).hexdigest()
        cache = self.base / 'waveforms' / (key + '.json')
        if cache.is_file() and cache.stat().st_size <= 65536:
            try:
                cached = json.loads(cache.read_text())
                if (isinstance(cached, dict) and isinstance(cached.get('peaks'), list)
                        and len(cached['peaks']) <= 512
                        and all(isinstance(p, (float, int)) and math.isfinite(p) and 0 <= p <= 1 for p in cached['peaks'])
                        and isinstance(cached.get('has_audio'), bool)
                        and isinstance(cached.get('duration'), (int, float))
                        and 0 < cached['duration'] <= 14400):
                    return cached
            except (ValueError, OSError, TypeError):
                pass
        try:
            info = self.pipeline.probe(source)
            duration = info['duration']
            if not math.isfinite(duration) or not 0 < duration <= 14400:
                raise ValueError('ความยาวมีเดียไม่ถูกต้อง')
            result = dict(duration=duration, peaks=[], has_audio=info['audio'])
            if info['audio']:
                ffmpeg, _ = self.pipeline.executables()
                if not ffmpeg:
                    raise ValueError('ไม่พบ FFmpeg')
                # 100 Hz mono PCM caps a four-hour preview to 2.9 MB on disk.
                with tempfile.TemporaryDirectory() as tmp:
                    pcm = Path(tmp) / 'wave.pcm'
                    self.pipeline.command([ffmpeg, '-nostdin', '-v', 'error', '-y', '-threads', '2',
                                           '-i', str(source), '-t', str(duration), '-vn', '-ac', '1',
                                           '-af', 'aeval=abs(val(0))', '-ar', '100', '-c:a', 'pcm_s16le', '-f', 's16le', str(pcm)], timeout=180)
                    samples = max(1, pcm.stat().st_size // 2)
                    bucket = max(1, math.ceil(samples / 512))
                    with pcm.open('rb') as stream:
                        while chunk := stream.read(bucket * 2):
                            values = array.array('h', chunk)
                            result['peaks'].append(round(max(abs(v) for v in values) / 32768, 5))
            cache.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_suffix('.' + uuid.uuid4().hex + '.tmp')
            try:
                temporary.write_text(json.dumps(result, allow_nan=False))
                temporary.replace(cache)
            finally:
                temporary.unlink(missing_ok=True)
            return result
        except (RuntimeError, OSError) as exc:
            raise ValueError('อ่าน waveform ไม่สำเร็จ') from exc

    def preflight(self, draft):
        errors, warnings = [], []
        main_duration = 0
        first_info = None
        caps = self.pipeline.capabilities()
        if not caps.get('render_ready'):
            errors.append('FFmpeg/FFprobe ยังไม่พร้อมส่งออก')
        if not draft.shots:
            errors.append('เพิ่ม Shot อย่างน้อยหนึ่งรายการ')
        references = [('Shot', shot, False) for shot in draft.shots]
        references += [('Music', music, True) for music in draft.music]
        references += [('Video layer', layer, False) for layer in draft.layers if layer.enabled and layer.kind == 'video']
        for kind, clip, audio in references:
            try:
                source = self.pipeline.audio_source(clip.path) if audio else self.pipeline.source(clip.path)
                info = self.pipeline.probe(source)
                if kind == 'Shot' and first_info is None:
                    first_info = info
                if not info['audio' if audio else 'video']:
                    errors.append(f'{kind}: ไม่มีสตรีมที่ต้องการ ({clip.path})')
                duration = info['duration']
                if not math.isfinite(duration) or not 0 < duration <= 14400:
                    errors.append(f'{kind}: ความยาวมีเดียไม่ถูกต้อง ({clip.path})')
                elif clip.trim_start >= duration or (clip.trim_end is not None and clip.trim_end > duration + .05):
                    errors.append(f'{kind}: trim เกินความยาวต้นฉบับ ({clip.path})')
                else:
                    length = clip_duration(clip, duration)
                    if kind == 'Shot':
                        main_duration += max(1 / draft.fps, math.ceil(length * draft.fps - .001) / draft.fps)
            except (ValueError, RuntimeError, OSError, KeyError) as exc:
                errors.append(f'{kind}: {clip.path}: {exc}')
        if main_duration + (draft.end_card.duration if draft.end_card else 0) > 14400:
            errors.append('ความยาววิดีโอหลังปรับความเร็วรวม End card ต้องไม่เกิน 4 ชั่วโมง')
        if first_info:
            try:
                width, height = output_size(first_info, draft.aspect_ratio, draft.output_resolution)
                if min(width, height) < 2 or max(width, height) > 4096 or width * height > 8500000:
                    errors.append('ความละเอียด Shot แรกเกินขีดจำกัด 4096px / 8.5 MP')
            except (ValueError, KeyError, ZeroDivisionError, OverflowError):
                errors.append('ความละเอียด Shot แรกไม่ถูกต้อง')
        if draft.end_card:
            card = self.base / 'end-cards' / draft.end_card.image
            try:
                info = self.pipeline.probe(card)
                if not card.is_file() or not info['video']:
                    raise ValueError('ไม่พบภาพ End card')
            except (ValueError, RuntimeError, OSError):
                errors.append('ไม่พบหรืออ่านภาพ End card ไม่ได้')
        if draft.burn_subtitles:
            if not caps.get('burn_ready'):
                errors.append('ฟอนต์หรือ libass สำหรับฝังซับยังไม่พร้อม')
            if not draft.subtitles or draft.subtitle_key != timeline_key(draft):
                errors.append('ซับไม่ตรงกับ Shot ปัจจุบัน กรุณาสร้างซับใหม่')
        for layer in draft.layers:
            if layer.enabled and layer.kind == 'text':
                font, _ = self.pipeline.layer_font(layer.font)
                if not font or not font.is_file() or not caps.get('layers_ready'):
                    errors.append('ฟอนต์หรือตัวกรองสำหรับข้อความยังไม่พร้อม')
        return dict(ok=not errors, errors=errors, warnings=warnings)
