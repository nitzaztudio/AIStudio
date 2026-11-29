"""Apply a narrow, idempotent compatibility fix for ComfyUI 0.46 pin state."""
import ast
import sys
from pathlib import Path


def patch_source(source: str) -> str:
    tree = ast.parse(source)
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == 'DotsTTSPatcher']
    if len(classes) != 1:
        raise ValueError('DotsTTSPatcher not found; review the installed node before patching.')
    method = next(n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == '_ensure_dynamic_state')
    lines = source.splitlines(keepends=True)
    block = ''.join(lines[method.lineno - 1:method.end_lineno])
    if '"current_prompt"' in block or "'current_prompt'" in block:
        return source
    marker = '"active": False,'
    if block.count(marker) != 1:
        raise ValueError('Pin state layout changed; no automatic patch applied.')
    block = block.replace(marker, marker + '\n                    "current_prompt": False,', 1)
    return ''.join(lines[:method.lineno - 1]) + block + ''.join(lines[method.end_lineno:])


def main():
    loader = Path(sys.argv[1]).resolve()
    original = loader.read_text(encoding='utf-8')
    updated = patch_source(original)
    if updated == original:
        print('Dots TTS pin-state compatibility already present.')
        return
    backup = loader.with_suffix('.py.h3-studio-backup')
    if not backup.exists():
        backup.write_text(original, encoding='utf-8')
    loader.write_text(updated, encoding='utf-8')
    print('Added ComfyUI current_prompt pin-state field. Restart ComfyUI while idle.')


if __name__ == '__main__':
    main()
