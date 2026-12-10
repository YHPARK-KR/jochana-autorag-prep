"""프로젝트 루트의 .env를 읽어 환경변수로 둔다(이미 있는 값은 덮지 않는다)."""
import os
from pathlib import Path


def load():
    f = Path(__file__).resolve().parent.parent / '.env'
    if not f.exists():
        return
    for line in f.read_text(encoding='utf-8').splitlines():
        k, sep, v = line.partition('=')
        if sep and k.strip() and not k.strip().startswith('#'):
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
