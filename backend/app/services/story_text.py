"""Text-only Gemma planning. Never submits a video workflow."""
import json
from app.services import prompt_enhance_service as prompts
from app.services.comfyui_client import ComfyUIError


class StoryTextError(ValueError):
    pass


def parse_json_response(text: str) -> dict:
    clean = text.strip()
    if clean.startswith('```'):
        lines = clean.splitlines()
        if lines[-1].strip() != '```':
            raise StoryTextError('AI ส่ง JSON ไม่ครบ กรุณาลองเขียนช่วงนี้อีกครั้ง')
        clean = '\n'.join(lines[1:-1]).strip()
    def invalid_constant(value):
        raise ValueError('non-finite JSON number')
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    try:
        result = json.loads(clean, parse_constant=invalid_constant, object_pairs_hook=unique_keys)
    except (ValueError, TypeError) as exc:
        raise StoryTextError('AI ส่งข้อมูล JSON ไม่ถูกต้อง กรุณาลองเขียนช่วงนี้ใหม่ ความคืบหน้าก่อนหน้ายังอยู่') from exc
    if not isinstance(result, dict):
        raise StoryTextError('AI ต้องส่งข้อมูลเรื่องเป็น JSON object')
    return result


def generate_json(instruction: str) -> dict:
    try:
        result = prompts.run_enhance(instruction=instruction, image_filenames=[], allow_text_only=True,
                                     max_length=8192, temperature=.65, timeout=600)
    except (prompts.PromptEnhanceError, ComfyUIError, OSError) as exc:
        raise StoryTextError(f'เขียนเรื่องไม่สำเร็จ ตรวจ ComfyUI และโมเดล Gemma: {exc}') from exc
    return parse_json_response(result['prompt'])
