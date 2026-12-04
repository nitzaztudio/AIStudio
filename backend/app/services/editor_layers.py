"""Frame-relative compositing and plain text ASS. All paths are server-generated."""
from __future__ import annotations

import math
import shutil
import struct
from functools import lru_cache
from pathlib import Path
from app.services.editor_models import TextLayer
from app.services.editor_filters import clip_duration, video_filters


def font_scale(path: Path) -> float:
    """ASS font size uses Win ascent+descent; CSS uses unitsPerEm."""
    return _font_scale(str(path),path.stat().st_mtime_ns)


@lru_cache(maxsize=16)
def _font_scale(path: str, modified: int) -> float:
    try:
        data=Path(path).read_bytes()
        offset=struct.unpack_from('>I',data,12)[0] if data[:4]==b'ttcf' else 0
        count=struct.unpack_from('>H',data,offset+4)[0]
        tables={}
        for i in range(min(count,256)):
            tag,_,start,length=struct.unpack_from('>4sIII',data,offset+12+i*16)
            tables[tag]=(start,length)
        em=struct.unpack_from('>H',data,tables[b'head'][0]+18)[0]
        asc,desc=struct.unpack_from('>HH',data,tables[b'OS/2'][0]+74)
        if em and asc+desc:
            return max(.5,min(3,(asc+desc)/em))
    except (OSError,KeyError,struct.error,ValueError):
        pass
    return 1.2


def text_ass(layer: TextLayer, width: int, height: int, family: str, scale: float = 1) -> str:
    if any(c in family for c in "'\\,:;[]\n\r"):
        raise ValueError('ชื่อฟอนต์ไม่รองรับ')
    def color(value, opacity=1):
        return f'&H{round((1-opacity)*255):02X}{value[5:7]}{value[3:5]}{value[1:3]}&'
    def stamp(value):
        ticks=round(value*100)
        return f'{ticks//360000}:{ticks//6000%60:02}:{ticks//100%60:02}.{ticks%100:02}'
    # Replace override syntax with visually equivalent full-width characters.
    text=layer.text.replace('\\', '＼').replace('{', '｛').replace('}', '｝').replace('\t','    ').replace('\n',r'\N')
    size=layer.font_size*height*scale
    outline=layer.outline_width*height
    fg=color(layer.color,layer.opacity)
    edge=color(layer.outline_color,layer.opacity)
    bg=color(layer.background,layer.background_opacity*layer.opacity)
    header=f'''[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Text,{family},{size},{fg},{fg},{edge},&HFF000000,{-1 if layer.bold else 0},0,0,0,100,100,0,0,1,{outline},0,7,0,0,0,1
Style: Box,{family},{size},&HFF000000,&HFF000000,{bg},{bg},{-1 if layer.bold else 0},0,0,0,100,100,0,0,3,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    pos=rf'{{\an7\q2\pos({round(layer.x*width)},{round(layer.y*height)})}}'
    events=[]
    if layer.background_opacity:
        events.append(f'Dialogue: 0,{stamp(layer.start)},{stamp(layer.end)},Box,,0,0,0,,{pos}{text}')
    events.append(f'Dialogue: 1,{stamp(layer.start)},{stamp(layer.end)},Text,,0,0,0,,{pos}{text}')
    return header+'\n'.join(events)+'\n'


def composite(pipeline, draft, work: Path, width, height, total, run, cancelled):
    """Return a video/audio base plus muted-by-default layer audio tracks."""
    active=[layer for layer in draft.layers if layer.enabled and layer.start < total
            and (layer.opacity > 0 or layer.kind == 'video' and layer.volume > 0)]
    if not active:
        return ['-f','concat','-safe','1','-i','clips.txt'], []
    run('-f','concat','-safe','1','-i','clips.txt','-c','copy','assembled.mkv')
    inputs=['-i','assembled.mkv']; graph=[]; current='0:v'; audio=[]; input_index=1
    for index,layer in enumerate(active):
        out=f'layer{index}'
        if layer.kind == 'video':
            path=pipeline.source(layer.path); info=pipeline.probe(path,cancelled)
            if not info['video'] or not math.isfinite(info['duration']):
                raise ValueError('เลเยอร์ต้องเป็นวิดีโอที่อ่านได้')
            length=min(layer.end-layer.start,clip_duration(layer,info['duration']),total-layer.start)
            inputs += ['-ss',str(layer.trim_start),'-i',str(path)]
            boxw=max(2,round(width*layer.width/2)*2); boxh=max(2,round(height*layer.height/2)*2)
            vf=video_filters(layer,boxw,boxh,draft.fps,length).replace('format=yuv420p','format=rgba')
            graph.append(f'[{input_index}:v]{vf},trim=duration={length},format=rgba,colorchannelmixer=aa={layer.opacity},setpts=PTS-STARTPTS+{layer.start}/TB[ov{index}]')
            graph.append(f'[{current}][ov{index}]overlay=x={round(width*layer.x)}:y={round(height*layer.y)}:eof_action=pass:repeatlast=0:enable=\'gte(t,{layer.start})*lt(t,{layer.start+length})\'[{out}]')
            if info['audio'] and layer.volume > 0 and not layer.muted:
                from app.services.editor_models import Music
                audio.append(Music(path=layer.path,label=layer.label,start=layer.start,volume=layer.volume,
                                   trim_start=layer.trim_start,trim_end=layer.trim_start+length*layer.speed,
                                   speed=layer.speed,fade_in=layer.fade_in,fade_out=layer.fade_out))
            input_index+=1
        else:
            font,family=pipeline.layer_font(layer.font)
            if not font or not font.is_file():
                raise ValueError('ไม่พบฟอนต์สำหรับข้อความ กรุณาตั้งค่า editor_font_path')
            fonts=work/'fonts'; fonts.mkdir(exist_ok=True)
            destination=fonts/(layer.font+font.suffix.lower())
            if not destination.exists(): shutil.copyfile(font,destination)
            (work/f'layer{index}.ass').write_text(text_ass(layer,width,height,family,font_scale(font)),encoding='utf-8')
            graph.append(f'[{current}]subtitles=layer{index}.ass:fontsdir=fonts[{out}]')
        current=out
    run(*inputs,'-filter_complex_threads','1','-filter_complex',';'.join(graph),'-map',f'[{current}]','-map','0:a',
        '-t',str(total),'-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-pix_fmt','yuv420p','-c:a','copy','layered.mkv')
    return ['-i','layered.mkv'], audio
