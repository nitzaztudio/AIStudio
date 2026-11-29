"""Private child-process entry point; model loading never blocks API shutdown."""
import json
import os
import sys
from pathlib import Path


def main():
    from faster_whisper import WhisperModel

    audio, output, marker, model, cache, language = sys.argv[1:]
    engine = WhisperModel(model, device='cpu', compute_type='int8', download_root=cache,
                          cpu_threads=min(4, os.cpu_count() or 2), num_workers=1)
    Path(marker).write_text('transcribing', encoding='utf-8')
    segments, _ = engine.transcribe(audio, language=None if language == 'auto' else language,
                                   beam_size=5, vad_filter=True, condition_on_previous_text=False)
    result = [{'start': s.start, 'end': s.end, 'text': s.text} for s in segments]
    Path(output).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
