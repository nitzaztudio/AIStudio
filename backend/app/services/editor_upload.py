"""Route-local multipart limits, enforced before uploaded bytes reach the spool."""
from pathlib import Path

from starlette.formparsers import MultiPartException, MultiPartParser

IMAGE_UPLOAD_LIMIT = 10 * 1024 * 1024
VIDEO_UPLOAD_LIMIT = 500 * 1024 * 1024
BODY_UPLOAD_LIMIT = VIDEO_UPLOAD_LIMIT + 64 * 1024
HEADER_LIMIT = 8192


class UploadTooLarge(MultiPartException):
    pass


class BoundedMediaParser(MultiPartParser):
    def __init__(self, headers, stream):
        async def bounded_stream():
            total = 0
            async for chunk in stream:
                total += len(chunk)
                if total > BODY_UPLOAD_LIMIT:
                    raise UploadTooLarge('ขนาดคำขออัปโหลดเกินขีดจำกัด')
                yield chunk
        super().__init__(headers, bounded_stream(), max_files=1, max_fields=1, max_part_size=64)
        self._part_headers_size = 0
        self._part_bytes = 0
        self._file_limit = VIDEO_UPLOAD_LIMIT
        self._finished = False

    def on_part_begin(self):
        super().on_part_begin()
        self._part_headers_size = 0
        self._part_bytes = 0

    def _count_header(self, length):
        self._part_headers_size += length
        if self._part_headers_size > HEADER_LIMIT:
            raise UploadTooLarge('ส่วนหัวอัปโหลดใหญ่เกินขีดจำกัด')

    def on_header_field(self, data, start, end):
        self._count_header(end-start)
        super().on_header_field(data, start, end)

    def on_header_value(self, data, start, end):
        self._count_header(end-start)
        super().on_header_value(data, start, end)

    def on_header_end(self):
        if len(self._current_part.item_headers) >= 10:
            raise MultiPartException('ส่วนหัวอัปโหลดมากเกินไป')
        super().on_header_end()

    def on_headers_finished(self):
        super().on_headers_finished()
        part = self._current_part
        if part.file:
            if part.field_name != 'file':
                raise MultiPartException('ต้องระบุไฟล์ในช่อง file')
            extension = Path(part.file.filename or '').suffix.lower()
            if extension in {'.png', '.jpg', '.jpeg', '.webp'}:
                self._file_limit = IMAGE_UPLOAD_LIMIT
            elif extension in {'.mp4', '.mov', '.mkv', '.webm', '.avi'}:
                self._file_limit = VIDEO_UPLOAD_LIMIT
            else:
                raise MultiPartException('ชนิดไฟล์ไม่รองรับ')
        elif part.field_name != 'image_seconds':
            raise MultiPartException('ช่องข้อมูลอัปโหลดไม่รองรับ')

    def on_part_data(self, data, start, end):
        self._part_bytes += end-start
        limit = self._file_limit if self._current_part.file else 64
        if self._part_bytes > limit:
            raise UploadTooLarge('ไฟล์หรือช่องข้อมูลใหญ่เกินขีดจำกัด')
        super().on_part_data(data, start, end)

    def on_end(self):
        self._finished = True
        super().on_end()

    async def parse(self):
        try:
            if len(self.headers.get('content-type', '')) > 1024:
                raise UploadTooLarge('ส่วนหัว Content-Type ใหญ่เกินขีดจำกัด')
            form = await super().parse()
            if not self._finished:
                raise MultiPartException('ข้อมูล multipart ไม่ครบถ้วน')
            return form
        except BaseException:
            # Also close on malformed multipart, disconnect or cancellation,
            # which upstream only does for MultiPartException.
            for file in self._files_to_close_on_error:
                file.close()
            raise
