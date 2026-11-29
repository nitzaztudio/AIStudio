# 🎬 Ai-H3-Studio-Generator

## เริ่มต้นสำหรับผู้ติดตั้งใหม่

อ่าน [คู่มือติดตั้งและใช้งานภาษาไทยแบบทีละขั้นตอน](docs/INSTALL-AND-USAGE.th.md) ครอบคลุมเตรียมเครื่อง ดาวน์โหลด ตั้งค่า ComfyUI/โมเดล สร้างเรื่อง ผลิตรายช็อต ตัดต่อ ย้อมสี export อัปเดต สำรอง และอัปโหลด GitHub

ติดตั้งครั้งแรก: `install.bat` → ตั้งค่า `backend/config.json` และ ComfyUI → `start.bat` → เปิด `http://localhost:3000`

Repository เก็บซอร์สเท่านั้น ไม่รวมโมเดล วิดีโอ ฐานข้อมูล หรือ token และการ push ขึ้น GitHub ยังไม่ได้เปิดบริการ GPU ออนไลน์


## Auto Video Editor

เปิดเมนู **Auto Video Editor** (`/editor`) เพื่อใช้งาน **H3 CUT**: คลังคลิปด้านซ้าย พรีวิวตรงกลาง ไทม์ไลน์ด้านล่าง และ Inspector ด้านขวา มีโหมดเต็มจอสำหรับพื้นที่ตัดต่อที่กว้างขึ้น

1. กด **เพิ่มคลิป** จากคลัง คลิกบนไทม์ไลน์เพื่อเลือก ลากคลิปหรือลูกศรเพื่อจัดลำดับ คลิกไม้บรรทัดเพื่อเลื่อนเวลา กด **แบ่งคลิป** หรือ `S` เพื่อแบ่งตรงเส้นเวลา มีทำซ้ำ ลบ และลบช่วงภายในคลิป
2. แท็บ **คลิป** ปรับจุดเข้า–ออก (เวลาต้นฉบับ) ความเร็ว 0.25–4× เสียง 0–200% เฟดภาพ/เสียง ครอปแบบกำหนดเองหรือ 16:9 / 9:16 / 1:1 และลากกรอบบนภาพ แท็บ **เสียง** เพิ่มเพลงสูงสุด 10 แทร็ก / ไฟล์ไม่เกิน 100 MB ตั้งเวลาเริ่ม จุดตัด เฟด และวนซ้ำได้ ปุ่ม **แยกเสียง** สร้างไฟล์เสียงแยกและปิดเสียงคลิปเดิม พรีวิวจำกัดเสียงไว้ 100%; ค่าที่มากกว่า 100% และการปรับ −16 LUFS มีผลเต็มรูปแบบตอนส่งออก
3. กด **สร้างซับจากเสียง** เพื่อถอดเสียงต้นฉบับด้วย faster-whisper บน CPU/int8 เลือกภาษาไทยหรือตรวจภาษาอัตโนมัติ แก้ข้อความก่อนบันทึกร่าง แล้วดาวน์โหลด SRT หรือเลือกฝังซับในภาพ หากไม่พบเสียงพูดระบบจะไม่สร้างข้อความขึ้นมาเอง
4. อัปโหลด End Card เป็น PNG/JPEG/WebP ไม่เกิน 10 MB (สูงสุด 32 MP) ตั้งเวลา 1–30 วินาที ค่าเริ่มต้น 5 วินาที
5. แท็บ **ส่งออก** ตั้งชื่อผลงาน โปรเจกต์ อัตราส่วนภาพ และภาพปิดท้าย เลือก 24 / 25 / 30 / 60 fps จากแถบด้านบน แล้วกด **ส่งออกวิดีโอ** ระบบบันทึกร่างและเข้าคิวทันที เปลี่ยนหน้าเว็บได้โดยงานทำต่อบน backend เมื่อสำเร็จมีตัวอย่างและลิงก์ MP4/SRT พร้อมบันทึกเข้าคลังมีเดีย ถ้าบันทึกประวัติไม่สำเร็จยังดาวน์โหลดไฟล์ได้และกดลองบันทึกใหม่

คีย์ลัด: `Space` เล่น/หยุด, `S` แบ่งคลิป, `Delete` ลบ, `Ctrl+D` ทำซ้ำคลิป, `Ctrl+S` บันทึก, `Ctrl+Z` ย้อนกลับ, `Ctrl+Shift+Z` / `Ctrl+Y` ทำซ้ำการแก้ไข (macOS ใช้ Command แทน Ctrl) จุดตัด ความเร็ว ลำดับคลิป ภาษา และเฟรมเรตที่เปลี่ยนไปจะล้างซับเดิมเพื่อป้องกันเวลาคลาดเคลื่อน

**ย้อมโทนสี:** เลือกคลิปบนไทม์ไลน์แล้วเปิดแท็บ **สี** ปรับความสว่าง คอนทราสต์ ความอิ่มสี และอุณหภูมิสี (ลบ = เย็น, บวก = อุ่น) หรือเลือกพรีเซ็ต โทนอุ่น / โทนเย็น / ภาพยนตร์ / วินเทจ / ขาวดำ สีมีผลทั้งพรีวิวและ MP4 ที่ส่งออก ปุ่ม **คืนค่าสีต้นฉบับ** รีเซ็ตเฉพาะคลิปที่เลือก และ **ใช้โทนนี้กับทุกคลิป** กระจายค่าปัจจุบันไปทุกคลิป สีถูกบันทึกในร่างและย้อนกลับด้วย Undo/Redo ได้ โดยไม่ล้างซับและไม่แก้ไฟล์ต้นฉบับ

หลังอัปเดตโค้ดให้เปิดใหม่ด้วย `start.bat` เพื่อ build หน้าจอและโหลด Backend รุ่นใหม่; `start-fast.bat` ใช้ build เดิมจึงยังไม่แสดงหน้าจอใหม่

**ลบร่าง EP:** เลือกร่างจากรายการด้านบน แล้วกดปุ่มถังขยะข้างชื่อ EP และยืนยันชื่อร่าง ระบบลบเฉพาะร่างงาน โดยเก็บคลิปต้นฉบับ เพลง ภาพปิดท้าย ประวัติงาน และไฟล์ส่งออกไว้ ถ้ามีงานส่งออกหรือสร้างซับที่รอคิว/กำลังทำอยู่ ให้รอจนจบหรือยกเลิกงานก่อนลบร่าง

กด **บันทึกร่าง** เพื่อเก็บ EP ไว้บน backend และเปิดต่อจากเครื่องอื่นใน LAN หรือ **ทำสำเนา** เพื่อเตรียม EP ถัดไป การแก้ไขที่ยังไม่บันทึกมีสำเนากู้คืนในแท็บเบราว์เซอร์เดิม แต่ยังไม่ถูกบันทึกไปยัง backend การเปลี่ยน Shot/ลำดับ/ภาษาจะล้างซับเดิม; เปลี่ยนความดังหรือชื่อ EP ไม่ล้างซับ หากมีข้อมูลใหม่จากเครื่องอื่นระบบจะปฏิเสธการบันทึกทับและให้โหลดร่างล่าสุด

### ติดตั้งสำหรับตัดต่อและสร้างซับบนเครื่อง

ใช้ Python environment เดียวกับ FastAPI (ตัวอย่าง Windows):

```bat
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

ต้องมี **FFmpeg + FFprobe** และ FFmpeg ที่มี `libx264`, `aac`, `loudnorm`, `alimiter` และ `subtitles`/libass สำหรับฝังซับ หน้า Editor ตรวจความพร้อมและแสดงสิ่งที่ขาด การไม่มี Whisper หรือฟอนต์ไม่ขัดขวางการส่งออกที่ไม่ใช้ซับ

ครั้งแรกที่สร้างซับ ระบบดาวน์โหลดโมเดล multilingual `small` มาไว้ที่ `<outputs_dir>/editor/models/` หลังจากนั้นใช้ cache บนเครื่องได้ ไม่ส่งเสียงไปยังบริการถอดเสียงภายนอก หากต้องการใช้ offline แบบกำหนดที่เก็บเอง ตั้ง `editor_whisper_model` ใน `backend/config.json` เป็นโฟลเดอร์โมเดล faster-whisper ที่ดาวน์โหลดครบแล้ว

การฝังซับไทยต้องมีฟอนต์ไทย: Windows ใช้ **Leelawadee UI** อัตโนมัติ; Linux ใช้ Noto Sans Thai หรือ Garuda ในตำแหน่งมาตรฐาน หรือตั้งค่า:

```json
{
  "editor_whisper_model": "small",
  "editor_font_path": "C:/Windows/Fonts/LeelawUI.ttf",
  "editor_font_family": "Leelawadee UI"
}
```

ใช้ environment `H3_EDITOR_WHISPER_MODEL`, `H3_EDITOR_FONT_PATH`, `H3_EDITOR_FONT_FAMILY` override ได้ ชื่อฟอนต์ต้องตรงกับฟอนต์จริง ควรตรวจข้อความซับก่อนส่งออกเพราะการรู้จำเสียงอาจคลาดเคลื่อน

คิวนี้รองรับ **FastAPI/Uvicorn หนึ่ง process** เท่านั้น (ห้ามใช้ `--workers` มากกว่า 1) ประมวลผลทีละงาน แยกจากคิว GPU ของ ComfyUI รองรับสูงสุด 100 Shot / 4 ชั่วโมงต่อ EP, ขนาดภาพตาม Shot แรก (สูงสุด 4096px / 8.5 MP) หรือกำหนดอัตราส่วนภาพโดยใช้ด้านยาวไม่เกิน 1920px, H.264/AAC ที่ 24 / 25 / 30 / 60 fps และเติมขอบเพื่อรักษาสัดส่วน คลิปไม่มีเสียงได้รับเสียงเงียบอัตโนมัติ End Card ไม่มีเสียงคลิปแต่เพลงประกอบเล่นต่อได้ ร่าง/คิวอยู่ใน `<outputs_dir>/editor/` และไฟล์สำเร็จอยู่ใน `videos/`, `thumbnails/` จึงควรสำรองทั้งโฟลเดอร์ outputs

งานที่รอคิวจะกลับมาทำต่อหลังรีสตาร์ต งานที่กำลังทำตอน backend หยุดจะถูกระบุว่าขัดจังหวะและกด **ลองใหม่ด้วยค่าจากงานนี้** ได้ การยกเลิกหยุด FFmpeg/Whisper subprocess และล้างไฟล์ชั่วคราว ไม่แก้ไขคลิปต้นฉบับ

ทดสอบระบบตัดต่อได้ด้วย Python ของ backend (ติดตั้ง `httpx` เพิ่มเพื่อใช้ FastAPI TestClient):

```bat
set PYTHONPATH=backend
backend\venv\Scripts\python.exe -m unittest discover -s backend\tests -p "test_editor*.py"
node scripts\test-editor-draft.cjs
```

> สตูดิโอสร้างวิดีโอ AI บนเครื่องคุณเอง — รัน MiniMax H3 ผ่าน ComfyUI พร้อมคิวงาน, คลังมีเดีย, ต่อคลิปต่อเนื่อง, รวมคลิป และผู้ช่วยเขียน prompt ด้วย Gemma VLM

ใช้งานผ่านเว็บเบราว์เซอร์ รองรับทั้ง **เครื่องเดียว**, **หลายเครื่องในวง LAN**, **มือถือ/แท็บเล็ต** และสลับไปใช้ **GPU บน RunPod** ได้จากหน้า Settings


---

## สารบัญ

- [1. System Requirements](#1-system-requirements)
- [2. ขั้นตอนการติดตั้ง (Windows)](#2-ขั้นตอนการติดตั้ง-windows)
- [3. การรันโปรแกรม](#3-การรันโปรแกรม)
- [4. Feature ที่มีตอนนี้](#4-feature-ที่มีตอนนี้)
- [โครงสร้างโปรเจค](#โครงสร้างโปรเจค)
- [แก้ปัญหาเบื้องต้น](#แก้ปัญหาเบื้องต้น)
- [ข้อจำกัดที่ทราบ](#ข้อจำกัดที่ทราบ)
- [แผนพัฒนาต่อ](#แผนพัฒนาต่อ)

---

## 1. System Requirements

### 1.1 ฮาร์ดแวร์

| รายการ | ต่ำสุด | แนะนำ | หมายเหตุ |
|---|---|---|---|
| **GPU** | NVIDIA 8 GB VRAM | **NVIDIA 12 GB ขึ้นไป** (เช่น RTX 4070 Super / 3060 12G / 4070 Ti Super) | 8 GB ใช้ได้เฉพาะ 0.1–0.35 MP |
| **VRAM (Cloud)** | — | 24 GB ขึ้นไป (RunPod A5000 / 4090 / L40S) | เรนเดอร์ 15 MP·15s ได้สบาย |
| **CPU** | 4 cores | 8 cores ขึ้นไป (เช่น i5-14400F) | ใช้ตอน encode วิดีโอ / ffmpeg |
| **RAM** | 16 GB | **32 GB** | text encoder ขนาดใหญ่มีการ offload ลง RAM |
| **ดิสก์** | 60 GB ว่าง | **100 GB+ SSD/NVMe** | โมเดลรวมหลายสิบ GB + ผลลัพธ์โตขึ้นเรื่อย ๆ |
| **ระบบ** | Windows 10/11 64-bit | Windows 11 | ทดสอบบน Windows เป็นหลัก |

**แนวทางเลือกความละเอียดตาม VRAM (12 GB)**

| Resolution | 5 วินาที | 10 วินาที | 15 วินาที |
|---|---|---|---|
| 0.25 MP | ✅ | ✅ | ✅ |
| 0.35 MP | ✅ | ✅ | ✅ |
| 0.5 MP | ✅ | ✅ | ⚠️ เสี่ยง OOM |
| 0.75 MP | ✅ | ⚠️ | ❌ |
| 1.0 MP | ⚠️ | ❌ | ❌ |

> ถ้าเจอ CUDA out of memory → **ลด MP ก่อนลดความยาว** (MP มีผลต่อ VRAM มากกว่า)

### 1.2 ซอฟต์แวร์ที่ต้องมี

| ซอฟต์แวร์ | เวอร์ชัน | ใช้ทำอะไร | ดาวน์โหลด |
|---|---|---|---|
| **Node.js** | 20 LTS ขึ้นไป (แนะนำ 22 LTS) | รันหน้าเว็บ Next.js | https://nodejs.org |
| **Python** | **3.11** | รัน FastAPI backend | https://www.python.org/downloads/release/python-3119/ |
| **Git** | ล่าสุด | clone / อัปเดตโค้ด | https://git-scm.com |
| **FFmpeg + FFprobe** | 6.x ขึ้นไป | สร้าง thumbnail, อ่านความยาว, ดึงเฟรม, รวมคลิป | https://www.gyan.dev/ffmpeg/builds/ |
| **ComfyUI** | **0.45 ขึ้นไป** | เครื่องสร้างวิดีโอ + VLM | https://github.com/comfyanonymous/ComfyUI |
| **NVIDIA Driver** | ล่าสุด | CUDA | https://nvidia.com/drivers |

> ⚠️ ตอนติดตั้ง Python **ต้องติ๊ก `Add python.exe to PATH`**
> ⚠️ ComfyUI ต้องเป็น 0.45+ เพราะฟีเจอร์สร้าง prompt ใช้ node `TextGenerateV2` และ `PreviewAny`

### 1.3 โมเดลที่ต้องมีใน ComfyUI

| ไฟล์ | วางไว้ที่ | ใช้กับ |
|---|---|---|
|[minimax_h3_fl2va_pruned_int8_convrot.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors) | `models/diffusion_models/` | T2V + FL2VA |
|[minimax_h3_ref2va_pruned_int8_convrot.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors) | `models/diffusion_models/` | REF2VA |
|[qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors) | `models/text_encoders/` | CLIP ของ H3 |
|[minimax_h3_video_vae_int8_convrot.safetensors](https://huggingface.co/Kijai/MiniMax-H3-experimental/blob/main/minimax_h3_video_vae_int8_convrot.safetensors) | `models/vae/` | ถอดรหัสภาพ |
|[minimax_h3_audio_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/vae/minimax_h3_audio_vae_fp32.safetensors) | `models/vae/` | ถอดรหัสเสียง |
|[pika_h3_flex_fl2va_v1_bf16.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/loras/pika_h3_flex_fl2va_v1_bf16.safetensors) | `models/loras/` | LoRA เร่งความเร็ว (FL2VA) |
|[pika_h3_flex_ref2va_v1_bf16.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/loras/pika_h3_flex_ref2va_v1_bf16.safetensors)| `models/loras/` | LoRA เร่งความเร็ว (REF2VA) |
|[gemma4_e4b_it_fp8_scaled.safetensors](https://huggingface.co/Comfy-Org/gemma-4/blob/main/text_encoders/gemma4_e4b_it_fp8_scaled.safetensors) | `models/text_encoders/` | สร้าง prompt จากรูป (VLM) |
|[MiniMax-H3-FL2VA-Pruned-Q3_K_M.gguf](https://huggingface.co/Abiray/MiniMax-H3-Pruned-GGUF/blob/main/MiniMax-H3-FL2VA-Pruned-Q3_K_M.gguf) | `models/unet/` | T2V + FL2V (Low VRAM) |
|[MiniMax-H3-Ref2VA-Pruned-Q3_K_M.gguf](https://huggingface.co/Abiray/MiniMax-H3-Pruned-GGUF/blob/main/MiniMax-H3-Ref2VA-Pruned-Q3_K_M.gguf) | `models/unet/` | REF2V (Low VRAM) |
|[qwen3vl-32B-MiniMax-H3-Q4_K_M.gguf](https://huggingface.co/realrebelai/MiniMax-H3_GGUFs/blob/main/qwen3vl-32B-MiniMax-H3-Q4_K_M.gguf)| `models/text_encoders/` | CLIP (Low VRAM) |
|[relayvsr_x2_lightx2v_int8_convrot.safetensors](https://huggingface.co/Comfy-Org/RelayVSR/blob/main/diffusion_models/relayvsr_x2_lightx2v_int8_convrot.safetensors) | `models/diffusion_models/` | UpScale Model |
|[relayvsr_flash_vae_x2_fp32.safetensors](https://huggingface.co/Comfy-Org/RelayVSR/blob/main/vae/relayvsr_flash_vae_x2_fp32.safetensors) | `models/vae` | UpScale Model |

### 1.4 พอร์ตที่ใช้

| พอร์ต | บริการ | เปิดให้ LAN |
|---|---|---|
| `3000` | หน้าเว็บ (Next.js) | ✅ |
| `8000` | API (FastAPI) | ✅ |
| `8188` | ComfyUI | เฉพาะเครื่องที่รัน (หรือ RunPod) |

---

## 2. ขั้นตอนการติดตั้ง (Windows)

### ขั้นที่ 1 — ติดตั้งซอฟต์แวร์พื้นฐาน

ติดตั้ง Node.js, Python 3.11 (ติ๊ก Add to PATH), Git แล้วเปิด **Command Prompt** ใหม่เพื่อเช็ก:

```bat
node -v
python --version
git --version
```

ต้องขึ้นเวอร์ชันครบทั้ง 3 ตัว

### ขั้นที่ 2 — ติดตั้ง FFmpeg

1. ดาวน์โหลด `ffmpeg-release-full.7z` จาก https://www.gyan.dev/ffmpeg/builds/
2. แตกไปที่ `C:\ffmpeg`
3. เพิ่ม `C:\ffmpeg\bin` เข้า **PATH**
   - Start → ค้นหา "environment variables" → Environment Variables
   - ที่ `Path` → Edit → New → `C:\ffmpeg\bin`
4. เปิด CMD ใหม่ laluเช็ก:

```bat
ffmpeg -version
ffprobe -version
```

> ถ้าไม่อยากแก้ PATH → ตั้งค่า `ffmpeg_path` ใน `backend\config.json` แทนได้

### ขั้นที่ 3 — ติดตั้ง ComfyUI + โมเดล

1. ติดตั้ง ComfyUI (แนะนำแบบ portable สำหรับ Windows)
2. วางโมเดลทุกไฟล์ตามตารางในข้อ 1.3
3. ติดตั้ง custom nodes ที่ workflow ใช้ (ถ้ามี)
4. เปิด ComfyUI แล้วเช็กว่าเข้า `http://127.0.0.1:8188` ได้

### ขั้นที่ 4 — วางโปรเจคไว้ที่ path ที่ต้องการ

ตัวอย่างในเอกสารนี้ใช้:

```
D:\minimax-h3-studio
```

> หลีกเลี่ยง path ที่มีภาษาไทยหรือช่องว่าง จะลดปัญหาตอน build

### ขั้นที่ 5 — รันตัวติดตั้ง

ดับเบิลคลิก:

```
install.bat
```

สคริปต์จะทำตามลำดับ:

```
[1/4] npm install                 ติดตั้ง dependencies หน้าเว็บ
[2/4] prisma generate + db push   สร้างฐานข้อมูล SQLite
[3/4] npm run build               build หน้าเว็บโหมด production
[4/4] python venv + pip install   สร้าง venv + ติดตั้ง dependencies backend
```

ระหว่างทางจะสร้าง `backend\config.json` จาก `config.example.json` ให้อัตโนมัติ

### ขั้นที่ 6 — แก้ค่า config

เปิด `backend\config.json` แล้วแก้ path ให้ตรงกับเครื่องคุณ:

```json
{
  "comfyui_root": "D:\\ComfyUI_windows_portable\\ComfyUI",
  "comfyui_input_dir": "D:\\ComfyUI_windows_portable\\ComfyUI\\input",
  "ffmpeg_path": "C:\\ffmpeg\\bin\\ffmpeg.exe"
}
```

> ใช้ `\\` (backslash คู่) ใน JSON เสมอ
> คีย์อื่น ๆ ดูได้จาก `backend\config.example.json`

### ขั้นที่ 7 — เปิด Firewall (ครั้งแรกเท่านั้น)

ตอนรันครั้งแรก Windows จะถาม_ALLOW_ → เลือก **Private networks** แล้วกด Allow ทั้ง **Node.js** และ **Python**

ถ้าเผลอกด Cancel ไป ให้เปิด CMD แบบ **Run as administrator** แล้วรัน:

```bat
netsh advfirewall firewall add rule name="H3 Studio Web" dir=in action=allow protocol=TCP localport=3000
netsh advfirewall firewall add rule name="H3 Studio API" dir=in action=allow protocol=TCP localport=8000
```

✅ ติดตั้งเสร็จแล้ว

---

## 3. การรันโปรแกรม

### 3.1 ลำดับการเปิด

```
1. เปิด ComfyUI            → http://127.0.0.1:8188  (ต้องเปิดค้างไว้)
2. ดับเบิลคลิก start.bat    → เปิด backend + frontend ให้อัตโนมัติ
3. เปิดเบราว์เซอร์          → http://localhost:3000
```

### 3.2 เลือกสคริปต์ให้เหมาะกับสถานการณ์

| สคริปต์ | ทำอะไร | ใช้เมื่อ | เวลาบูต |
|---|---|---|---|
| **`start.bat`** | build หน้าเว็บใหม่ทุกครั้ง แล้วรัน production | หลังแก้โค้ด / `git pull` / ไม่มั่นใจว่าโค้ดล่าสุด | ~1 นาที |
| **`start-fast.bat`** | ข้าม build ใช้ของเดิมที่ build ไว้ | เปิดใช้งานประจำวัน ไม่ได้แก้โค้ด | ~5 วินาที |

> **ขี้เกียจคิด ใช้ `start.bat` เสมอได้** — ปลอดภัยสุด แค่รอ build นานขึ้นหน่อย

ทั้งสองสคริปต์จะเปิด 2 หน้าต่างค้างไว้:

```
[H3 Backend]   ← log ของ API, คิวงาน, ComfyUI
[H3 Frontend]  ← log ของหน้าเว็บ
```

### 3.3 เข้าใช้งาน

| จากที่ไหน | URL |
|---|---|
| เครื่องที่รัน | `http://localhost:3000` |
| เครื่องอื่นใน LAN | `http://<IP เครื่องที่รัน>:3000` เช่น `http://10.1.1.5:3000` |
| มือถือ/แท็บเล็ต (Wi-Fi เดียวกัน) | `http://<IP เครื่องที่รัน>:3000` |
| API docs (Swagger) | `http://<IP>:8000/docs` |

`start.bat` จะพิมพ์ IP ของเครื่องให้ตอนรัน — ใช้ค่านั้นแจกทีมได้เลย

> **ไม่ต้อง设 env หรือ build ใหม่เมื่อ IP เปลี่ยน** — หน้าเว็บหา backend จาก hostname ที่เปิดใช้อัตโนมัติ

### 3.4 หยุดระบบ

ปิดหน้าต่าง `[H3 Backend]` และ `[H3 Frontend]`
(ComfyUI ปิดแยกต่างหาก — ถ้าปิดตอนมีงานรัน งานนั้นจะถูกยกเลิก)

### 3.5 อัปเดตโค้ด

```bat
git pull
start.bat
```

ถ้า `package.json` หรือ `requirements.txt` เปลี่ยน → รัน `install.bat` ก่อน

### 3.6 ใช้ GPU บน Cloud (RunPod)

1. เปิด pod ที่ลง ComfyUI + โมเดลครบแล้ว
2. เข้าหน้า **ตั้งค่า** → เลือก **RunPod**
3. ใส่ URL dạng `https://<pod-id>-8188.proxy.runpod.net` → Save
4. กดทดสอบการเชื่อมต่อ → เริ่มสร้างวิดีโอได้ทันที

ไฟล์วิดีโอ/thumbnail/เฟรม ยังถูกเก็บในเครื่องคุณเหมือนเดิม (backend เป็นคนดาวน์โหลดกลับมา)

---

## 4. Feature ที่มีตอนนี้

### 📊 แดชบอร์ด (หน้าแรก)

- การ์ดสถิติ: จำนวนวิดีโอ · โปรเจค · เฟรม · พื้นที่ดิสก์ที่ใช้จริง
- สถานะคิวสด: งาน RUNNING พร้อมแถบ progress % + งาน PENDING
- Timeline กิจกรรมล่าสุด 8 รายการ
- ปุ่มทางลัดไปหน้าสร้าง/คลัง/โปรเจค
- รีเฟรชอัตโนมัติทุก 5 วินาที

### 🎬 สร้างคลิปสั้น (Studio)

**3 โหมดสร้างวิดีโอ**

| โหมด | คืออะไร | ต้องใส่อะไร |
|---|---|---|
| **T2V** | ข้อความ → วิดีโอ | prompt อย่างเดียว |
| **REF2VA** | รูปอ้างอิงล็อกตัวตนตัวละคร → วิดีโอ | รูปอ้างอิง 1–2 รูป + prompt |
| **FL2VA** | ภาพตั้งต้น → วิดีโอ | First frame และ/หรือ Last frame |

**FL2VA รองรับ 3 ลักษณะงาน**

| First | Last | ผลลัพธ์ |
|:---:|:---:|---|
| ✅ | — | เริ่มคลิปจากภาพนี้ (ใช้ต่อคลิป) |
| — | ✅ | คลิปจบที่ภาพนี้พอดี |
| ✅ | ✅ | **Interpolation A→B** — สร้าง transition เนียนระหว่าง 2 ฉาก |

**ตัวเลือกที่ปรับได้**

- Resolution: 0.1 / 0.25 / 0.35 / 0.5 / 0.75 / 1.0 MP
- Aspect ratio: 16:9, 9:16, 1:1, 2:3, 3:2, 3:4, 4:3, 21:9
- **Duration: 5 / 8 / 10 / 12 / 15 วินาที**
- Steps, Seed (-1 = สุ่ม), Task adapter, LoRA
- Negative prompt (เฉพาะ REF2VA)

**Low VRAM Mode (GGUF)**
- รองรับ GPU VRAM 8-12 GB
- ใช้โมเดล quantized (Q3_K_M / Q4_K_M) ลด VRAM 40-50%
- 3 โหมด: T2V / FL2VA / REF2VA (Low VRAM)
- คุณภาพใกล้เคียง bf16 แต่ใช้ VRAM น้อยกว่ามาก

**อื่น ๆ**

- ลาก-วางรูปเพื่ออัปโหลด (Drag & Drop) หรือคลิกเลือก
- ปุ่ม ✨ **สร้าง prompt จากรูป** ด้วย Gemma VLM
- คิวงานแสดง progress % จริงจาก ComfyUI WebSocket
- **ยกเลิกงานแล้ว GPU หยุดจริง** (ส่ง `/interrupt` + ลบคิวใน ComfyUI)
- งานเสร็จ: เห็น thumbnail → กดเพื่อเล่นในกล่องเดิม · ดาวน์โหลด · เปิดแท็บใหม่
- บันทึกเข้าประวัติอัตโนมัติ

### 🎥 สร้างหนังสั้น (Short Film)

- **4 การ์ดฉาก** ในหน้าเดียว — แต่ละฉากตั้ง type / prompt / duration / รูป แยกกันได้
- Resolution + Aspect ร่วมทั้งเรื่อง หรือ override รายฉาก
- อัปโหลดรูปเองได้ทุกฉาก (ลาก-วางได้)
- ปุ่ม **"ดึง last frame จากฉากก่อนหน้า"** → ต่อฉากเนียนในคลิกเดียว
- ปุ่ม ✨ สร้าง prompt รายฉาก (แนบรูปของฉากนั้นให้ + เลือก template "ต่อฉาก" ให้อัตโนมัติเมื่อเป็น FL2VA)
- **จำร่างอัตโนมัติ** ลง localStorage — refresh แล้วไม่หาย
- ส่งทีละฉาก (ใครกดก่อนได้คิวก่อน) หรือ **ส่งทั้งหมดเรียง 1→4**
- ปุ่ม **รวมคลิปที่เสร็จแล้ว** เป็นไฟล์เดียว
- ปุ่มล้างทั้งหมดเพื่อเริ่มเรื่องใหม่

### ✨ ผู้ช่วยเขียน Prompt (Gemma VLM)

ทำงานเป็น popup ไม่รกหน้า — ใช้ได้ทั้งหน้าสร้างคลิปสั้นและรายฉากในสร้างหนังสั้น

- ใส่ได้ **สูงสุด 6 รูป** — Gemma วิเคราะห์ทั้งหมดพร้อมกัน
- หรือเลือก **วิดีโอที่สร้างไว้** → ระบบสุ่มเฟรม 6 ภาพกระจายทั่วคลิปให้เอง
- **4 template สำเร็จรูป**
  - Cinematic H3 FL2V
  - 3-field cinematic (description / soundscape / music)
  - บรรยายภาพละเอียด
  - ต่อฉาก (continuing motion)
- ช่อง **Story** — พิมพ์แค่สิ่งที่ให้เกิดในฉาก ไม่ต้องเขียนคำสั่งควบคุม AI ซ้ำ
- Advanced: `max_length`, `temperature`, `seed`
- แก้ผลลัพธ์ก่อนกดใช้ได้ · คัดลอก · ใช้ prompt นี้เติมลงฟอร์มทันที

### 🖼 คลังมีเดีย (Media)

- Grid วิดีโอที่สร้างสำเร็จทั้งหมด พร้อม thumbnail
- กดรูปเพื่อเล่นในกล่องขนาดเดิม (ไม่กระโดด layout)
- **Copy Prompt** — มี fallback ใช้ได้แม้เปิดผ่าน LAN IP (ไม่ใช่ HTTPS)
- **ดึงเฟรม** — ดึง last frame ส่งเข้า ComfyUI input พร้อมใช้ต่อ
- ดาวน์โหลด · เปิดแท็บใหม่
- **ลบถาวร** ยืนยัน 2 จังหวะ (ลบไฟล์วิดีโอ + thumbnail + ประวัติ)
- **รวมคลิป (Merge)** — เลือกหลายคลิป → จัดลำดับ ↑↓ ในกล่องยืนยัน → ตั้งชื่อ → รวมด้วย ffmpeg
  - สเปคตรงกัน → ไม่ encode ใหม่ (เร็วมาก, คุณภาพเดิม)
  - สเปคต่างกัน → normalize ขนาด/fps/เสียง ให้เท่ากันอัตโนมัติ
- **เลือกหลายรายการ → เพิ่มเข้าโปรเจค** ผ่าน dropdown (+ สร้างโปรเจคใหม่ในที่เดียว, + นำออกจากโปรเจค)
- ค้นหา prompt · กรองประเภท · รีเฟรชอัตโนมัติทุก 10 วินาที

### 🎞 คลังเฟรม (Frames)

- ทุกเฟรมที่ดึงไว้ (อัตโนมัติหลัง gen + กดดึงเอง) อยู่ในหน้าเดียว
- Badge บอก `LAST` / `LAST −3` / `FIRST` + ขนาดไฟล์ + คลิปต้นทาง
- **Lightbox ซูม Fit / 100% / 200%** — ตรวจความคมก่อนนำไปต่อคลิป (เลื่อน ← → เปลี่ยนเฟรม, Esc ปิด)
- ดาวน์โหลด · เปิดแท็บใหม่ · **คัดลอกชื่อไฟล์** (เอาไปใส่ node LoadImage)
- **ส่งเข้า ComfyUI ซ้ำ** · **ต่อคลิปจากเฟรมนี้** (เด้งไปฟอร์มพร้อมรูปแนบ)
- ลบทีละใบ (ยืนยัน 2 จังหวะ) หรือเลือกหลายใบแล้วลบทีเดียว
- ค้นหา · กรองตำแหน่ง · เรียงใหม่/เก่า/ไฟล์ใหญ่

### 📁 โปรเจค (Projects)

- สร้าง / แก้ชื่อ-คำอธิบาย / ลบโปรเจค (ยืนยันด้วย modal)
- การ์ดแสดงจำนวนคลิป + วันที่
- ปุ่ม **+ เพิ่มวิดีโอ** → ไปคลังมีเดียในโหมดเลือก พร้อม banner บอกโปรเจคเป้าหมาย
- **หน้ารายละเอียดโปรเจค**: grid วิดีโอ thumbnail + กดเล่น + ดาวน์โหลด
- **นำคลิปออกจากโปรเจคทำได้ที่นี่ที่เดียว** (คลิปยังอยู่ในประวัติ ไม่ถูกลบไฟล์)
- ลบโปรเจค → คลิปถูกปลดออก แต่ไฟล์และประวัติยังอยู่ครบ

### 🕘 ประวัติ (History)

- เก็บทุกงานที่เสร็จ/ยกเลิก/ล้มเหลว ลง SQLite ถาวร
- ย้ายเข้าโปรเจค · ลบรายการ
- **ซิงก์อัตโนมัติจากทุกหน้า** — ไม่ต้องเปิดหน้าใดค้างไว้
- **ซิงก์ย้อนหลัง** — ปิดเว็บตอนงานรัน พอเปิดใหม่จะบันทึกให้เอง

### ⚙️ ตั้งค่า (Settings)

- สลับ **Local ↔ RunPod** พร้อมทดสอบการเชื่อมต่อ
- **5 ธีม** + ปรับขนาดตัวอักษร
- ค่าการเชื่อมต่อจำไว้ในเครื่อง

### ⌨️ Keyboard Shortcuts

| ปุ่ม | ทำอะไร | ที่ไหน |
|---|---|---|
| `Ctrl/Cmd + Enter` | ส่งงานเข้าคิว | สร้างคลิปสั้น |
| `/` | โฟกัสช่องค้นหา | มีเดีย / เฟรม |
| `Ctrl/Cmd + A` | เลือกทั้งหมดที่แสดง | โหมดเลือกหลายรายการ |
| `Delete` / `Backspace` | ลบรายการที่เลือก | คลังเฟรม |
| `Esc` | ปิด popup / ออกจากโหมดเลือก | ทุกหน้า |
| `←` `→` | เฟรมก่อนหน้า / ถัดไป | Lightbox |

### 📱 การใช้งานข้ามเครื่อง

- Responsive เต็มรูปแบบ — มือถือมี sidebar แบบ drawer
- ใช้ได้หลายคนในวง LAN พร้อมกัน คิวกลางตัวเดียว
- ไม่ต้องแก้ env / build ใหม่เมื่อ IP เปลี่ยน

### 🔧 ความสามารถฝั่ง Backend

- คิว FIFO ประมวลผลทีละงาน (thread worker) — ปลอดภัยต่อ VRAM
- Progress จริงจาก ComfyUI WebSocket + fallback เป็น history polling เมื่อ WS หลุด
- แยก progress ของงาน upscale ออกจาก sampling (ไม่กระโดด 99% ค้าง)
- ดึง **last frame อัตโนมัติ** ทุกครั้งที่ gen เสร็จ
- สร้าง thumbnail + อ่านความยาววิดีโอด้วย ffprobe
- อัปโหลดรูปเข้า ComfyUI ได้ทั้ง local (copy) และ remote (multipart, รองรับทั้ง `/upload/image` และ `/api/upload/image`)
- เสิร์ฟไฟล์วิดีโอ/thumbnail/เฟรมผ่าน API เดียว
- สถิติพื้นที่จัดเก็บจริงจากดิสก์

---

**ไฟล์ผลลัพธ์** อยู่ใน `outputs/`

```
outputs/
├── videos/        ไฟล์วิดีโอ (รวมคลิปที่ merge แล้วด้วย)
├── thumbnails/    รูปปกของทุกคลิป
└── frames/        เฟรมที่ดึงไว้สำหรับต่อคลิป
```

---

## แก้ปัญหาเบื้องต้น

| อาการ | สาเหตุ / วิธีแก้ |
|---|---|
| `start.bat` บอก "ยังไม่ได้ติดตั้ง" | รัน `install.bat` ก่อน |
| เปิดเว็บได้แต่ขึ้น backend ไม่พร้อม | เช็กหน้าต่าง `[H3 Backend]` ว่ามี error · เช็กว่าพอร์ต 8000 ไม่ถูกใช้ซ้ำ |
| สร้างวิดีโอแล้วค้าง 0% | ComfyUI ไม่ได้เปิด หรือโมเดลไม่ครบ — ดู log ในหน้าต่าง backend |
| `ไม่พบไฟล์เฟรมใน ComfyUI/input` | ไปหน้าเฟรม → กด "ส่งเข้า ComfyUI" ซ้ำ · ถ้าใช้ RunPod เช็กว่าอัปโหลดผ่าน |
| `ComfyUI /upload/image HTTP 404` | ระบบจะลอง `/api/upload/image` ให้อัตโนมัติ — ถ้ายังไม่ได้ ให้เช็ก URL ว่าชี้ถูกพอร์ต |
| CUDA out of memory | ลด Resolution ลง (0.5 → 0.35 MP) · ลด duration · ปิดงานอื่นที่ใช้ GPU |
| เครื่องอื่นใน LAN เข้าไม่ได้ | Firewall ยังไม่ allow พอร์ต 3000/8000 (ดูขั้นที่ 7) · เช็กว่าอยู่ Wi-Fi เดียวกัน |
| Copy Prompt ใช้ไม่ได้บนมือถือ | ระบบมี fallback ให้แล้ว — ถ้ายังไม่ได้ให้เปิดผ่าน `localhost` หรือใช้ HTTPS |
| รูปในคลังเฟรมไม่ขึ้น | เช็กว่า backend รันอยู่ · กดปุ่ม "ลองใหม่" บนการ์ด |
| build ล้มเหลวหลังแก้โค้ด | อ่าน error ในหน้าต่าง แล้วแก้ไฟล์ที่ระบุ · ถ้า dependencies เปลี่ยนให้รัน `install.bat` |
| งานเสร็จแต่ไม่โผล่ในประวัติ | เปิดหน้าใดก็ได้ของเว็บค้างไว้ ~3 วินาที ระบบจะซิงก์ย้อนหลังให้ |

---

## ข้อจำกัดที่ทราบ

- **ความยาววิดีโอ**: โมเดลเทรนไว้ช่วง ~5–15 วินาที (124–362 เฟรมที่ 24 fps) — เกิน 15 วิยังไม่มีหลักประกันคุณภาพ ระบบจึงล็อกตัวเลือกไว้ที่ 15
- **REF2VA**: หน้าเว็บจำกัดรูปอ้างอิง 2 รูป (ตัว node รองรับได้ถึง 9 — ยังไม่เปิดใน UI)
- **`ref_image_size`** (`match` / `max`) ยังไม่เปิดให้ปรับ — ค่า `max` ให้ตัวตนแม่นกว่าแต่ช้ากว่าหลายเท่า
- **Prompt tags** `<Picture 1>` / `<Video 1>` ยังไม่ใส่ให้อัตโนมัติ — เขียนเองใน prompt ได้เพื่อเพิ่มน้ำหนัก reference
- **ตัวละครเพี้ยนสะสม**: ต่อคลิปด้วย FL2VA ติดกันหลายคลิปโดยไม่กลับ REF2VA จะค่อย ๆ เพี้ยน — แนะนำกลับ REF2VA ทุก 2–3 ฉาก
- **รอยต่อตอนรวมคลิป**: การต่อกันตรง ๆ อาจกระตุกเล็กน้อย — ใช้ FL2VA แบบใส่ทั้ง first+last เพื่อสร้างคลิป transition จะเนียนกว่า crossfade
- **คิวเป็นแบบทีละงาน**: งานสร้าง prompt ต้องรอคิวหลังงานวิดีโอ (แต่รันเร็วเพราะไม่มี diffusion)
- **RunPod**: พอร์ต proxy บาง template ไม่รองรับ WebSocket → ระบบสลับไป dùng history polling ให้อัตโนมัติ

---

## แผนพัฒนาต่อ

- [ ] ตัวเลือก Vast.ai เป็นทางเลือกที่ 3 (+ SSH tunnel helper)
- [ ] รองรับรูปอ้างอิง REF2VA ถึง 9 รูป + toggle `ref_image_size`
- [ ] ใส่แท็ก `<Picture N>` ให้อัตโนมัติใน prompt REF2VA
- [ ] จัดการ template สร้าง prompt ผ่านหน้าเว็บ (ตาราง `LLMPromptTemplate` มีอยู่แล้ว)
- [ ] บันทึกประวัติการ enhance prompt (ตาราง `AIPromptEnhancement` มีอยู่แล้ว)
- [ ] ตัวกรองขั้นสูง: ช่วงวันที่ / ความยาว / สถานะ + ตัวเลือกเรียงลำดับ
- [ ] Favorites / ปักหมุดโปรเจค
- [ ] Timeline editor + Preview รวมเรื่อง
- [ ] Export / Import โปรเจค

---

## ผู้พัฒนา

**TonLikeIT** — Full Stack Developer & AI Enthusiast

- Facebook: [TonLikeIT](https://www.facebook.com/tonlikeit)
- YouTube: [TonLikeIT](https://www.youtube.com/@tonlikeit)
- GitHub: [Coding](https://github.com/tontheonelove)

---

## Stack ที่ใช้

**Frontend** — Next.js 16 · React · TypeScript · Tailwind CSS · shadcn/ui · lucide-react · sonner · Framer Motion
**Backend** — FastAPI · Uvicorn · Python 3.11
**Database** — Prisma + SQLite
**Engine** — ComfyUI · MiniMax H3 (FL2VA / REF2VA) · Pika H3 Flex LoRA · Gemma 4 VLM
**Media** — FFmpeg / FFprobe
## สร้างเสียงพูดภาษาไทย (Dots TTS)

เมนู **สร้างเสียงพูด** (`/speech`) สร้างไฟล์เสียงจากข้อความผ่าน ComfyUI โดยตรง รองรับ MP3 และ FLAC พร้อมฟังตัวอย่าง ดาวน์โหลด และประวัติที่เก็บใน `outputs/speech/` ประวัติยังอยู่หลังรีสตาร์ต backend งานใช้คิวของ ComfyUI ร่วมกับวิดีโอ

### ติดตั้งครั้งแรก

ต้องติดตั้ง [Dots-TTS-ComfyUI](https://github.com/Saganaki22/Dots-TTS-ComfyUI) ใน ComfyUI เครื่องที่ใช้ประมวลผล มี Python ของ ComfyUI, Git และอินเทอร์เน็ตสำหรับดาวน์โหลดโมเดล จากโฟลเดอร์โปรเจกต์รัน:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install-dots-tts.ps1 -DownloadModel
```

สคริปต์อ่านตำแหน่ง ComfyUI จาก `backend/config.json` และใช้ Python embedded ของ portable หากใช้ venv อื่น ระบุเอง:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install-dots-tts.ps1 -ComfyUIRoot 'D:\ComfyUI' -PythonPath 'D:\ComfyUI\.venv\Scripts\python.exe' -DownloadModel
```

โมเดลเริ่มต้น `dots.tts SOAR BF16` และ common weights ใช้พื้นที่ประมาณ 5.2 GB (ควรมีพื้นที่ว่างอย่างน้อย 12 GB เพราะระบบไฟล์ที่ไม่รองรับ hard link จะมี runtime copy เพิ่ม) ตัวช่วยติดตั้งของ node ไม่อัปเกรด torch, transformers หรือ pydantic อัตโนมัติ ตรวจข้อความแจ้งเตือนของตัวติดตั้งด้วย จากนั้นรีสตาร์ต ComfyUI **หลังงานเดิมเสร็จ** และรีสตาร์ต backend หากเปิดอยู่ก่อนเพิ่มฟีเจอร์นี้ หน้าเว็บ production ต้อง `npm run build` และเปิดใหม่ด้วย `start.bat`

กรณี RunPod/remote ต้องติดตั้ง node และโมเดลบนเครื่อง ComfyUI ปลายทาง ใช้ URL/token เดิมจาก Settings ในการเชื่อมต่อ

### ใช้งาน

1. เปิดเมนู **สร้างเสียงพูด** และตรวจสถานะพร้อมใช้งาน
2. ใส่ข้อความภาษาไทยไม่เกิน 1,000 ตัวอักษร เลือกโมเดลและ MP3/FLAC
3. กด **สร้างเสียงพูด** รอคิว แล้วฟังหรือดาวน์โหลดจากประวัติด้านขวา

SOAR เน้นคุณภาพ, MF ใช้ 4 steps และ CFG 0 เพื่อเน้นความเร็ว ค่าเริ่มต้นใช้ภาษา `TH`, SDPA และปิด compile แต่ละงานมี audio budget 500 patches (ประมาณ 160 วินาที) โมเดลอาจจบก่อนเพดาน ควรแบ่งข้อความยาวและตรวจฟังความครบถ้วน Seed `-1` สุ่มใหม่; ใช้ค่าเดิมกับข้อความและโมเดลเดิมเพื่อทำซ้ำ ไม่ใช่ตัวเลือกชื่อผู้พูด รองรับ voice cloning จากคลิปต้นแบบแล้ว แต่ยังไม่แบ่งบทอัตโนมัติ

หากไม่พบ Dots TTS ให้ตรวจ console ของ ComfyUI ว่า node โหลดสำเร็จ แล้วกด **ตรวจสอบระบบ** หาก ComfyUI ถูกรีสตาร์ตจนงานหายจากคิว ระบบจะแจ้งว่างานล้มเหลวเพื่อให้สร้างใหม่ ไฟล์ที่สำเร็จแล้วฟังและดาวน์โหลดได้แม้ ComfyUI ปิดอยู่

ทดสอบ backend ของฟีเจอร์นี้:

```powershell
$env:PYTHONPATH='backend'
backend\venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```


### เลือกเสียงชาย / หญิงด้วยเสียงต้นแบบ

ในเมนูสร้างเสียงพูด เปิด **เพิ่มเสียงชาย / หญิงจากคลิปต้นแบบ** ตั้งชื่อ เลือกหมวดเสียง และอัปโหลดคลิปพูดคนเดียว 3–15 วินาที (WAV/MP3/FLAC/OGG/M4A ไม่เกิน20MB) ใส่ข้อความที่พูดในคลิปให้ตรง แล้วกด **บันทึกและใช้เสียงนี้** จากนั้นใส่ข้อความใหม่และสร้างเสียงได้เลย

เสียงจะถูกเก็บใน `outputs/speech/voices/` ให้เลือกใช้ซ้ำ ฟังต้นแบบ หรือลบได้ ประวัติงานแสดงชื่อเสียงที่ใช้ และปุ่ม **ใช้ข้อความนี้** จะเลือกเสียงเดิมกลับมาให้ ถ้าเสียงเดิมถูกลบ ระบบจะให้เลือกใหม่ก่อนสร้าง การลบเสียงต้นแบบไม่ลบไฟล์ที่สร้างสำเร็จและไม่หยุดงานที่ส่งไปแล้ว

ยังไม่มีเสียงชาย/หญิงสำเร็จรูปแนบมา ต้องเพิ่มคลิปที่คุณมีสิทธิ์ใช้งานอย่างน้อยหนึ่งคลิปต่อเสียงที่ต้องการ หมวดชาย/หญิงใช้จัดกลุ่ม ไม่ได้เปลี่ยนเพศเสียงของคลิป ส่วน Seed ใช้ทำซ้ำผลลัพธ์ ไม่ใช่เพศเสียง

ไฟล์ต้นแบบจะถูกแปลงเป็น WAV mono24kHz และอัปโหลดใหม่ไปยัง ComfyUI ที่ตั้งค่าอยู่ทุกครั้งที่สร้างงาน รองรับการเปลี่ยนปลายทางไป RunPod โดยไม่อ้างชื่อไฟล์เก่าบนเครื่องเดิม

ตัวติดตั้งจะตรวจและเพิ่ม `current_prompt` ให้ pin state ของ Dots TTS รุ่นที่ขาดฟิลด์นี้ เพื่อเข้ากับ ComfyUI0.46 และป้องกัน H3 ล้มเหลวเมื่อสลับจากงานเสียง หากติดตั้ง node ไว้แล้ว ใช้ Python ของ ComfyUI รัน `scripts/patch-dots-tts.py <path-to-Dots-TTS-ComfyUI/loader.py>` แล้วรีสตาร์ต ComfyUI ขณะคิวว่าง ตัวแก้ไขเก็บไฟล์สำรองเป็น `loader.py.h3-studio-backup` และรันซ้ำได้


## คลังตัวละครประจำโปรเจกต์

เปิด **โปรเจค → เลือกโปรเจกต์ → คลังตัวละครประจำโปรเจกต์** เพิ่มชื่อตัวละคร ลักษณะใบหน้า/ทรงผม/รูปร่าง/บุคลิก และรูปอ้างอิง1–3รูป (PNG/JPEG/WebP รูปละไม่เกิน10MB) รูปถูกตรวจและบันทึกบนเซิร์ฟเวอร์ จึงไม่ต้องเลือกไฟล์อัปโหลดใหม่ทุกครั้ง และเปิดใช้จากเครื่องอื่นใน LAN ได้

บันทึกชุดได้สูงสุด10ชุด โดยกรอกหนึ่งชุดต่อบรรทัด เช่น `ชุดทำงาน | เสื้อขาว กระโปรงดำ` และผูกเสียงต้นแบบจากเมนูสร้างเสียงพูดได้ หากแก้ไขข้อมูลโดยไม่เลือกไฟล์ใหม่ รูปเดิมจะยังอยู่; เลือกรูปใหม่จะแทนที่ทั้งชุดรูป

- **สร้างคลิปสั้น:** เลือกโปรเจกต์ ติ๊กตัวละคร และเลือกชุด แล้วเขียนเหตุการณ์ของช็อตตามปกติ ระบบแนบรูปและคำบรรยายให้เอง
- **สร้างหนังสั้น:** เลือกโปรเจกต์ด้านบน แล้วเลือกตัวละคร/ชุดแยกตามฉาก ร่างในเบราว์เซอร์จำการเลือกไว้หลังรีเฟรช
- เลือกตัวละครใน T2V จะใช้ REF2VA ให้เอง และคงตัวเลือก LowVRAM ไว้
- **FL2VA ต่อฉาก:** ใช้ first/last frame เดิมและเพิ่มคำบรรยายตัวละคร รูปและเสียงต้นแบบแนบเฉพาะ REF2VA จึงควรใช้เฟรมที่มีตัวละครตรงตามต้องการ
- รูปทั้งหมดรวมไฟล์แนบเองต้องไม่เกิน9รูป และเสียงไม่เกิน3ไฟล์ ระบบแจ้งให้ลดก่อนส่งหากเกิน ไม่ตัดตัวละครทิ้งเงียบ ๆ

ระบบอัปโหลดรูปที่บันทึกไว้ไปยัง ComfyUI ปลายทางให้อัตโนมัติในแต่ละงาน รองรับการสลับ local/RunPod โดยเก็บต้นฉบับไว้ใน `outputs/characters/<project-id>/` การสำรองข้อมูลควรเก็บโฟลเดอร์นี้พร้อมฐานข้อมูลโปรเจกต์ และ `outputs/speech/voices/` หากมีเสียงประจำตัว การลบตัวละครไม่ลบวิดีโอที่สร้างสำเร็จหรือไฟล์ที่ส่งเข้าคิว ComfyUI แล้ว

ตัวละครและชุดถูกแนบเป็นเงื่อนไขอ้างอิงให้โมเดล ไม่ใช่การฝึกโมเดลใหม่ งานที่สร้างจากโปรเจกต์จะถูกผูกเข้าโปรเจกต์ในประวัติอัตโนมัติ รูปแนบเองอยู่ลำดับแรก ตามด้วยรูปตัวละครที่เลือก โดยคำบรรยายระบุหมายเลข Picture/Audio ให้ตรงกับลำดับจริง

ตรวจร่างหนังสั้นและการอ่านร่างรุ่นเก่าได้ด้วย `node scripts/test-character-draft.cjs`

### Negative Prompt ใน FL2VA

หน้า Studio แสดงช่อง Negative Prompt ใน REF2VA, FL2VA และ FL2VA LowVRAM แล้ว ส่วนหนังสั้นมีช่องแยกแต่ละฉากและจำค่าในร่างหลังรีเฟรช ค่าว่างไม่เปลี่ยนคำสั่งเดิม

workflow H3 ที่ใช้อยู่เป็น BasicGuider ซึ่งไม่มี negative conditioning แยก ระบบจึงแนบรายการนี้เป็นคำสั่ง `Avoid the following in the generated video and audio` ใน prompt ก่อนส่งให้ ComfyUI ใช้ได้ทั้ง workflow ปกติและ GGUF โดยไม่เปลี่ยน sampler หรือ CFG

### วางเรื่องทั้งเรื่องและตรวจแก้ก่อนผลิต

เปิดเมนู **วางเรื่องทั้งเรื่อง** (`/story`) ใส่โจทย์และความยาวเป้าหมาย 1–720 นาที เช่น 60 หรือ120 นาที เลือกโปรเจกต์และตัวละคร แล้วกด **คิดโครงเรื่อง** ตรวจเรื่องย่อ ความจำกลาง และตอนต่าง ๆ ก่อนแตกฉากและ Prompt รายช็อต สั่งเขียนส่วนที่เหลือต่อหรือเขียนทีละชุดได้ ระบบแบ่งงานตามตอนและฉาก โดยเขียน Prompt ไม่เกิน12ช็อตต่อชุด ความยาวเป้าหมายเป็นงบเวลา เวลาจริงขึ้นกับคลิปที่ผลิตและการตัดต่อ

แก้เหตุการณ์ กล้อง Prompt ภาพ บทพูดไทย เวลา และความต่อเนื่องในช็อตที่เลือก แล้วติ๊ก **ตรวจช็อตนี้แล้ว พร้อมผลิต** ก่อนกดผลิตเฉพาะช็อตนั้น การเขียนเรื่องไม่สั่งผลิตวิดีโออัตโนมัติ การแก้เนื้อหาล้างการยืนยันและต้องตรวจใหม่ก่อนผลิต ชื่อตัวเลือกชุดไม่ถูกนำไปเป็นบทพูด

บันทึกร่างเพื่อเปิดต่อ และใช้ **สำรอง JSON** เก็บสำเนา งานเขียนที่หยุดหรือขัดข้องคงส่วนที่สำเร็จไว้และเขียนส่วนที่เหลือต่อได้ ปุ่มหยุดรอชุดข้อความปัจจุบันเสร็จก่อน ข้อมูลอยู่ใน `outputs/story/` ควรสำรองพร้อมโปรเจกต์ ใช้ Backend หนึ่ง process สำหรับ worker นี้

ต้องเปิด ComfyUI และติดตั้ง Gemma/TextGenerateV2 ตามระบบปรับ Prompt เดิมก่อนเขียนด้วย AI หากเชื่อมต่อไม่ได้หรือ JSON ไม่ตรงโครงสร้าง ระบบแจ้งข้อผิดพลาดและไม่สร้างข้อมูลจำลองแทน หลังอัปเดตให้รัน `start.bat` เพื่อ build หน้าเว็บและเริ่ม Backend ใหม่

ตรวจ Frontend ด้วย `node scripts/test-story.cjs` และ Backend ด้วย `backend/venv/Scripts/python.exe -m unittest discover -s backend/tests -q` โดยตั้ง PYTHONPATH เป็น backend
