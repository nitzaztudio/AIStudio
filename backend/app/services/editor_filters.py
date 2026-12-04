"""Validated media timing and numeric-only FFmpeg filter construction."""
import math
from app.services.editor_color import color_filters


def clip_duration(clip, source_duration):
    end = clip.trim_end if clip.trim_end is not None else source_duration
    if clip.trim_start >= source_duration or end > source_duration + .05:
        raise ValueError('จุดตัดเกินความยาวไฟล์ต้นฉบับ')
    duration = (min(end, source_duration) - clip.trim_start) / clip.speed
    if duration < .04 - 1e-8:
        raise ValueError('คลิปหลังตัดต้องยาวอย่างน้อย 0.04 วินาที')
    return duration


def tempo(speed):
    filters = []
    while speed < .5:
        filters.append('atempo=0.5')
        speed /= .5
    while speed > 2:
        filters.append('atempo=2')
        speed /= 2
    filters.append(f'atempo={speed}')
    return ','.join(filters)


def audio_filters(clip, duration, sample_rate=48000, volume=True):
    source_length = clip.trim_end-clip.trim_start if clip.trim_end is not None else duration*clip.speed
    filters = [f'aresample={sample_rate}', f'atrim=duration={source_length}', 'asetpts=PTS-STARTPTS', tempo(clip.speed), 'apad']
    if volume:
        filters.append(f'volume={0 if clip.muted else clip.volume}')
        if clip.fade_in:
            filters.append(f'afade=t=in:st=0:d={min(clip.fade_in, duration)}')
        if clip.fade_out:
            length = min(clip.fade_out, duration)
            filters.append(f'afade=t=out:st={max(0, duration-length)}:d={length}')
    return ','.join(filters)


def video_filters(shot, width, height, fps, duration):
    crop = shot.crop
    source_length = shot.trim_end-shot.trim_start if shot.trim_end is not None else duration*shot.speed
    filters = [f'crop=w=max(2\,trunc(iw*{crop.width}/2)*2):h=max(2\,trunc(ih*{crop.height}/2)*2):x=trunc(iw*{crop.x}/2)*2:y=trunc(ih*{crop.y}/2)*2',
               f'trim=duration={source_length}', f'setpts=(PTS-STARTPTS)/{shot.speed}',
               f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2',
               *color_filters(shot.color),
               f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2', f'setsar=1', f'fps={fps}', 'format=yuv420p']
    if shot.fade_in:
        filters.append(f'fade=t=in:st=0:d={min(shot.fade_in,duration)}')
    if shot.fade_out:
        length = min(shot.fade_out, duration)
        filters.append(f'fade=t=out:st={max(0,duration-length)}:d={length}')
    return ','.join(filters)


def output_size(info, aspect, resolution='original'):
    width, height = info['width'] // 2 * 2, info['height'] // 2 * 2
    if aspect != 'original':
        a, b = map(int, aspect.split(':'))
        # Keep the longest edge, without upscaling beyond 1920 pixels.
        edge = min(1920, max(width, height))
        width, height = ((edge, edge*b/a) if a >= b else (edge*a/b, edge))
        width, height = max(2, math.floor(width/2)*2), max(2, math.floor(height/2)*2)
    if resolution != 'original':
        edge={'720p':1280,'1080p':1920}[resolution]
        if aspect == '1:1': edge={'720p':720,'1080p':1080}[resolution]
        ratio=info['width']/info['height'] if aspect == 'original' else a/b
        width,height=(edge,edge/ratio) if ratio>=1 else (edge*ratio,edge)
        width,height=max(2,round(width/2)*2),max(2,round(height/2)*2)
    return width, height
